# Stock Investment Lab | Offline ledger demo

Why did profit jump after a deposit? Subtracting only the opening balance
from current equity counts later transfers as investment gains. This small
rewrite isolates that accounting problem from a larger portfolio experiment.
It reuses the idea of comparing independent books, not the original source
files, database, user interface, or account history.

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
