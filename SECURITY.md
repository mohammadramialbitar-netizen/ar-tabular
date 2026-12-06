# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| 1.0.x | Yes |
| < 1.0 | No |

## Built-in Protections

- **Spreadsheet Formula Injection:** `export_excel()` disables Excel formula evaluation by default (`allow_formulas=False`), writing strings starting with `=` as literal string cells (`data_type = "s"`). Note that re-saving an `.xlsx` file to `.csv` outside `ar-tabular` removes Excel cell type metadata.
- **Atomic File Writes:** Exports are written to a temporary workbook in the destination directory and moved into place via `os.replace`, preventing partial writes or corruption of existing files on failure.
- **In-Place Overwrite Protection:** The CLI refuses to overwrite its own input workbook, preventing silent loss of extra sheets or source formatting.

## Reporting a Vulnerability

If you discover a security vulnerability, please do not disclose it publicly in an issue before coordinating a fix. Open a private GitHub Security Advisory on the repository with:

1. A minimal reproduction script or sample payload (without real personal data).
2. The affected Python, `pandas`, `openpyxl`, and `ar-tabular` versions.
3. Expected vs. observed behavior.
