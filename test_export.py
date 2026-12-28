from datetime import date
from unittest.mock import Mock

import pytest
from cirrusdelta_mcp.aws_export import export
from cirrusdelta_mcp.billing import Ledger

START, END = date(2025, 1, 1), date(2025, 2, 1)


def page(amount, token=None, estimated=False):
    period = dict(
        TimePeriod=dict(Start=str(START), End=str(END)),
        Estimated=estimated,
        Groups=[
            dict(
                Keys=["Compute", "Usage" if amount == "100" else "Credit"],
                Metrics={"UnblendedCost": dict(Amount=amount, Unit="USD")},
            )
        ],
    )
    return dict(ResultsByTime=[period], NextPageToken=token)


def test_export(tmp_path):
    client = Mock()
    client.get_cost_and_usage.side_effect = [page("100", "cursor"), page("-7.25")]
    output = tmp_path / "out.csv"
    export(client, START, END, output)
    assert Ledger(output, "ce").inventory()[0]["billed"] == "92.75"
    a, b = client.get_cost_and_usage.call_args_list
    assert a.kwargs["GroupBy"] == [
        dict(Type="DIMENSION", Key=k) for k in ("SERVICE", "RECORD_TYPE")
    ]
    assert b.kwargs == dict(a.kwargs, NextPageToken="cursor")
    with pytest.raises(ValueError, match="new output"):
        export(client, START, END, output)
    assert client.get_cost_and_usage.call_count == 2


@pytest.mark.parametrize(
    "responses,limit",
    [
        ([page("1", "next")], 1),
        ([page("1", "next"), page("2", "next")], 2),
        ([page("1", estimated=True)], 2),
        ([dict(ResultsByTime=[])], 2),
    ],
)
def test_refuse_partial(tmp_path, responses, limit):
    client = Mock()
    client.get_cost_and_usage.side_effect = responses
    output = tmp_path / "out.csv"
    with pytest.raises(ValueError):
        export(client, START, END, output, limit)
    assert not output.exists()


def test_bad_bounds(tmp_path):
    client = Mock()
    with pytest.raises(ValueError):
        export(client, END, START, tmp_path / "out.csv")
    client.get_cost_and_usage.assert_not_called()
