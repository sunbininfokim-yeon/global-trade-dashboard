"""Monthly spending limit for the Gemini sorting. The ledger lives in the pool itself.

Prices are the public list prices of the flash-lite tier (2026-12), the exchange
rate is a round figure: this is a brake, not an invoice. Translation in
commodity_reports has its own calls and is not counted here.
"""
WON_LIMIT = 500
WON_PER_USD = 1400
USD_IN, USD_OUT = 0.30 / 1e6, 2.50 / 1e6
KEEP_MONTHS = 6


class Budget:
    def __init__(self, ledger=None, month="", limit=WON_LIMIT):
        self.ledger = {k: dict(v) for k, v in sorted((ledger or {}).items())[-KEEP_MONTHS:]}
        self.month, self.limit = month, limit
        self.row = self.ledger.setdefault(month, {"in": 0, "out": 0, "calls": 0})

    @property
    def won(self):
        return (self.row["in"] * USD_IN + self.row["out"] * USD_OUT) * WON_PER_USD

    @property
    def open(self):
        return self.won < self.limit

    def add(self, payload):
        usage = payload.get("usageMetadata") or {}
        self.row["calls"] += 1
        self.row["in"] += usage.get("promptTokenCount") or 0
        # Thinking is billed as output.
        self.row["out"] += (usage.get("candidatesTokenCount") or 0) + (usage.get("thoughtsTokenCount") or 0)

    def line(self):
        return f"{self.month}: in {self.row['in']:,} out {self.row['out']:,} calls {self.row['calls']} = {self.won:.0f}/{self.limit}원"
