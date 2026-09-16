# Contributing

Contributions are welcome through GitHub issues and pull requests.

## Development setup

1. Fork and clone the repository.
2. Create a Python 3.11 virtual environment.
3. Install Python dependencies with `pip install -e ".[dev]"`.
4. Install Worker dependencies with `npm ci`.
5. Create a branch for the change.

Run the complete local check before opening a pull request:

```bash
ruff check .
pytest
npm run typecheck
npx wrangler deploy --dry-run
```

Tests should not depend on private credentials or modify live provider data.
When adding an adapter, preserve upstream codes, units, dimensions, provenance
and canonical URLs. Do not silently merge statistically distinct indicators.

By contributing, you agree that your contribution will be licensed under the
repository's MIT License.
