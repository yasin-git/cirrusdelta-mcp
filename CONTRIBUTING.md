# Contributing to CirrusDelta

Open an issue with the command, the expected result and a small synthetic CSV. If an existing issue covers the same change, join that discussion. Never attach a real billing report, account ID or token.

## Local checks

Use Python 3.12 and uv in the repository root.

```sh
uv sync --locked --python 3.12
uv run --frozen ruff format --check .
uv run --frozen ruff check .
uv run --frozen python -m pytest -q
uv run --frozen python build_demo.py
```

For a bug fix, include a failing example and a regression test. For an export profile, cite the provider's field definitions, specify how credits and refunds are represented and document the date boundaries. Keep money calculations in Decimal. Verify that displayed changes plus the omitted amount equal the full difference.

The MCP tools must remain read-only. Keep file selection in the startup arguments. Any new network access or change to an existing tool schema deserves discussion before implementation.

Describe the impact, compatibility implications and checks you ran in the pull request. Include the generated demo only when its content changes.
