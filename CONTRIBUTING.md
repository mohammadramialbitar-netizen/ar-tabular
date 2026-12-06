# Contributing to ar-tabular

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[test]"
pytest
```

## Pull requests

- Open an issue first for new features or changes to normalization rules.
- Branch from `main` and keep each pull request to one change.
- Add a test that fails without your change. `pytest` must pass.
- Add a line under "Unreleased" in `CHANGELOG.md` for user-visible changes.

## Code rules

- Use type hints and docstrings on public functions.
- Never modify the caller's DataFrame or source columns.
- Scalar and Series normalization must go through `_normalize_text`.
- Write invisible and combining characters as `\uXXXX` escapes.
- New normalization rules need a `NormalizationOptions` flag, documentation, and
  tests with the flag both on and off.
- Any change to the deduplication prefilter must still match brute force
  (`test_prefilter_agrees_with_brute_force`).
- A failed export must not leave a partial file or damage an existing one.

## Reporting bugs

Include the Python, pandas and openpyxl versions, your OS, and a minimal example.
For text issues, include the code points (`[hex(ord(c)) for c in text]`) and the
file encoding. Do not attach real personal data; use invented names.

## Releasing

1. Update `src/ar_tabular/__about__.py` and `CHANGELOG.md`.
2. Run `pytest`, then `python -m build` and `twine check dist/*`
   (`pip install build twine`).
3. Upload to TestPyPI, install from there in a clean environment, then upload to PyPI.
4. Tag the release `vX.Y.Z`.
