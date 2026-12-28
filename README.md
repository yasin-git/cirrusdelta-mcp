<img src="assets/mark.svg" width="88" alt="CirrusDelta logo">

# CirrusDelta MCP

**v0.2.1** · [Offline dashboard](demo.html) · [Sample exports](examples) · [Change log](CHANGELOG.md) · [Contribute](CONTRIBUTING.md) · [MIT](LICENSE)

[Try the live dashboard](https://yasin-git.github.io/cirrusdelta-mcp/) · [Open the same demo offline](site/index.html)

Three read-only MCP tools turn one billing export into a period inventory, a signed cost comparison and a monthly spending outlook. The dashboard uses synthetic data only. The server reads one file at startup. The optional AWS exporter runs separately.

## Savings review with an MCP client

Choose the `savings_review` prompt in a client that supports MCP prompts. For the bundled example, set currency to USD, before to `2026-09-01T00:00:00Z` and after to `2026-10-01T00:00:00Z`. Review the prompt before sending. It includes up to 20 service and charge category changes, totals and period warnings. Your client's model generates the recommendations and may process this data remotely. There is no automatic model request.

For example, compute usage charges grew by USD 60. Review utilisation and peak load before changing instance sizes. A hypothetical 10% reduction on USD 180 means USD 18 less, assuming everything else remains fixed. A missing credit is a separate billing question.

## Optional AWS Cost Explorer export

Use an existing AWS profile with `ce:GetCostAndUsage` and Cost Explorer enabled. [AWS API calls can incur charges](https://aws.amazon.com/aws-cost-management/aws-cost-explorer/pricing/). The following example requests up to 20 pages and writes a new private snapshot. Change the dates and path first. The destination directory must exist and support hard links.

```sh
uv run --extra aws cirrusdelta-aws --profile my-profile --start 2026-01-01 --end 2026-05-01 --output ../private/ce.csv --allow-paid-api
uv run --frozen cirrusdelta-mcp --source ce --csv ../private/ce.csv --outlook USD 2026-04-01T00:00:00Z
```

The exporter requests monthly [UnblendedCost by service and record type](https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_GetCostAndUsage.html) across the profile's visible scope. End is exclusive. Use completed calendar months only. Estimated periods, missing months and truncated responses are rejected. The default server and Docker demo never use AWS credentials.

Compare two billing periods from a local CSV. The example answers “Why did the total go from USD 170 to USD 265?” without AWS credentials or a running cloud service.

| Service and charge category | September | October | Change (USD) |
|---|---:|---:|---:|
| Compute usage | 120 | 180 | +60 |
| Compute credit | −30 | 0 | +30 |
| Networking usage | 0 | 25 | +25 |
| Storage usage | 80 | 60 | −20 |
| **Total** | **170** | **265** | **+95** |

The credit appears only in September. The export alone cannot tell us why. October also has an extra day. The report compares billed totals without normalising by day.

## Explore the $95 change

Open [tour.html](tour.html) from the extracted project to switch between all changes, the two largest drivers and usage alone. This offline walkthrough uses fixed synthetic numbers. Use the server for your own exports.

## Run from the checkout

After the first sync, `uv run --frozen cirrusdelta-mcp --demo` prints the synthetic report. Use `uv run --frozen cirrusdelta-mcp` for MCP over stdio.

## Try the synthetic example

Open the bundled `demo.html` directly in a browser for an offline preview. To run the tools, install [uv](https://docs.astral.sh/uv/) and use Python 3.12. Run the following commands from the project root. The first sync may download dependencies.

```sh
git clone https://github.com/yasin-git/cirrusdelta-mcp.git
cd cirrusdelta-mcp
uv sync --frozen --python 3.12
uv run --frozen python server.py --demo
uv run --frozen python -m pytest -q
uv run --frozen ruff check .
```

See [demo.json](demo.json) for the expected report. To serve the example over stdio, run `uv run --frozen python server.py`. Use the following process configuration in a compatible MCP client, replacing the directory with the absolute path to this project.

```json
{
  "mcpServers": {
    "cirrusdelta": {
      "command": "uv",
      "args": ["--directory", "C:/path/to/cirrusdelta-mcp", "run", "--frozen", "python", "server.py"]
    }
  }
}
```

To use your own export append `"--csv", "C:/private/billing.csv"` to args. Keep the file outside the project. Restart to reload. The agent cannot choose a file path. Use a trusted client because it may send returned aggregates and labels to an external model.

## Ask the agent

> List my billing periods. Compare the two USD periods. Show the two biggest changes, the remaining net difference and any caveats. Separate usage from credits.

1. `list_periods()` returns available currencies, timestamps, row counts and totals.
2. `compare_periods(currency="USD", before="2026-09-01T00:00:00Z", after="2026-10-01T00:00:00Z", limit=2)` returns the two largest absolute changes (+60 and +30) and an omitted delta of +5. The sum is +95. Set limit from 1 to 50.

3. `monthly_insights(currency="USD", last_closed="2026-04-01T00:00:00Z", threshold_pct=25)` works with the four-month AWS example below. The default two-period example has insufficient history for this call.

## Monthly signals and estimates

```sh
uv run --frozen python server.py --source aws --csv examples/aws.csv --outlook USD 2026-04-01T00:00:00Z
uv run --frozen python server.py --source azure --csv examples/azure.csv --outlook EUR 2026-04-01T00:00:00Z
uv run --frozen python server.py --source gcp --csv examples/gcp.csv --outlook USD 2026-04-01T00:00:00Z
```

Omit `--outlook` to start the MCP server with that file. The same options can be appended to the MCP client's args array. Use absolute paths for files outside the project.

Select the **start** of a confirmed closed month. Four consecutive UTC calendar months in one currency are required. You must verify completeness because the server checks boundaries but cannot tell if a line item is missing.

- Expected cost = prior three months' signed total divided by their combined days, multiplied by days in the selected month.
- A change of at least 25% in either direction triggers a flag by default. The MCP threshold accepts 1 to 1000 percent. A nonpositive baseline produces a null percentage and no directional signal.
- Next month = latest three months' signed total, including the selected month, divided by their combined days and multiplied by next month's days. Estimates use six decimal places. Credits, refunds and one-time purchases influence the result. This simple projection cannot model seasonality or planned changes.

## Export profiles

Use one profile per process. Never add up these example accounts. Each profile has a different cost basis. Copy the header from the linked sample exactly. Include a single header when combining periods.

| Source | Input and limitations |
|---|---|
| [aws](examples/aws.csv) | Classic AWS CUR CSV. Uses [billing timestamps](https://docs.aws.amazon.com/cur/latest/userguide/billing-columns.html) and [lineItem/UnblendedCost](https://docs.aws.amazon.com/cur/latest/userguide/Lineitem-columns.html) grouped by product code and line type. Expects timezone-aware period boundaries. CUR 2.0 snake_case columns require conversion. |
| [azure](examples/azure.csv) | [MCA actual cost details](https://learn.microsoft.com/en-us/azure/cost-management-billing/dataset-schema/cost-usage-details-mca). Uses ProductName, chargeType and costInBillingCurrency before credits and taxes. Accepts MM/DD/YYYY or YYYY-MM-DD. Supply the last day of the calendar month as the inclusive end. Other date conventions and noncalendar cycles require conversion. |
| [gcp](examples/gcp.csv) | Flattened CSV from the [standard billing export](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/standard-usage). [Optional BigQuery SQL](gcp.sql) aggregates signed credits separately so multiple credits do not multiply costs. Replace table and months before use. Query execution may cost money. The server only reads the resulting CSV. |

## Docker

Run the sample with `docker compose run --build --rm -T cirrusdelta`. To start the stdio server instead, run `docker compose run --rm -T cirrusdelta --source aws --csv examples/aws.csv` after building. The container uses a read-only filesystem with networking disabled.

```sh
docker build -t cirrusdelta:local .
docker run --rm --network none --read-only cirrusdelta:local --demo
docker run --rm -i --network none --read-only cirrusdelta:local --source aws --csv examples/aws.csv
```

Use the last command for stdio. For a private export, mount one file read-only with `--mount type=bind,src=/absolute/report.csv,dst=/data/report.csv,readonly` before the image name and specify `--csv /data/report.csv`. The container runs as UID 10001. Keep private data out of the build context.

## Default FOCUS-inspired CSV contract

Use [sample.csv](cirrusdelta_mcp/sample.csv) as a template. This is a six-column subset inspired by [FOCUS 1.2 billing periods](https://focus.finops.org/docs/specification/v1-2/columns/cost-and-usage/billing-period-start/). It does not validate the entire standard or ingest raw provider exports automatically.

- UTF-8, comma-delimited, one header, at most one million data rows. Additional columns are ignored. Only load trusted, complete exports for one account scope.
- BillingPeriodStart and BillingPeriodEnd require timestamps with offsets. End is exclusive. One end per start and currency. Compare chronological, non-overlapping periods.
- BillingCurrency is three uppercase letters. No currency conversion. ServiceName and ChargeCategory must be non-empty. Each pair forms one group across all rows for that period and currency.
- BilledCost is a signed plain decimal with up to 18 integer and 12 fractional digits. Totals are returned as decimal strings. Missing groups count as zero. Duplicate rows count twice.
- The server reads the file once and aggregates in memory. No arbitrary SQL, network listener, telemetry, cloud API, or write tools. It cannot verify export completeness, infer resource utilisation or guarantee future charges.

The examples use synthetic data. See [handling sensitive reports](SECURITY.md) before using private exports.

<!-- mcp-name: io.github.yasin-git/cirrusdelta-mcp -->
