"""Replay fictional ledger events from a local JSON Lines file."""
import argparse
import json
from pathlib import Path

from ledger import Ledger, amount, validate_symbol


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate field {key!r}")
        result[key] = value
    return result


def symbol_breakdown(book, marks, history):
    """Include closed positions so gains and losses still reconcile."""
    result = {}
    for symbol, totals in history.items():
        units = book.positions.get(symbol, 0)
        market = units * marks[symbol] if units else 0
        result[symbol] = {
            "units": units, "market": market, "fees": totals["fees"],
            "pnl": market + totals["cash_delta"],
        }
    return result


def replay(lines, *, by_symbol=False):
    """Validate the whole input before returning any valuation checkpoints."""
    books = {}
    histories = {}
    checkpoints = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line, object_pairs_hook=unique_fields)
            if not isinstance(event, dict):
                raise ValueError("expected an event object")
            name = event.pop("book", None)
            if not isinstance(name, str) or not name.strip() or name != name.strip():
                raise ValueError("expected a book name without outer whitespace")
            if name not in books:
                books[name] = Ledger()
            book = books[name]
            action = event.pop("type", None)
            if action == "transfer" and event.keys() == {"cents"}:
                book.transfer(event["cents"])
            elif action == "fill" and event.keys() in (
                {"symbol", "units", "price"}, {"symbol", "units", "price", "fee"}
            ):
                before = book.cash
                book.record(**event)
                if by_symbol:
                    history = histories.setdefault(name, {})
                    totals = history.setdefault(event["symbol"], {"cash_delta": 0, "fees": 0})
                    # The ledger already includes fees in the change in cash.
                    totals["cash_delta"] += book.cash - before
                    totals["fees"] += event.get("fee", 0)
            elif action == "snapshot" and event.keys() == {"marks"}:
                marks = event["marks"]
                if not isinstance(marks, dict):
                    raise ValueError("marks must be an object")
                # A shared price list may contain symbols outside this book.
                # Validate the complete input even when a quote is unused.
                for symbol, price in marks.items():
                    validate_symbol(symbol)
                    try:
                        amount(price, 0)
                    except ValueError as exc:
                        raise ValueError(f"invalid mark for {symbol!r}: {exc}") from exc
                try:
                    values = book.snapshot(marks)
                except KeyError as exc:
                    raise ValueError(f"missing mark for {exc.args[0]!r}") from exc
                if by_symbol:
                    values["by_symbol"] = symbol_breakdown(book, marks, histories.get(name, {}))
                checkpoints.append({"line": number, "book": name, **values})
            else:
                raise ValueError(f"invalid event type or fields for {action!r}")
        except ValueError as exc:
            raise ValueError(f"line {number}: {exc}") from exc
    if not checkpoints:
        raise ValueError("at least one snapshot is required")
    return checkpoints


def with_changes(checkpoints):
    """Compare each valuation with the preceding one for the same book."""
    previous = {}
    for row in checkpoints:
        prior = previous.get(row["book"], {})
        changes = {"previous_line": prior.get("line")}
        for key in ("equity", "net_flows", "pnl"):
            changes[key] = row[key] - prior.get(key, 0)
        previous[row["book"]] = row
        yield {**row, "changes": changes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path)
    parser.add_argument("--changes", action="store_true",
                        help="include changes since each book's preceding snapshot")
    parser.add_argument("--by-symbol", action="store_true",
                        help="show cumulative units, market value, fees and P&L for each traded symbol")
    args = parser.parse_args()
    try:
        with args.events.open(encoding="utf-8-sig") as source:
            checkpoints = replay(source, by_symbol=args.by_symbol)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    output = with_changes(checkpoints) if args.changes else checkpoints
    for row in output:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
