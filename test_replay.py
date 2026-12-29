import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from replay import replay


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

    def test_missing_mark_is_not_carried_forward(self):
        with self.assertRaisesRegex(ValueError, "line 7: missing mark for 'FICTION'"):
            replay([*LINES[:5], "", '{"book":"manual","type":"snapshot","marks":{}}'])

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
            with path.open("a", encoding="utf-8") as f:
                f.write("\n{}")
            before = path.read_bytes()
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("line 10:", result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertEqual(before, path.read_bytes())
