# API Reference

## `ar_tabular.normalizer`

### `NormalizationOptions`
Frozen dataclass controlling normalization behavior:

| Field | Default | Description |
|---|---|---|
| `remove_diacritics` | `True` | Strip Arabic Tashkeel, honorifics, Quranic, and Extended-A marks. |
| `remove_tatweel` | `True` | Remove Tatweel elongation (`ـ`, `U+0640`). |
| `normalize_hamza_forms` | `True` | Fold `أ`, `إ`, `آ` -> `ا`; `ؤ` -> `و`; `ئ` -> `ي`. |
| `normalize_alef_maqsura` | `True` | Fold `ى` -> `ي`. |
| `normalize_ta_marbuta` | `True` | Fold `ة` -> `ه`. |
| `normalize_whitespace` | `True` | Collapse Unicode whitespace to single ASCII spaces and trim ends. |
| `remove_punctuation` | `False` | Replace Arabic/Latin/typographic punctuation with a space (preserving `.` and `,` between digits). |
| `normalize_digits` | `True` | Convert Arabic-Indic (`٠-٩`) and Extended Arabic-Indic (`۰-۹`) digits to ASCII `0-9`, `٫` -> `.`, and strip `٬` between digits. |
| `remove_invisible_chars` | `True` | Strip soft hyphen, word joiner, directional marks (`RLM`, `LRM`, `ALM`), zero-width chars, and BOM. |
| `normalize_unicode` | `True` | Fold Arabic Presentation Forms and apply Unicode NFC composition. |

### `normalize_arabic(text, options=None) -> Optional[str]`
Normalize a single value. Returns `None` for missing scalars (`None`, `np.nan`, `pd.NA`, `pd.NaT`). Raises `TypeError` for `bytes`/`bytearray`.

### `normalize_series(series, options=None) -> pd.Series`
Normalize all non-null entries of a `pandas.Series` through the same pipeline while preserving missing values and duplicate index labels.

### `normalize_dataframe(df, columns, suffix="_normalized", options=None) -> pd.DataFrame`
Return a copy of `df` with new `<column><suffix>` columns. Raises `KeyError` for missing columns and `ValueError` for duplicate column labels or output column collisions.

---

## `ar_tabular.deduplicator`

### `DuplicateMatch`
Frozen dataclass containing `left_position`, `right_position`, `left_value`, `right_value`, `normalized_left`, `normalized_right`, and `similarity`.

### `sequence_similarity(a, b) -> float`
Symmetric `difflib.SequenceMatcher` ratio with `autojunk=False` so long Arabic strings (>200 chars) are scored accurately.

### `find_duplicates(values, threshold=0.90, min_length=0, scorer=None, options=None, ignore_case=True) -> List[DuplicateMatch]`
Find candidate duplicate pairs reaching `threshold`. Uses an exact upper-bound prefilter (length + character multiset counts) when the default `sequence_similarity` scorer is active.

### `find_dataframe_duplicates(df, column, threshold=0.90, min_length=0, scorer=None, options=None, ignore_case=True) -> pd.DataFrame`
Return a DataFrame report with columns `left_index`, `right_index`, `left_position`, `right_position`, `left_value`, `right_value`, `normalized_left`, `normalized_right`, and `similarity`.

---

## `ar_tabular.exporter`

### `export_excel(data, path, *, sheet_name="Data", rtl=True, index=False, freeze_panes="A2", auto_filter=True, autofit_columns=True, column_widths=None, header_fill="17365D", header_font_color="FFFFFF", overwrite=False, allow_formulas=False) -> Path`
Export one DataFrame or a `{sheet_name: DataFrame}` mapping to an `.xlsx` workbook with atomic replacement, RTL worksheet view, styled headers, control-character sanitization, and formula-injection protection.

---

## `ar_tabular.cli`

### `build_parser() -> argparse.ArgumentParser`
Construct the CLI parser supporting `normalize` and `deduplicate` subcommands.

### `main(argv=None) -> int`
CLI entry point returning `0` on success and non-zero exit codes on errors.
