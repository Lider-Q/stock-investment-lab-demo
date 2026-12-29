import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from replay import replay, with_changes


EXAMPLE = Path(__file__).with_name("example.jsonl")
LINES = EXAMPLE.read_text(encoding="utf-8").splitlines()


class ReplayTests(unittest.TestCase):
    def test_two_books_and_cash_flows(self):
        results = replay(LINES)
        self.assertEqual([(r["line"], r["book"], r["equity"], r["pnl"]) for r in results], [
            (5, "manual", 24380, 380),
            (8, "manual", 31680, 380),
            (9, "simulated", 24430, 430),
        ])

    def test_checkpoint_changes_follow_each_book(self):
        results = replay(LINES)
        changes = list(with_changes(results))
        self.assertNotIn("changes", results[0])
        self.assertEqual(changes[0]["changes"], {
            "previous_line": None, "equity": 24380, "net_flows": 24000, "pnl": 380,
        })
        self.assertEqual(changes[1]["changes"], {
            "previous_line": 5, "equity": 7300, "net_flows": 7300, "pnl": 0,
        })
        self.assertEqual(changes[2]["changes"], {
            "previous_line": None, "equity": 24430, "net_flows": 24000, "pnl": 430,
        })

    def test_changes_separate_withdrawals_and_fees_from_market_moves(self):
        results = replay([*LINES,
            '{"book":"manual","type":"transfer","cents":-1000}',
            '{"book":"manual","type":"fill","symbol":"FICTION","units":-8,"price":1250,"fee":10}',
            '{"book":"manual","type":"snapshot","marks":{}}',
        ])
        last = list(with_changes(results))[-1]
        self.assertEqual(last["changes"], {
            "previous_line": 8, "equity": -1410, "net_flows": -1000, "pnl": -410,
        })
        self.assertEqual(last["pnl"], -30)

    def test_missing_mark_is_not_carried_forward(self):
        with self.assertRaisesRegex(ValueError, "line 7: missing mark for 'FICTION'"):
            replay([*LINES[:5], "", '{"book":"manual","type":"snapshot","marks":{}}'])

    def test_replay_validates_all_quotes_even_for_closed_positions(self):
        for quote in (True, -1, 5.5, None, float("nan"), float("inf")):
            event = {"book": "manual", "type": "snapshot",
                     "marks": {"FICTION": 1300, "CLOSED": quote}}
            with self.subTest(quote=quote), self.assertRaisesRegex(
                    ValueError, "line 6: invalid mark for 'CLOSED'"):
                replay([*LINES[:5], json.dumps(event)])

    def test_shared_quotes_may_include_other_valid_symbols(self):
        event = {"book": "manual", "type": "snapshot",
                 "marks": {"FICTION": 1300, "OTHER": 0}}
        result = replay([*LINES[:4], json.dumps(event)])
        self.assertEqual(result[0]["market"], 10400)

    def test_whitespace_errors_identify_the_event_line(self):
        for line in [
            '{"book":"manual","type":"fill","symbol":"FICTION ","units":1,"price":10}',
            '{"book":"manual","type":"snapshot","marks":{"FICTION":1," FICTION":2}}',
            '{"book":"manual","type":"snapshot","marks":{"FICTION":1,"":2}}',
        ]:
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "line 6: .*symbol"):
                replay([*LINES[:5], line])

    def test_symbol_totals_reconcile_after_close_and_reopening(self):
        events = [*LINES,
            '{"book":"manual","type":"fill","symbol":"B","units":2,"price":100,"fee":1}',
            '{"book":"manual","type":"fill","symbol":"FICTION","units":-8,"price":1200,"fee":15}',
            '{"book":"manual","type":"snapshot","marks":{"B":110,"OTHER":10}}',
            '{"book":"manual","type":"fill","symbol":"FICTION","units":1,"price":800}',
            '{"book":"manual","type":"snapshot","marks":{"B":0,"FICTION":850}}',
        ]
        plain = replay(events)
        detailed = replay(events, by_symbol=True)
        for base, row in zip(plain, detailed):
            parts = row.pop("by_symbol")
            self.assertEqual(row, base)
            for key in ("market", "pnl"):
                self.assertEqual(sum(p[key] for p in parts.values()), row[key])
        first, _, simulated, closed, reopened = replay(events, by_symbol=True)
        self.assertEqual(first["by_symbol"]["FICTION"]["units"], 8)
        self.assertEqual(simulated["by_symbol"]["FICTION"]["fees"], 30)
        self.assertEqual(set(closed["by_symbol"]), {"FICTION", "B"})
        self.assertEqual(closed["by_symbol"]["FICTION"], {
            "units": 0, "market": 0, "fees": 35, "pnl": -435,
        })
        self.assertEqual(reopened["by_symbol"]["FICTION"]["pnl"], -385)
        self.assertEqual(reopened["by_symbol"]["B"]["pnl"], -201)

    def test_no_checkpoints(self):
        with self.assertRaisesRegex(ValueError, "at least one snapshot"):
            replay(LINES[:4])

    def test_bad_events(self):
        for line in [
            "[]", "{", '{"book":"a","type":"transfer","cents":true}',
            '{"book":"a","type":"transfer","cents":1,"fee":5}',
            '{"book":"a","type":"snapshot","marks":{"X":1,"X":2}}',
            '{"book":"a","type":"snapshot","marks":[]}',
            '{"book":" ","type":"snapshot","marks":{}}',
            '{"book":"a","type":"fill","symbol":"X","units":1,"price":1}',
        ]:
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "line 1:"):
                replay([line])

    def test_cli_validates_before_printing(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "fiction.jsonl"
            command = [sys.executable, "-B", Path(__file__).with_name("replay.py"), path]
            path.write_text("\n".join(LINES), encoding="utf-8-sig")
            result = subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertEqual([json.loads(s) for s in result.stdout.splitlines()], replay(LINES))
            detailed = subprocess.run([*command, "--changes", "--by-symbol"], capture_output=True,
                                      text=True, check=True)
            rows = [json.loads(s) for s in detailed.stdout.splitlines()]
            self.assertEqual([r["changes"]["pnl"] for r in rows], [380, 0, 430])
            self.assertEqual(rows[2]["by_symbol"]["FICTION"]["pnl"], 430)
            with path.open("a", encoding="utf-8") as f:
                f.write("\n{}")
            before = path.read_bytes()
            invalid = subprocess.run([*command, "--changes"], capture_output=True, text=True)
            self.assertEqual(invalid.returncode, 2)
            self.assertIn("line 10:", invalid.stderr)
            self.assertEqual(invalid.stdout, "")
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("line 10:", result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertEqual(before, path.read_bytes())
