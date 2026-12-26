"""Exact reconciliation of signed billed amounts in one local export."""

import csv
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from pathlib import Path

from cirrusdelta_mcp.adapters import FORMATS, normalize

ZERO = Decimal(0)


def instant(value: str) -> datetime:
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError("timezone required")
    try:
        return result.astimezone(timezone.utc)
    except OverflowError:
        raise ValueError("Timestamp is outside the supported UTC range") from None


def stamp(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def money(value: Decimal) -> str:
    return format(value or ZERO, "f")


@dataclass
class Period:
    end: datetime
    amounts: dict[tuple[str, str], Decimal] = field(default_factory=lambda: defaultdict(Decimal))
    rows: int = 0


class Ledger:
    def __init__(self, path: Path, source: str = "focus"):
        self.source = source
        columns = FORMATS[source]
        self.periods: dict[tuple[str, datetime], Period] = {}
        with path.open(encoding="utf-8-sig", newline="") as stream, localcontext() as ctx:
            # 18 integer + 12 fractional digits, plus up to 7 digits for sums.
            ctx.prec = 40
            reader = csv.DictReader(stream, strict=True)
            header = reader.fieldnames or []
            if len(set(header)) != len(header) or not set(columns).issubset(header):
                raise ValueError("Missing required or duplicate CSV columns")
            for index, row in enumerate(reader, 1):
                if index > 1_000_000:
                    raise ValueError("Export exceeds one million rows")
                if None in row or None in row.values():
                    raise ValueError(f"Wrong field count at line {reader.line_num}")
                try:
                    start, end, currency, service, category, amount = normalize(
                        source, [row[k].strip() for k in columns]
                    )
                    left, right = instant(start), instant(end)
                except (ValueError, OverflowError):
                    raise ValueError(f"Invalid timestamp at line {reader.line_num}") from None
                if right <= left or not re.fullmatch("[A-Z]{3}", currency):
                    raise ValueError(f"Invalid period or currency at line {reader.line_num}")
                if not service or not category or max(len(service), len(category)) > 160:
                    raise ValueError(f"Invalid service or category at line {reader.line_num}")
                if not re.fullmatch(r"[+-]?[0-9]{1,18}(?:\.[0-9]{1,12})?", amount):
                    raise ValueError(f"Invalid BilledCost at line {reader.line_num}")
                key = (currency, left)
                if key not in self.periods:
                    self.periods[key] = Period(right)
                period = self.periods[key]
                if period.end != right:
                    raise ValueError(f"Conflicting end times at line {reader.line_num}")
                period.amounts[service, category] += Decimal(amount)
                period.rows += 1
        if not self.periods:
            raise ValueError("No billing rows")

    def inventory(self) -> list[dict]:
        with localcontext() as ctx:
            ctx.prec = 40
            return [
                dict(
                    currency=currency,
                    start=stamp(start),
                    end=stamp(p.end),
                    rows=p.rows,
                    billed=money(sum(p.amounts.values(), ZERO)),
                )
                for (currency, start), p in sorted(self.periods.items())
            ]

    def compare(self, currency: str, before: str, after: str, limit: int = 10) -> dict:
        if not 1 <= limit <= 50:
            raise ValueError("limit must be between 1 and 50")
        try:
            first, second = instant(before), instant(after)
            old, new = self.periods[currency, first], self.periods[currency, second]
        except (ValueError, OverflowError, KeyError):
            raise ValueError("Choose two listed periods in the same currency") from None
        if old.end > second:
            raise ValueError("Periods must be chronological and non-overlapping")
        with localcontext() as ctx:
            ctx.prec = 40
            previous = sum(old.amounts.values(), ZERO)
            current = sum(new.amounts.values(), ZERO)
            changes = []
            for key in old.amounts.keys() | new.amounts.keys():
                a, b = old.amounts.get(key, ZERO), new.amounts.get(key, ZERO)
                if a != b:
                    changes.append((b - a, key, a, b))
            changes.sort(key=lambda x: (-abs(x[0]), x[1]))
            drivers = [
                dict(
                    service=key[0],
                    category=key[1],
                    before=money(a),
                    after=money(b),
                    delta=money(delta),
                    presence="both"
                    if key in old.amounts and key in new.amounts
                    else "after_only"
                    if key in new.amounts
                    else "before_only",
                )
                for delta, key, a, b in changes[:limit]
            ]
            increases = sum((d for d, *_ in changes if d > 0), ZERO)
            decreases = sum((d for d, *_ in changes if d < 0), ZERO)
            omitted = sum((d for d, *_ in changes[limit:]), ZERO)
            warnings = []
            if old.end - first != new.end - second:
                warnings.append("Different period lengths. Totals are not normalized.")
            if old.end != second:
                warnings.append("Periods are not adjacent.")
            return dict(
                currency=currency,
                before_start=stamp(first),
                after_start=stamp(second),
                before=money(previous),
                after=money(current),
                delta=money(current - previous),
                increases=money(increases),
                decreases=money(decreases),
                drivers=drivers,
                omitted_count=max(0, len(changes) - limit),
                omitted_delta=money(omitted),
                warnings=warnings,
            )
