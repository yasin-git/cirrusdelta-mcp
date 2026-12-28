# Changelog

## Unreleased

- Compare synthetic accounts and adjust alerts and spending scenarios in the browser.
- Export AWS Cost Explorer data explicitly with the optional AWS dependency.
- Request a savings review from a connected MCP client and run the demo with Docker Compose.

## 0.2.1

- Add an installable Python package and a cirrusdelta-mcp console entry point.
- Include the synthetic example and registry metadata for distribution.

## 0.2.0

First public version of CirrusDelta MCP.

- Compare two billing periods by service and charge category, including credits and refunds.
- Read a FOCUS-inspired CSV subset, AWS CUR, Azure MCA and flattened Google Cloud billing data.
- Flag changes against a three-month daily average and project the next calendar month.
- Run from a local Python environment or a read-only container using stdio.
- Explore synthetic provider examples in an offline dashboard.

### Known limits

One file and cost basis per process. Monthly insights require four complete UTC calendar months. A report may contain missing or duplicated rows that the server cannot detect. No live provider or payment access is included.
