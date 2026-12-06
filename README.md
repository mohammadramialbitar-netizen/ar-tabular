# ar-tabular

[![CI](https://github.com/mohammadramialbitar-netizen/ar-tabular/actions/workflows/ci.yml/badge.svg)](https://github.com/mohammadramialbitar-netizen/ar-tabular/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/ar-tabular.svg)](https://pypi.org/project/ar-tabular/)
[![Python versions](https://img.shields.io/pypi/pyversions/ar-tabular.svg)](https://pypi.org/project/ar-tabular/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Arabic-aware data cleaning, fuzzy deduplication, and safe RTL Excel exporting for Python tabular workflows.**

`ar-tabular` solves recurring Arabic-language data quality problems in CSV and Excel datasets while keeping its runtime dependency footprint minimal (`pandas` and `openpyxl` only).

---

## Why `ar-tabular`?

Arabic spreadsheets and administrative datasets frequently break joins, groupings, and audits because of:

- **Orthographic variants:** `أحمد` vs `احمد` vs `إحمد`, `مصطفى` vs `مصطفي`, and `فاطمة` vs `فاطمه`.
- **Hidden & PDF artifacts:** Diacritics (Tashkeel), Tatweel (`ـ`), invisible directional Unicode marks (`RLM`, `LRM`, `ZWJ`, `BOM`), and Arabic Presentation Forms from PDF exports (`ﻣﺤﻤﺩ`, `ﻷ`).
- **Localized numerals:** Arabic-Indic (`٠-٩`) and Extended Arabic-Indic (`۰-۹`) digits, plus Arabic decimal (`٫`) and thousands (`٬`) separators.
- **Near-duplicate names:** Minor spelling differences across records that escape exact matching.
- **Unsafe or broken Excel exports:** Worksheets missing right-to-left (RTL) direction, unescaped spreadsheet formulas (`=HYPERLINK(...)`), or corrupted workbooks when an export fails mid-write.

---

## Key Features

| Module | Capability |
|---|---|
| `ar_tabular.normalizer` | Configurable Arabic normalization (Unicode NFC + presentation forms, Hamza, Alef Maqsura, Ta Marbuta, diacritics, Tatweel, invisible marks, digits, safe punctuation handling). |
| `ar_tabular.deduplicator` | Symmetric, case-insensitive fuzzy duplicate detection using Python's stdlib (`SequenceMatcher` with `autojunk=False`) accelerated by an exact mathematical prefilter. |
| `ar_tabular.exporter` | Atomic multi-sheet RTL Excel export (`rightToLeft=True`), formula-injection protection (`allow_formulas=False` by default), illegal control-character sanitization, styled headers, freeze panes, auto-filter, and Arabic-weighted column autofit. |
| `ar_tabular.cli` | Data-preserving command-line interface (`ar-tabular`) that avoids destructive type inference (keeps `"007"` and literal `"NA"`), supports legacy encodings (`cp1256`, `utf-16`), and blocks accidental in-place overwrites. |

---

## Installation

```bash
pip install ar-tabular
```

For development and running tests:

```bash
git clone https://github.com/mohammadramialbitar-netizen/ar-tabular.git
cd ar-tabular
pip install -e ".[dev]"
pytest
```

---

## Quick Start

### 1. Normalize Arabic Text & DataFrames

```python
import pandas as pd
from ar_tabular import NormalizationOptions, normalize_arabic, normalize_dataframe

print(normalize_arabic("أَحْمَدُ — ١٢٫٥"))
# Output: "احمد — 12.5"

df = pd.DataFrame({
    "الاسم": ["أحمد محمد", "احمد محمد", "إبراهيم علي"],
    "الجهة": ["مديرية الصحة", "مديرية الصحة", "مديرية التربية"],
})

# Preserve distinction between ة and ه when needed
opts = NormalizationOptions(normalize_ta_marbuta=False)
cleaned_df = normalize_dataframe(df, columns=["الاسم", "الجهة"], options=opts)
```

Original columns are never silently overwritten; `normalize_dataframe` appends `<column>_normalized` columns and raises `ValueError` on column name collisions.

### 2. Find Fuzzy Duplicate Candidates

```python
from ar_tabular import find_dataframe_duplicates

report = find_dataframe_duplicates(
    df,
    column="الاسم",
    threshold=0.90,
    ignore_case=True,
)
print(report[["left_value", "right_value", "similarity"]])
```

Deduplication is non-destructive: it returns candidate pairs with original values, row positions, DataFrame index labels, normalized forms, and similarity scores for human or downstream review.

### 3. Export Safe RTL Excel Workbooks

```python
from ar_tabular import export_excel

export_excel(
    {"البيانات": cleaned_df, "التكرارات المحتملة": report},
    "arabic_quality_report.xlsx",
    rtl=True,
    freeze_panes="A2",
    auto_filter=True,
    overwrite=True,
)
```

---

## Command-Line Interface

```bash
# Normalize selected columns in an Excel or CSV file
ar-tabular normalize input.xlsx output.xlsx --columns "الاسم,الجهة"

# Read legacy Arabic Windows CSV files (cp1256) or UTF-16
ar-tabular normalize legacy.csv output.xlsx --columns "الاسم" --encoding cp1256

# Generate a fuzzy duplicate candidates report
ar-tabular deduplicate input.xlsx duplicates.xlsx --column "الاسم" --threshold 0.90

# Preserve ta marbuta and explicitly overwrite an existing output file
ar-tabular normalize input.xlsx output.xlsx --columns "الاسم" --keep-ta-marbuta --force
```

---

## Documentation & Quality Assurance

- **API Reference:** [`docs/api.md`](docs/api.md)
- **Design Decisions:** [`docs/design-decisions.md`](docs/design-decisions.md)
- **Pre-release Engineering & Security Audit:** [`AUDIT.md`](AUDIT.md) (135 automated `pytest` tests covering Unicode edge cases, formula injection, atomic file replacement, and CLI encoding safety)
- **Examples:** [`examples/normalize_excel.py`](examples/normalize_excel.py) and [`examples/fuzzy_deduplicate.py`](examples/fuzzy_deduplicate.py)

---

## Contributing & Security

Contributions are welcome! Please read [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) before opening a pull request. To report a security issue, see [`SECURITY.md`](SECURITY.md).

## License

`ar-tabular` is distributed under the MIT License. See [`LICENSE`](LICENSE) for details.
