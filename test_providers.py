import asyncio
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from cirrusdelta_mcp.billing import Ledger
from cirrusdelta_mcp.insights import monthly

ROOT = Path(__file__).resolve().parent
APRIL = "2026-04-01T00:00:00Z"


def example(name):
    return ROOT / "examples" / (name + ".csv")


@pytest.mark.parametrize(
    "source,currency,actual,signal,pct,forecast",
    [
        ("aws", "USD", "450", "increase", "50.00", "362.247191"),
        ("azure", "EUR", "300", "within_threshold", "0.00", "310.000000"),
        ("gcp", "USD", "210", "decrease", "-30.00", "278.651685"),
    ],
)
def test_outlook(source, currency, actual, signal, pct, forecast):
    ledger = Ledger(example(source), source)
    report = monthly(ledger, currency, APRIL)
    assert report["actual"] == actual
    assert report["expected"] == "300.000000"
    assert report["signal"] == signal
    assert report["change_pct"] == pct
    assert report["forecast"] == forecast
    assert report["forecast_start"] == "2026-05-01T00:00:00Z"
    assert report["forecast_end"] == "2026-06-01T00:00:00Z"
    assert report["source"] == source
    assert ledger.compare(currency, ledger.inventory()[2]["start"], APRIL)["after"] == actual


def test_gcp_credit():
    r = Ledger(example("gcp"), "gcp").compare("USD", "2026-03-01T00:00:00Z", APRIL)
    assert r["drivers"][0]["category"] == "Credit"
    assert r["drivers"][0]["delta"] == "-90"
    assert r["delta"] == "-100"


def test_zero_baseline(tmp_path):
    path = tmp_path / "zero.csv"
    path.write_text(example("aws").read_text().replace(",310", ",0").replace(",280", ",0"))
    report = monthly(Ledger(path, "aws"), "USD", APRIL)
    assert report["signal"] == "no_positive_baseline"
    assert report["change_pct"] is None


def test_threshold():
    ledger = Ledger(example("aws"), "aws")
    assert monthly(ledger, "USD", APRIL, 50)["signal"] == "increase"
    assert monthly(ledger, "USD", APRIL, 51)["signal"] == "within_threshold"


@pytest.mark.parametrize(
    "source,old,new",
    [
        ("azure", "02/28/2026", "02/27/2026"),
        ("gcp", "202602", "202613"),
        ("aws", "2026-01-01T00:00:00Z", "2026-01-01"),
    ],
)
def test_bad_date(tmp_path, source, old, new):
    path = tmp_path / "bad.csv"
    path.write_text(example(source).read_text().replace(old, new))
    with pytest.raises(ValueError, match="timestamp"):
        Ledger(path, source)


@pytest.mark.parametrize("month", ["2026-02-01T00:00:00Z", "2026-06-01T00:00:00Z"])
def test_missing_history(month):
    with pytest.raises(ValueError, match="four consecutive"):
        monthly(Ledger(example("aws"), "aws"), "USD", month)


@pytest.mark.parametrize("value", ["0001-01-01T00:00:00+01:00", "9999-12-31T23:00:00-03:00"])
def test_unrepresentable_utc_month(value):
    with pytest.raises(ValueError, match="UTC range"):
        monthly(Ledger(example("aws"), "aws"), "USD", value)


def test_forecast_end_out_of_range(tmp_path):
    path = tmp_path / "late.csv"
    text = example("gcp").read_text()
    for i in range(4):
        text = text.replace(str(202601 + i), str(999908 + i))
    path.write_text(text)
    with pytest.raises(ValueError, match="Next month"):
        monthly(Ledger(path, "gcp"), "USD", "9999-11-01T00:00:00Z")


def test_gap(tmp_path):
    path = tmp_path / "gap.csv"
    path.write_text(example("gcp").read_text().replace("202602", "202512"))
    with pytest.raises(ValueError, match="four consecutive"):
        monthly(Ledger(path, "gcp"), "USD", APRIL)


def test_wrong_profile():
    with pytest.raises(ValueError, match="columns"):
        Ledger(example("gcp"), "azure")


def test_monthly_stdio():
    async def run():
        params = StdioServerParameters(
            command=sys.executable,
            args=[str(ROOT / "server.py"), "--source", "aws", "--csv", str(example("aws"))],
        )
        async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
            await client.initialize()
            args = dict(currency="USD", last_closed=APRIL)
            result = await client.call_tool("monthly_insights", args)
            assert not result.isError
            assert result.structuredContent["change_pct"] == "50.00"
            assert (await client.call_tool("monthly_insights", dict(args, threshold_pct=0))).isError

    asyncio.run(run())
