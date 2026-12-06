# Design Decisions

## 1. Non-Destructive Normalization & Deduplication
In administrative, HR, and clinical Arabic datasets, official names should never be silently overwritten. `normalize_dataframe` appends separate comparison columns and refuses to overwrite existing columns. Likewise, `find_dataframe_duplicates` generates a review report instead of automatically deleting or merging records.

## 2. Single Shared Normalization Pipeline
Both `normalize_arabic` and `normalize_series` route through `_normalize_text()` so scalar and Series results are guaranteed to stay identical:
1. Strip invisible characters first so they cannot block Unicode NFC composition.
2. Fold Arabic Presentation Forms (common in PDF extracts) and apply NFC normalization so decomposed `ا` + hamza composes properly before optional hamza folding.
3. Convert localized digits and decimal/thousands separators before optional punctuation removal.

## 3. Exact Prefiltered Fuzzy Matching Without Heavy Dependencies
Runtime dependencies are restricted to `pandas` and `openpyxl`. For the default `sequence_similarity` scorer (`SequenceMatcher(..., autojunk=False)`), an exact mathematical prefilter checks two upper bounds (length ratio and multiset shared character count) before invoking `SequenceMatcher`. This preserves 100% parity with brute-force results while cutting runtime by >10x on typical name lists.

## 4. Safe-by-Default Excel Export
- **Atomic writes:** Exports write to a temporary file inside the target directory and swap it via `os.replace()`, preventing partial files or destruction of existing workbooks on error.
- **Formula safety:** Cells starting with `=` are coerced to literal string type (`s`) unless `allow_formulas=True` is explicitly set.
- **Control-character sanitization:** Illegal XML control characters are stripped with a `UserWarning` instead of crashing `openpyxl`.

## 5. Data-Preserving CLI Ingestion
The CLI reads CSV and Excel files with `dtype=object`, `keep_default_na=False`, and `na_values=[""]` so leading-zero identifiers (`"007"`) and literal strings (`"NA"`, `"null"`) are preserved intact.
