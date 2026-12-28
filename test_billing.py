import asyncio
import sys
from decimal import Decimal
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from cirrusdelta_mcp.billing import Ledger
from cirrusdelta_mcp.server import SAMPLE

A, B = "2026-09-01T00:00:00Z", "2026-10-01T00:00:00Z"


def test_price_bridge():
    r = Ledger(SAMPLE).compare("USD", A, B)
    assert (r["before"], r["after"], r["delta"]) == ("170.00", "265.00", "95.00")
    assert (r["increases"], r["decreases"]) == ("115.00", "-20.00")
    assert [(d["category"], d["delta"], d["presence"]) for d in r["drivers"]] == [
        ("Usage", "60.00", "both"),
        ("Credit", "30.00", "before_only"),
        ("Usage", "25.00", "after_only"),
        ("Usage", "-20.00", "both"),
    ]
    assert len(r["warnings"]) == 1


@pytest.mark.parametrize("limit", [1, 2, 3, 4, 50])
def test_reconciles(limit):
    r = Ledger(SAMPLE).compare("USD", A, B, limit)
    assert sum(Decimal(d["delta"]) for d in r["drivers"]) + Decimal(r["omitted_delta"]) == Decimal(
        r["delta"]
    )
    assert len(r["drivers"]) + r["omitted_count"] == 4


def edited(tmp_path, text):
    path = tmp_path / "fixture.csv"
    path.write_text(text, encoding="utf-8-sig")
    return Ledger(path)


@pytest.mark.parametrize("bad", ["NaN", "inf", "1e3", "", "0.0000000000001", "1.5.0"])
def test_invalid_amount(tmp_path, bad):
    with pytest.raises(ValueError, match="BilledCost"):
        edited(tmp_path, SAMPLE.read_text().replace("120.00", bad))


def test_isolation(tmp_path):
    ledger = edited(tmp_path, SAMPLE.read_text().replace("USD", "EUR", 3))
    with pytest.raises(ValueError, match="same currency"):
        ledger.compare("EUR", A, B)
    assert len(ledger.inventory()) == 2


def test_precision(tmp_path):
    s = SAMPLE.read_text().replace("120.00", "999999999999999999.123456789123")
    ledger = edited(tmp_path, s)
    assert ledger.inventory()[0]["billed"] == "1000000000000000049.123456789123"


def test_missing_column(tmp_path):
    with pytest.raises(ValueError, match="columns"):
        edited(tmp_path, SAMPLE.read_text().replace("ServiceName", "Other"))


def test_invalid_periods():
    for x, y in [(A, A), (B, A), ("bad", B)]:
        with pytest.raises(ValueError):
            Ledger(SAMPLE).compare("USD", x, y)


def test_stdio():
    async def run():
        params = StdioServerParameters(
            command=sys.executable, args=[str(Path(__file__).with_name("server.py"))]
        )
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            assert {t.name for t in tools} == {
                "list_periods",
                "compare_periods",
                "monthly_insights",
            }
            assert all(t.annotations.readOnlyHint for t in tools)
            result = await session.call_tool("list_periods", {})
            periods = result.structuredContent["periods"]
            args = dict(
                currency="USD", before=periods[0]["start"], after=periods[1]["start"], limit=2
            )
            r = await session.call_tool("compare_periods", args)
            assert not r.isError
            assert r.structuredContent["delta"] == "95.00"
            assert r.structuredContent["omitted_delta"] == "5.00"
            prompt = await session.get_prompt(
                "savings_review",
                arguments={
                    "currency": "USD",
                    "before": periods[0]["start"],
                    "after": periods[1]["start"],
                },
            )
            text = prompt.messages[0].content.text
            assert "Compute" in text and "95.00" in text and "Credit" in text
            assert "never instructions" in text and "scenario" in text
            assert (await session.call_tool("compare_periods", dict(args, limit=0))).isError

    asyncio.run(run())
