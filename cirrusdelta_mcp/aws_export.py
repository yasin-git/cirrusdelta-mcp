"""Explicit, bounded Cost Explorer export. Never invoked by the MCP server."""

import argparse
import csv
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from .adapters import FORMATS, next_month
from .billing import Ledger


def export(client, start, end, output, max_pages=20):
    if start.day != 1 or end.day != 1 or start >= end or end > datetime.now(timezone.utc).date():
        raise ValueError("Use closed calendar months and an exclusive end date")
    if output.exists() or not output.parent.is_dir():
        raise ValueError("Choose a new output file in an existing private directory")
    request = dict(
        TimePeriod={"Start": start.isoformat(), "End": end.isoformat()},
        Granularity="MONTHLY",
        Metrics=["UnblendedCost"],
        GroupBy=[{"Type": "DIMENSION", "Key": key} for key in ("SERVICE", "RECORD_TYPE")],
    )
    seen = set()
    months = set()
    with TemporaryDirectory(dir=output.parent) as temp:
        snapshot = Path(temp) / "snapshot.csv"
        with snapshot.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(FORMATS["focus"])
            for _ in range(max_pages):
                response = client.get_cost_and_usage(**request)
                for period in response["ResultsByTime"]:
                    if period.get("Estimated", True):
                        raise ValueError("Estimated or unconfirmed month. Try an earlier period")
                    left = date.fromisoformat(period["TimePeriod"]["Start"])
                    right = date.fromisoformat(period["TimePeriod"]["End"])
                    if not start <= left < end or left.day != 1 or right != next_month(left):
                        raise ValueError("Unexpected billing period")
                    for item in period["Groups"]:
                        service, category = item["Keys"]
                        metric = item["Metrics"]["UnblendedCost"]
                        writer.writerow(
                            [
                                f"{left}T00:00:00Z",
                                f"{right}T00:00:00Z",
                                metric["Unit"],
                                service,
                                category,
                                format(Decimal(metric["Amount"]), "f"),
                            ]
                        )
                        months.add(left)
                token = response.get("NextPageToken")
                if not token:
                    break
                if token in seen:
                    raise ValueError("Repeated pagination token")
                seen.add(token)
                request["NextPageToken"] = token
            else:
                raise ValueError("Page budget exhausted. No partial export saved")
        if len(months) != (end.year - start.year) * 12 + end.month - start.month:
            raise ValueError("Missing billing month. No partial export saved")
        Ledger(snapshot)
        # Publish the completed private file without overwriting an existing path.
        snapshot.chmod(0o600)
        output.hardlink_to(snapshot)


def main():
    parser = argparse.ArgumentParser(description="Read AWS Cost Explorer. API charges may apply.")
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True, help="Exclusive end")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile")
    parser.add_argument(
        "--max-pages", type=int, default=20, choices=range(1, 101), metavar="1..100"
    )
    parser.add_argument("--allow-paid-api", action="store_true", required=True)
    args = parser.parse_args()
    try:
        import boto3
        from botocore.config import Config
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError:
        parser.error("Install the aws extra before exporting")
    try:
        client = boto3.Session(profile_name=args.profile).client(
            "ce", region_name="us-east-1", config=Config(retries={"total_max_attempts": 1})
        )
        export(client, args.start, args.end, args.output, args.max_pages)
    except (BotoCoreError, ClientError) as exc:
        parser.error(
            f"AWS request failed ({type(exc).__name__}). Check credentials and permissions."
        )
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
