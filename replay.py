"""Replay fictional ledger events from a local JSON Lines file."""
import argparse
import json
from pathlib import Path

from ledger import Ledger


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate field {key!r}")
        result[key] = value
    return result


def replay(lines):
    """Validate the whole input before returning any valuation checkpoints."""
    books = {}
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
                book.record(**event)
            elif action == "snapshot" and event.keys() == {"marks"}:
                marks = event["marks"]
                if not isinstance(marks, dict):
                    raise ValueError("marks must be an object")
                try:
                    values = book.snapshot(marks)
                except KeyError as exc:
                    raise ValueError(f"missing mark for {exc.args[0]!r}") from exc
                checkpoints.append({"line": number, "book": name, **values})
            else:
                raise ValueError(f"invalid event type or fields for {action!r}")
        except ValueError as exc:
            raise ValueError(f"line {number}: {exc}") from exc
    if not checkpoints:
        raise ValueError("at least one snapshot is required")
    return checkpoints


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path)
    args = parser.parse_args()
    try:
        with args.events.open(encoding="utf-8-sig") as source:
            checkpoints = replay(source)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    for row in checkpoints:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
