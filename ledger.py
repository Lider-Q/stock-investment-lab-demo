"""Offline accounting for fictional fills. Monetary values are integer cents."""
from dataclasses import dataclass, field


def amount(value, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError(f"expected an integer >= {minimum}")
    return value


def validate_symbol(symbol):
    if not isinstance(symbol, str) or not symbol or symbol != symbol.strip():
        raise ValueError("expected a nonempty symbol without outer whitespace")


@dataclass
class Ledger:
    cash: int = field(default=0, init=False)
    contributed: int = field(default=0, init=False)
    positions: dict[str, int] = field(default_factory=dict, init=False)

    def transfer(self, cents):
        """Positive deposits, negative withdrawals, including opening capital."""
        if type(cents) is not int or not cents or self.cash + cents < 0:
            raise ValueError("invalid cash flow")
        self.cash += cents
        self.contributed += cents

    def record(self, symbol, units, price, fee=0):
        """Record an already simulated fill: buys positive, sales negative."""
        validate_symbol(symbol)
        if type(units) is not int or not units:
            raise ValueError("nonzero whole units required")
        balance = self.cash - units * amount(price) - amount(fee, 0)
        holding = self.positions.get(symbol, 0) + units
        if balance < 0 or holding < 0:
            raise ValueError("insufficient cash or units")
        self.cash = balance
        if holding:
            self.positions[symbol] = holding
        else:
            del self.positions[symbol]

    def snapshot(self, marks):
        """Missing marks raise KeyError; no price fallback."""
        market = 0
        for symbol, units in self.positions.items():
            if symbol not in marks:
                raise KeyError(symbol)
            market += units * amount(marks[symbol], 0)
        equity = self.cash + market
        return dict(cash=self.cash, market=market, equity=equity,
                    net_flows=self.contributed, pnl=equity - self.contributed)


def demo():
    manual, simulated = Ledger(), Ledger()
    for book in (manual, simulated):
        book.transfer(24000)
        book.record("FICTION", 8, 1250, 20)
    manual.transfer(7300)
    simulated.record("FICTION", -3, 1320, 10)
    for name, book in [("manual", manual), ("simulated", simulated)]:
        print(name, book.snapshot({"FICTION": 1300}))


if __name__ == "__main__":
    demo()
