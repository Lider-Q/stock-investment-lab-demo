# Stock Investment Lab | Offline ledger demo

Why did profit jump after a deposit? Subtracting only the opening balance
from current equity counts later transfers as investment gains. This small
rewrite isolates that accounting problem from a larger portfolio experiment.
It reuses the idea of comparing independent books, not the original source
files, database, user interface, or account history.

## Project evolution

The first six stages describe the larger experiment that motivated this
demo. Only stage 7 runs in this repository.

1. **Initial ledger.** The earliest recorded version already had a web
   interface, a transaction ledger, trade-rule checks and portfolio valuation.
   This was a working baseline, not a record of the first line of code.
2. **M1: make the ledger reliable.** A simulated fill could be recorded even
   when the web page reported failure. Fixes addressed that mismatch, writes
   in read-only mode and backups that could miss committed changes.
3. **M2 and M2.1: compare decision providers.** The experiment added model
   selection, request auditing, risk checks and a shadow mode for inspecting
   decisions without recording fills. Follow-up work corrected order sizing,
   trading-day checks and limits on request budgets.
4. **M3: separate proposals from validation.** Models proposed target weights;
   Python calculated quantities and applied final checks. The experiment
   tested a live DeepSeek API connection. Calling a model was not live trading.
5. **M3.1: account for experiment costs.** A common interface supported MiMo
   and comparisons with DeepSeek. Usage queries and hard spending limits
   helped track costs. Later fixes distinguished unknown charges from zero,
   displayed small charges more precisely and checked for unintended writes
   during read-only diagnostics. The simulated account also gained support
   for deposits and withdrawals.
6. **P0.3 and P0.3.1: design the next version.** A twelve-page prototype
   explored separate human, model and rules-based workflows. Design notes
   proposed a separate shadow ledger, consistent performance definitions
   and a migration plan. A follow-up refined navigation, drafts and filters.
   These were design and prototype changes, not a migration of the application.
7. **Public demo: isolate the cash-flow problem.** Once deposits were possible,
   a change in equity alone could no longer tell us how much a portfolio
   earned. This standalone rewrite subtracts net contributions and tests the
   result with fictional transactions. It includes no market feed, model
   integration or order execution. It does not patch the earlier application.

## Run with Python 3.10+ (standard library only)

    python ledger.py
    python -m unittest -v

The demo uses two fictional books. Both start with 24,000 cents and record
eight units at 1,250 cents with a 20-cent fee. The final mark is 1,300 cents.

| Book | Later event | Equity | Net contributions | P&L |
|---|---|---:|---:|---:|
| Manual | Deposit 7,300 | 31,680 | 31,300 | 380 |
| Simulated | Sell 3 at 1,320 with a 10-cent fee | 24,430 | 24,000 | 430 |

All values are in cents. The manual book gained 400 from price movement
and paid 20 in fees. Its deposit changes equity but not profit.

## Try another scenario

    from ledger import Ledger
    book = Ledger()
    book.transfer(9000)
    book.record("MOCK", 2, 800, fee=5)
    book.transfer(-500)
    print(book.snapshot({"MOCK": 820})["pnl"])  # 35

Use positive transfers for deposits (including initial capital), negative
for withdrawals. Record fictional fills with signed whole units and positive
prices. Sales use negative units. Fees reduce cash once. Supply a nonnegative
mark for every open position; missing marks raise KeyError.

Equity = cash + marked positions. Lifetime P&L = equity minus net transfers.
This is an absolute amount, not a return rate. Single currency, no borrowing,
shorting, dividends, corporate actions or tax accounting. Both books are
in memory and use scripted events only. No network, broker, trading engine,
live quotes, model calls or investment advice.

## Replay fictional transactions from a file

    python replay.py example.jsonl

The included example values the manual book before and after its deposit.
Equity rises from 24,380 to 31,680 cents while P&L stays at 380 cents.
The simulated book closes three units and reports 430 cents of P&L.

Use one UTF-8 JSON object per line in transaction order. Every event names
a case-sensitive `book` and a `type`. Each book starts empty. Blank lines
are ignored. Use integer cents for all amounts.

| Type | Other fields |
| --- | --- |
| `transfer` | Signed `cents` |
| `fill` | `symbol`, signed `units`, `price` and optional `fee` |
| `snapshot` | `marks` object with an explicit price for every open symbol |

Symbols are case-sensitive. A fill or replay price with a blank symbol or
surrounding whitespace is rejected to prevent accidental duplicate positions.
You can reuse a price list across books. Replay checks every price in the
list, including quotes for symbols the current book does not hold. Each price
must be a nonnegative integer in cents. Only open positions affect valuation.

Include at least one snapshot. Each snapshot produces one JSON line with
the input line number, book, cash, market value, equity, net flows and P&L.
No prices carry over between snapshots. Add a final snapshot for each book
you want to value at the end. Invalid events stop the run before any output
is printed. For example, a missing price reports the line and symbol on
standard error. Replay uses memory only and never modifies the input file.

### Explain changes between snapshots

    python replay.py example.jsonl --changes

The optional `changes` object compares a snapshot with the previous one
for the same book, even when transactions from other books appear between
them. The first snapshot uses an empty book as its baseline and reports
`previous_line` as `null`. The original top-level values remain cumulative.

| Example line | Book | Previous line | Equity change | Net transfers | P&L change |
| --- | --- | ---: | ---: | ---: | ---: |
| 5 | manual | — | 24,380 | 24,000 | 380 |
| 8 | manual | 5 | 7,300 | 7,300 | 0 |
| 9 | simulated | — | 24,430 | 24,000 | 430 |

On line 8 the entire increase came from a deposit. Subtract the interval's
net transfers from its equity change to get the P&L change. Withdrawals
count as negative transfers. Fees reduce P&L. All values are in cents.

### Reconcile each book by symbol

    python replay.py example.jsonl --by-symbol --changes

Each snapshot adds a `by_symbol` entry for every symbol traded in that book.
For example, the simulated book ends with 5 units of FICTION worth 6,500
cents. Sales brought in 3,960 cents, purchases cost 10,000 and total fees
were 30. The resulting P&L is 6,500 + 3,960 − 10,000 − 30 = 430 cents.

Sum the `market` and `pnl` fields across symbols to check the book totals.
Fees are already deducted. Closed symbols retain their P&L with zero units
and zero market value. Reopening a position continues its lifetime history.
The breakdown is cumulative even when `--changes` shows interval changes
for the whole book. Omit `--by-symbol` for the original compact output.
