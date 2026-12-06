# Changelog

This project follows [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-05

### Added
- `NormalizationOptions.normalize_unicode` (default on): NFC composition and
  Arabic presentation forms.
- `ignore_case` for `find_duplicates` and `find_dataframe_duplicates` (default on).
- `allow_formulas` for `export_excel` (default off).
- CLI `--encoding` option.
- `pytest` test suite and `pyproject.toml`.

### Changed (behavior differs from 0.1.0)
- `normalize_arabic` returns `None` for any missing scalar and rejects `bytes`.
- Punctuation removal leaves a space and keeps `.` and `,` between digits.
- Arabic decimal and thousands separators are converted with digits.
- More Arabic marks, soft hyphen and word joiner are removed.
- Deduplication is case-insensitive; `normalized_*` values are casefolded.
- `normalize_dataframe` raises instead of overwriting existing columns.
- Missing `.xlsx` is appended to the file name instead of replacing its last suffix.
- CLI reads values without type inference; only empty cells are missing.
- CLI refuses to write over its input file.

### Fixed
- Failed exports left partial files and could destroy the file being overwritten.
- Control characters crashed Excel export; they are now removed with a warning.
- Long strings could score 0.0 similarity; scores depended on argument order.
- Crashes with duplicate column names, row MultiIndex and non-string column labels.
- Sheet names differing only in case, reserved names and apostrophes are rejected.
- CLI reported failure after a successful write on consoles unable to print Arabic.

### Security
- Strings beginning with `=` are no longer written as Excel formulas.

### Performance
- The default scorer skips pairs that cannot reach the threshold.
