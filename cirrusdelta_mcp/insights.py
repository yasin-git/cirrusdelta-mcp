"""Transparent, calendar-adjusted signals using only explicit closed months."""

from decimal import localcontext

from cirrusdelta_mcp.adapters import BASIS, next_month
from cirrusdelta_mcp.billing import ZERO, instant, money, stamp


def monthly(ledger, currency, last_closed, threshold_pct=25):
    if not 1 <= threshold_pct <= 1000:
        raise ValueError("threshold_pct must be between 1 and 1000")
    cutoff = instant(last_closed)
    history = sorted(
        (start, period)
        for (code, start), period in ledger.periods.items()
        if code == currency and start <= cutoff
    )[-4:]
    error = "Choose four consecutive complete UTC calendar months in one currency"
    if len(history) != 4 or history[-1][0] != cutoff:
        raise ValueError(error)
    for i, (start, period) in enumerate(history):
        if (
            start.day != 1
            or start.time().isoformat() != "00:00:00"
            or period.end != next_month(start)
            or (i and history[i - 1][1].end != start)
        ):
            raise ValueError(error)
    with localcontext() as ctx:
        ctx.prec = 50
        totals = [sum(p.amounts.values(), ZERO) for _, p in history]
        days = [(p.end - start).days for start, p in history]
        prior = sum(totals[:3], ZERO)
        prior_days = sum(days[:3])
        expected = prior * days[3] / prior_days
        gap = totals[3] * prior_days - prior * days[3]
        change = None
        flag = "no_positive_baseline"
        if prior > 0:
            denom = prior * days[3]
            change = format(gap * 100 / denom, ".2f")
            flag = "within_threshold"
            if abs(gap) * 100 >= threshold_pct * denom:
                flag = "increase" if gap > 0 else "decrease"
        upcoming = history[-1][1].end
        end = next_month(upcoming)
        estimate = sum(totals[1:], ZERO) * (end - upcoming).days / sum(days[1:])
        return dict(
            source=ledger.source,
            basis=BASIS[ledger.source],
            currency=currency,
            baseline_start=stamp(history[0][0]),
            last_closed=stamp(cutoff),
            actual=money(totals[-1]),
            expected=format(expected, ".6f"),
            threshold_pct=threshold_pct,
            change_pct=change,
            signal=flag,
            forecast_start=stamp(upcoming),
            forecast_end=stamp(end),
            forecast=format(estimate, ".6f"),
            caveat="Assumes complete exports and a constant daily rate. Includes signed credits and one-off charges. No causal inference.",
        )
