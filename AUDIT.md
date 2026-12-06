# ar-tabular pre-1.0.0 code audit

Reviewed: the pasted 0.1.0 source. Tested on Python 3.13, pandas 3.0.5, openpyxl 3.1.5.
`about.py` and `init.py` in the paste were read as `__about__.py` and `__init__.py`.

**Verdict on the original: do not release.** The fixed tree passes 135 tests; 45 of them fail against the original (some only because they cover newly added options).

## Findings

| # | Severity | Problem in 0.1.0 | Fix |
|---|---|---|---|
| 1 | Critical | A failed export left a partial workbook; with `overwrite=True` it destroyed the existing one | A |
| 2 | Critical | Data such as `=HYPERLINK(...)` was written as a live formula | A |
| 3 | Critical | CLI turned `007` into `7` and the text `NA` into an empty cell | B |
| 4 | Critical | CLI with the same input and output plus `--force` dropped other sheets | B |
| 5 | High | One control character crashed the export (`IllegalCharacterError`) | A |
| 6 | High | Two near-identical strings over 200 characters scored 0.0 (`autojunk`) | C |
| 7 | High | Similarity depended on argument order (`tide`/`diet`: 0.25 vs 0.50) | C |
| 8 | High | Deduplication was quadratic with a full comparison of every pair | C |
| 9 | High | `Ahmed Ali` and `AHMED ALI` did not match | C |
| 10 | High | Presentation forms (typical of PDF extracts) were not normalized | D |
| 11 | High | Decomposed `ا` + hamza lost its hamza even with `normalize_hamza_forms=False` | D |
| 12 | High | Punctuation removal turned `12.5` into `125` and fused `علي,محمد` | D |
| 13 | Medium | `normalize_arabic(np.nan)` returned the string `"nan"`; bytes became `"b'...'"` | D |
| 14 | Medium | `normalize_dataframe` could silently overwrite source or existing columns | E |
| 15 | Medium | Duplicate or integer column labels crashed with unrelated errors | C, E, A |
| 16 | Medium | Row MultiIndex export crashed; column MultiIndex failed late | A |
| 17 | Medium | `report.2026.12` was saved as `report.2026.xlsx`; CLI printed the wrong path | A, B |
| 18 | Medium | Sheets `A` and `a` raised `KeyError`; `History` and quoted names were accepted | A |
| 19 | Medium | Non-UTF-8 CSV (cp1256, UTF-16) failed with no way to set the encoding | B |
| 20 | Medium | Printing an Arabic path on a cp1252 console reported failure after writing | B |
| 21 | Low | Some Arabic marks, soft hyphen and word joiner survived normalization | D |
| 22 | Low | Numeric Excel headers could not be selected; extra sheets were ignored silently | B |
| 23 | Low | `find_duplicates("abc")` compared single characters | C |

## Performance

4,000 values at threshold 0.90, one run each on this machine:

| Data | 0.1.0 | Fixed |
|---|---|---|
| Random Arabic strings, 8-20 letters | 142.6 s | 7.5 s |
| Name-like (three parts from a small pool) | 182.6 s | 13.2 s |

The prefilter returns the same pairs as brute force, but the worst case is still O(n²), and
low thresholds or custom scorers gain little or nothing. For tens of thousands of rows,
add blocking or a compiled scorer in a later release.

## Not fixed: decide before release

- **Persian letters:** `ک` and `ی` are not folded to `ك` and `ي`.
- **Integers with missing values:** pandas stores them as floats, so `normalize_series` gives `"1.0"`
  (and `normalize_dataframe` does the same). Use the `Int64` or `object` dtype.
- **Aggressive defaults:** hamza, ta marbuta and alef maqsura folding can merge different names.
  Treat matches as candidates for review.
- **Excel limits:** very large duplicate reports can exceed the row limit, and cells over
  32,767 characters are truncated.
- **Re-saving as CSV:** formula protection applies to the `.xlsx`, not to a CSV later made from it.
- **Timezone-aware datetimes:** export still raises pandas' error.
- **CSV delimiter:** the CLI reads comma-separated files only.

## Release blockers outside the code

- No `README.md` or `LICENSE` was provided. Choose a license and add `readme`, `license`,
  `authors` and project URLs to `pyproject.toml`.
- I wrote `pyproject.toml` because none was included. Compare it with yours if you have one.
- Only the versions above were tested. Run CI on Python 3.9 and pandas 1.5/2.x, or raise the minimums.
- `python -m build`, `twine check`, coverage and lint were not run. A wheel did build with `pip wheel`.
- Confirm the name `ar-tabular` is available on PyPI.
- Open an exported file in real Excel; the tests inspect it with openpyxl and its XML only.

## Corrected code

These blocks are copied from the fixed source. The zip has the complete files, including imports.

### A. Excel export

`src/ar_tabular/exporter.py`

```python
def _validate_sheet_name(name: str) -> None:
    if not isinstance(name, str) or not name:
        raise ValueError(f"Invalid sheet name: {name!r}")
    if len(name) > _MAX_SHEET_NAME_LEN:
        raise ValueError(
            f"Sheet name too long ({len(name)} > {_MAX_SHEET_NAME_LEN}): {name!r}"
        )
    if any(ch in _INVALID_SHEET_CHARS for ch in name):
        raise ValueError(f"Sheet name contains invalid characters: {name!r}")
    if name.startswith("'") or name.endswith("'"):
        raise ValueError(f"Sheet name cannot start or end with an apostrophe: {name!r}")
    if name.casefold() == "history":
        raise ValueError(f"Sheet name is reserved by Excel: {name!r}")
    if ILLEGAL_CHARACTERS_RE.search(name):
        raise ValueError(f"Sheet name contains control characters: {name!r}")


def _xlsx_path(path: Union[str, Path]) -> Path:
    """Append ``.xlsx`` when missing, keeping any other dots in the file name."""
    out_path = Path(path)
    if out_path.suffix.lower() != ".xlsx":
        out_path = out_path.with_name(out_path.name + ".xlsx")
    return out_path


def _strip_illegal(value: object) -> object:
    if isinstance(value, str):
        return ILLEGAL_CHARACTERS_RE.sub("", value)
    return value


def _sanitize_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Remove control characters that cannot be stored in XLSX (with a warning)."""
    clean = frame.copy()
    changed = False
    for pos in range(clean.shape[1]):
        column = clean.iloc[:, pos]
        if any(
            isinstance(v, str) and ILLEGAL_CHARACTERS_RE.search(v) for v in column
        ):
            clean.isetitem(pos, column.astype(object).map(_strip_illegal))
            changed = True
    if any(_strip_illegal(c) != c for c in clean.columns):
        clean.columns = [_strip_illegal(c) for c in clean.columns]
        changed = True
    if any(_strip_illegal(i) != i for i in clean.index):
        clean.index = clean.index.map(_strip_illegal)
        changed = True
    if changed:
        warnings.warn(
            "Removed control characters that Excel cannot store.", stacklevel=3
        )
    return clean


def export_excel(
    data: Union[pd.DataFrame, Mapping[str, pd.DataFrame]],
    path: Union[str, Path],
    *,
    sheet_name: str = "Data",
    rtl: bool = True,
    index: bool = False,
    freeze_panes: Optional[str] = "A2",
    auto_filter: bool = True,
    autofit_columns: bool = True,
    column_widths: Optional[Mapping[str, float]] = None,
    header_fill: str = "17365D",
    header_font_color: str = "FFFFFF",
    overwrite: bool = False,
    allow_formulas: bool = False,
) -> Path:
    """Export one or more DataFrames to a formatted Excel workbook.

    Args:
        data:
            A single DataFrame or a mapping of worksheet names to DataFrames.
        path:
            Destination ``.xlsx`` path. ``.xlsx`` is appended if missing.
        sheet_name:
            Worksheet name for the single-DataFrame form.
        rtl:
            If ``True``, each worksheet is set to right-to-left layout.
        index:
            Whether to write the DataFrame index.
        freeze_panes:
            Freeze-pane anchor (e.g. ``"A2"``). Pass ``None`` to disable.
        auto_filter:
            Enable Excel auto-filter over the written range.
        autofit_columns:
            Estimate column widths from content when ``column_widths`` is not given.
        column_widths:
            Explicit ``{column_name: width}`` mapping. Overrides ``autofit_columns``.
        header_fill:
            Header background color (hex, with or without ``#``).
        header_font_color:
            Header font color (hex, with or without ``#``).
        overwrite:
            If ``False`` (default) and the target exists, raise ``FileExistsError``.
        allow_formulas:
            If ``False`` (default), strings starting with ``=`` are stored as text,
            so untrusted data cannot run as an Excel formula.

    Returns:
        The resolved :class:`pathlib.Path` of the written workbook.

    Raises:
        FileExistsError: if the target file exists and ``overwrite`` is ``False``.
        ValueError: if no DataFrames are provided or a sheet name is invalid.
    """
    out_path = _xlsx_path(path)

    if out_path.exists() and not overwrite:
        raise FileExistsError(
            f"Output file already exists: {out_path}. "
            f"Pass overwrite=True (CLI: --force) to replace it."
        )
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if isinstance(data, pd.DataFrame):
        sheets: dict[str, pd.DataFrame] = {sheet_name: data}
    elif isinstance(data, Mapping):
        sheets = dict(data)
    else:
        raise TypeError(
            "data must be a pandas.DataFrame or a mapping of name -> DataFrame, "
            f"got {type(data).__name__}"
        )

    if not sheets:
        raise ValueError("No DataFrames provided to export.")

    for name in sheets:
        _validate_sheet_name(name)
    if len({name.casefold() for name in sheets}) != len(sheets):
        raise ValueError("Sheet names must be unique ignoring case.")
    for name, frame in sheets.items():
        if isinstance(frame.columns, pd.MultiIndex):
            raise ValueError(f"MultiIndex columns are not supported (sheet {name!r}).")
    sheets = {name: _sanitize_frame(frame) for name, frame in sheets.items()}

    fill_hex = _normalize_hex(header_fill)
    font_hex = _normalize_hex(header_font_color)
    header_fill_obj = PatternFill(
        start_color=fill_hex, end_color=fill_hex, fill_type="solid"
    )
    header_font_obj = Font(bold=True, color=font_hex)
    header_alignment = Alignment(horizontal="center", vertical="center")

    # Write to a temporary file first: a failed export must never leave a partial
    # workbook behind or destroy the file being overwritten.
    with tempfile.TemporaryDirectory(dir=out_path.parent) as tmp_dir:
        tmp_path = Path(tmp_dir) / "export.xlsx"
        with pd.ExcelWriter(tmp_path, engine="openpyxl") as writer:
            for sheet, frame in sheets.items():
                frame.to_excel(writer, sheet_name=sheet, index=index)

            workbook = writer.book
            for sheet, frame in sheets.items():
                ws = workbook[sheet]

                if not allow_formulas:
                    for row in ws.iter_rows():
                        for cell in row:
                            if cell.data_type == "f":
                                cell.data_type = "s"

                # 1. RTL sheet view
                if rtl:
                    ws.sheet_view.rightToLeft = True

                # 2. Header row styling
                header_row_idx = 1
                for cell in ws[header_row_idx]:
                    cell.fill = header_fill_obj
                    cell.font = header_font_obj
                    cell.alignment = header_alignment

                # 3. Freeze panes
                if freeze_panes:
                    ws.freeze_panes = freeze_panes

                # 4. Auto-filter
                if auto_filter and (index or len(frame.columns)):
                    max_row = ws.max_row
                    max_col = ws.max_column
                    if max_row >= 1 and max_col >= 1:
                        ws.auto_filter.ref = (
                            f"A1:{get_column_letter(max_col)}{max_row}"
                        )

                # 5. Column widths
                index_levels = frame.index.nlevels if index else 0
                col_offset = index_levels + 1  # 1-indexed; skip index columns
                df_columns = list(frame.columns)

                if column_widths:
                    for col_name, width in column_widths.items():
                        for pos in [i for i, c in enumerate(df_columns) if c == col_name]:
                            letter = get_column_letter(pos + col_offset)
                            ws.column_dimensions[letter].width = float(width)
                elif autofit_columns:
                    for level in range(index_levels):
                        ws.column_dimensions[get_column_letter(level + 1)].width = (
                            _estimate_width(
                                frame.index.names[level],
                                pd.Series(frame.index.get_level_values(level)),
                            )
                        )
                    for pos, col_name in enumerate(df_columns):
                        letter = get_column_letter(pos + col_offset)
                        ws.column_dimensions[letter].width = _estimate_width(
                            col_name, frame.iloc[:, pos]
                        )

        os.replace(tmp_path, out_path)

    return out_path
```

### B. CLI

`src/ar_tabular/cli.py`

```python
def _read_input(path: str, encoding: str = "utf-8-sig") -> pd.DataFrame:
    """Read input without type guessing: only empty cells are treated as missing."""
    p = Path(path)
    suffix = p.suffix.lower()
    # Keep "007" as text and the strings "NA" / "null" / "None" as real values.
    keep = {"dtype": object, "keep_default_na": False, "na_values": [""]}
    if suffix in _EXCEL_SUFFIXES:
        try:
            with pd.ExcelFile(p, engine="openpyxl") as book:
                if len(book.sheet_names) > 1:
                    _say(
                        f"Warning: only the first sheet {book.sheet_names[0]!r} is "
                        f"processed; ignoring {book.sheet_names[1:]}",
                        sys.stderr,
                    )
                return book.parse(0, **keep)
        except (zipfile.BadZipFile, KeyError) as exc:
            raise ValueError(f"{p} is not a valid Excel workbook: {exc}") from exc
    if suffix in _CSV_SUFFIXES:
        try:
            return pd.read_csv(p, encoding=encoding, **keep)
        except UnicodeError as exc:
            raise ValueError(
                f"Could not decode {p} as {encoding}. Pass --encoding "
                f"(for example cp1256 for Arabic Windows files, or utf-16)."
            ) from exc
    raise ValueError(
        f"Unsupported input format {suffix!r}. Use one of: "
        f".xlsx, .xlsm, .csv."
    )


def _say(message: str, stream=None) -> None:
    """Print without crashing on consoles that cannot encode Arabic."""
    stream = stream or sys.stdout
    encoding = getattr(stream, "encoding", None) or "utf-8"
    safe = message.encode(encoding, "backslashreplace").decode(encoding)
    print(safe, file=stream)


def _check_not_in_place(input_path: str, output_path: str) -> None:
    """Refuse to replace the input: formatting and other sheets would be lost."""
    source, target = Path(input_path), _xlsx_path(output_path)
    if source.exists() and target.exists() and source.samefile(target):
        raise ValueError("Output must be a different file from the input.")


def _cmd_normalize(args: argparse.Namespace) -> int:
    _check_not_in_place(args.input, args.output)
    df = _read_input(args.input, args.encoding)
    names: List[str] = [c.strip() for c in args.columns.split(",") if c.strip()]
    if not names:
        _say("Error: --columns must list at least one column.", sys.stderr)
        return 1

    # Excel headers may be numbers or dates; match them by their text form.
    by_name = {str(c): c for c in df.columns}
    missing = [c for c in names if c not in by_name]
    if missing:
        _say(
            f"Error: the following columns were not found in the input: {missing}. "
            f"Available: {list(by_name)}",
            sys.stderr,
        )
        return 1
    columns = [by_name[c] for c in names]

    options = _build_options(args)
    result = normalize_dataframe(df, columns=columns, options=options)
    written = export_excel(result, args.output, overwrite=args.force)
    _say(
        f"Wrote {written} "
        f"({len(result)} rows, {len(result.columns)} columns)"
    )
    return 0


def _cmd_deduplicate(args: argparse.Namespace) -> int:
    _check_not_in_place(args.input, args.output)
    df = _read_input(args.input, args.encoding)
    by_name = {str(c): c for c in df.columns}
    if args.column not in by_name:
        _say(
            f"Error: column not found in input: {args.column!r}. "
            f"Available: {list(by_name)}",
            sys.stderr,
        )
        return 1

    if not 0.0 <= args.threshold <= 1.0:
        _say(
            f"Error: --threshold must be between 0.0 and 1.0, got {args.threshold}",
            sys.stderr,
        )
        return 1
    if args.min_length < 0:
        _say(
            f"Error: --min-length must be >= 0, got {args.min_length}",
            sys.stderr,
        )
        return 1

    options = _build_options(args)
    report = find_dataframe_duplicates(
        df,
        column=by_name[args.column],
        threshold=args.threshold,
        min_length=args.min_length,
        options=options,
    )
    written = export_excel(
        report,
        args.output,
        sheet_name="Duplicate Candidates",
        overwrite=args.force,
    )
    _say(f"Wrote {written} ({len(report)} candidate pairs)")
    return 0
```

### C. Deduplication

`src/ar_tabular/deduplicator.py`

```python
def sequence_similarity(a: str, b: str) -> float:
    """Default similarity scorer based on :class:`difflib.SequenceMatcher`.

    Returns ``1.0`` for two empty strings, ``0.0`` if only one is empty.
    The score is symmetric: argument order does not matter.
    """
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    first, second = sorted((a, b))
    # autojunk=True discards frequent characters once a string reaches 200 chars,
    # which with a small alphabet can score near-identical text as 0.0.
    return SequenceMatcher(None, first, second, autojunk=False).ratio()


def _all_pairs(count: int) -> Iterator[Tuple[int, int]]:
    for a in range(count):
        for b in range(a + 1, count):
            yield a, b


def _prefiltered_pairs(texts: List[str], threshold: float) -> Iterator[Tuple[int, int]]:
    """Yield only the pairs that *can* reach ``threshold`` with the default scorer.

    Uses two upper bounds on ``SequenceMatcher.ratio()`` (length and shared
    character counts), so no true match is ever dropped.
    """
    order = sorted(range(len(texts)), key=lambda k: len(texts[k]))
    counts = [Counter(t) for t in texts]
    for pos, a in enumerate(order):
        len_a = len(texts[a])
        for next_pos in range(pos + 1, len(order)):
            b = order[next_pos]
            total = len_a + len(texts[b])
            if 2.0 * len_a / total < threshold:
                break  # every later string is at least as long
            count_b = counts[b]
            shared = sum(min(n, count_b[ch]) for ch, n in counts[a].items())
            if 2.0 * shared / total >= threshold:
                yield (a, b) if a < b else (b, a)


def find_duplicates(
    values: Sequence[str],
    threshold: float = 0.90,
    min_length: int = 0,
    scorer: Optional[SimilarityScorer] = None,
    options: Optional[NormalizationOptions] = None,
    ignore_case: bool = True,
) -> List[DuplicateMatch]:
    """Find fuzzy duplicate candidate pairs in a sequence of values.

    Args:
        values:
            Input values (list, tuple, or ``pandas.Series``).
        threshold:
            Minimum similarity score (inclusive) for a pair to be reported.
        min_length:
            Minimum normalized length a value needs to be considered.
            Values whose normalized form is empty are always skipped.
        scorer:
            Custom similarity function. Defaults to :func:`sequence_similarity`.
        options:
            Normalization configuration. Defaults to :class:`NormalizationOptions`.
        ignore_case:
            Casefold comparison values so Latin text matches regardless of case.

    Returns:
        A list of :class:`DuplicateMatch` objects ordered by
        ``(left_position, right_position)``.
    """
    if options is None:
        options = NormalizationOptions()
    if scorer is None:
        scorer = sequence_similarity
    if not 0.0 <= threshold <= 1.0:
        raise ValueError(f"threshold must be between 0.0 and 1.0, got {threshold}")
    if min_length < 0:
        raise ValueError(f"min_length must be >= 0, got {min_length}")

    if isinstance(values, (str, bytes)):
        raise TypeError("values must be a sequence of values, not a single string")

    # Filter out missing / empty-after-normalization values up front.
    valid: List[tuple] = []  # (original_position, original_str, normalized_str)
    for idx, raw in enumerate(values):
        if _is_missing(raw):
            continue
        raw_str = _to_text(raw)
        normalized = normalize_arabic(raw_str, options=options) or ""
        if ignore_case:
            normalized = normalized.casefold()
        if not normalized or len(normalized) < min_length:
            continue
        valid.append((idx, raw_str, normalized))

    # The prefilter's bounds only hold for the built-in scorer.
    if scorer is sequence_similarity:
        pairs = _prefiltered_pairs([v[2] for v in valid], threshold)
    else:
        pairs = _all_pairs(len(valid))

    matches: List[DuplicateMatch] = []
    for a, b in pairs:
        i, left_val, left_norm = valid[a]
        j, right_val, right_norm = valid[b]
        score = float(scorer(left_norm, right_norm))
        if score >= threshold:
            matches.append(
                DuplicateMatch(
                    left_position=i,
                    right_position=j,
                    left_value=left_val,
                    right_value=right_val,
                    normalized_left=left_norm,
                    normalized_right=right_norm,
                    similarity=score,
                )
            )
    matches.sort(key=lambda m: (m.left_position, m.right_position))
    return matches


def find_dataframe_duplicates(
    df: pd.DataFrame,
    column: str,
    threshold: float = 0.90,
    min_length: int = 0,
    scorer: Optional[SimilarityScorer] = None,
    options: Optional[NormalizationOptions] = None,
    ignore_case: bool = True,
) -> pd.DataFrame:
    """Find candidate duplicate pairs in a DataFrame column.

    Args:
        df:
            Source DataFrame.
        column:
            Column containing the values to compare.
        threshold:
            Minimum similarity score (inclusive).
        min_length:
            Minimum normalized length required for consideration.
        scorer:
            Custom similarity function. Defaults to :func:`sequence_similarity`.
        options:
            Normalization configuration.
        ignore_case:
            Casefold comparison values.

    Returns:
        A DataFrame with one row per candidate pair. Columns:
        ``left_index``, ``right_index``, ``left_position``, ``right_position``,
        ``left_value``, ``right_value``, ``normalized_left``,
        ``normalized_right``, ``similarity``.

    Raises:
        KeyError: if ``column`` is not present in ``df``.
        ValueError: if ``column`` names more than one column.
    """
    if column not in df.columns:
        raise KeyError(f"Column {column!r} not found in DataFrame")

    if (df.columns == column).sum() > 1:
        raise ValueError(f"Column name {column!r} is duplicated in DataFrame")

    values = df[column].tolist()
    matches = find_duplicates(
        values,
        threshold=threshold,
        min_length=min_length,
        scorer=scorer,
        options=options,
        ignore_case=ignore_case,
    )

    index_labels = df.index.tolist()
    rows = [
        {
            "left_index": index_labels[m.left_position],
            "right_index": index_labels[m.right_position],
            "left_position": m.left_position,
            "right_position": m.right_position,
            "left_value": m.left_value,
            "right_value": m.right_value,
            "normalized_left": m.normalized_left,
            "normalized_right": m.normalized_right,
            "similarity": m.similarity,
        }
        for m in matches
    ]
    return pd.DataFrame(rows, columns=_REPORT_COLUMNS)
```

### D. Text normalization


`_PUNCT_RE` also needs `_ARABIC_PUNCT`, `_TYPOGRAPHIC_PUNCT` and `_ALL_PUNCT`; `NormalizationOptions` gains `normalize_unicode: bool = True`.

`src/ar_tabular/normalizer.py`

```python
_DIACRITICS: str = (
    "\u064B"  # ARABIC FATHATAN
    "\u064C"  # ARABIC DAMMATAN
    "\u064D"  # ARABIC KASRATAN
    "\u064E"  # ARABIC FATHA
    "\u064F"  # ARABIC DAMMA
    "\u0650"  # ARABIC KASRA
    "\u0651"  # ARABIC SHADDA
    "\u0652"  # ARABIC SUKUN
    "\u0653"  # ARABIC MADDAH ABOVE
    "\u0654"  # ARABIC HAMZA ABOVE
    "\u0655"  # ARABIC HAMZA BELOW
    "\u0656"  # ARABIC SUBSCRIPT ALEF
    "\u0657"  # ARABIC INVERTED DAMMA
    "\u0658"  # ARABIC MARK NOON GHUNNA
    "\u0659"  # ARABIC ZWARAKAY
    "\u065A"  # ARABIC VOWEL SIGN SMALL V ABOVE
    "\u065B"  # ARABIC VOWEL SIGN INVERTED SMALL V ABOVE
    "\u065C"  # ARABIC VOWEL SIGN DOT BELOW
    "\u065D"  # ARABIC REVERSED DAMMA
    "\u065E"  # ARABIC FATHA WITH TWO DOTS
    "\u065F"  # ARABIC WAVY HAMZA BELOW
    "\u0670"  # ARABIC LETTER SUPERSCRIPT ALEF
) + "".join(
    chr(cp)
    for start, stop in (
        (0x0610, 0x061B),  # honorific and Quranic signs
        (0x06D6, 0x06EE),  # Quranic marks
        (0x08D3, 0x08E2),  # Arabic Extended-A marks (before the end-of-ayah sign)
        (0x08E3, 0x0900),  # Arabic Extended-A marks (after it)
    )
    for cp in range(start, stop)
)


_INVISIBLE_CHARS: str = (
    "\u00AD"  # SOFT HYPHEN
    "\u061C"  # ARABIC LETTER MARK
    "\u200B"  # ZERO WIDTH SPACE
    "\u200C"  # ZERO WIDTH NON-JOINER
    "\u200D"  # ZERO WIDTH JOINER
    "\u200E"  # LEFT-TO-RIGHT MARK
    "\u200F"  # RIGHT-TO-LEFT MARK
    "\u202A"  # LRE
    "\u202B"  # RLE
    "\u202C"  # POP DIRECTIONAL FORMATTING
    "\u202D"  # LRO
    "\u202E"  # RLO
    "\u2060"  # WORD JOINER
    "\u2066"  # LRI
    "\u2067"  # RLI
    "\u2068"  # FSI
    "\u2069"  # PDI
    "\uFEFF"  # BOM / ZERO WIDTH NO-BREAK SPACE
)


_PUNCT_RE = re.compile(rf"(?!(?<=\d)[.,\u066B\u066C](?=\d))[{_ALL_PUNCT}]")


_PRESENTATION_FORMS: dict[int, str] = {
    cp: unicodedata.normalize("NFKC", chr(cp))
    for start, stop in ((0xFB50, 0xFE00), (0xFE70, 0xFEFF))
    for cp in range(start, stop)
    if unicodedata.normalize("NFKC", chr(cp)) != chr(cp)
}


def _is_missing(value: object) -> bool:
    """Scalar missing-value check for ``None``/``NaN``/``pd.NA``/``NaT``."""
    return pd.api.types.is_scalar(value) and bool(pd.isna(value))


def _to_text(value: object) -> str:
    """Convert a non-missing cell value to ``str``, refusing undecoded bytes."""
    if isinstance(value, (bytes, bytearray)):
        raise TypeError("Got bytes; decode to str with the correct encoding first.")
    return value if isinstance(value, str) else str(value)


def _normalize_text(text: str, options: NormalizationOptions) -> str:
    """The single normalization pipeline shared by scalar and Series APIs."""
    # Invisible characters go first: they can block NFC composition.
    if options.remove_invisible_chars:
        text = text.translate(_INVISIBLE_TABLE)
    if options.normalize_unicode:
        text = unicodedata.normalize("NFC", text.translate(_PRESENTATION_FORMS))
    if options.normalize_digits:
        # Arabic decimal separator -> "."; Arabic thousands separator dropped.
        text = re.sub(r"(?<=\d)\u066B(?=\d)", ".", text)
        text = re.sub(r"(?<=\d)\u066C(?=\d)", "", text)
    text = text.translate(_build_translation_table(options))
    if options.remove_punctuation:
        # Replace with a space so that "علي,محمد" does not fuse into one word.
        text = _PUNCT_RE.sub(" ", text)
    if options.normalize_whitespace:
        text = _WHITESPACE_RE.sub(" ", text).strip()
    return text


def normalize_arabic(
    text: Optional[Union[str, object]],
    options: Optional[NormalizationOptions] = None,
) -> Optional[str]:
    """Normalize a single Arabic string.

    Args:
        text:
            Input value. Missing values (``None``, ``NaN``, ``pd.NA``, ``NaT``)
            return ``None``.
        options:
            Normalization configuration. Defaults to :class:`NormalizationOptions`.

    Returns:
        The normalized string, or ``None`` if ``text`` was missing.

    Raises:
        TypeError: if ``text`` is ``bytes``.
    """
    if options is None:
        options = NormalizationOptions()
    if _is_missing(text):
        return None
    return _normalize_text(_to_text(text), options)


def normalize_series(
    series: pd.Series,
    options: Optional[NormalizationOptions] = None,
) -> pd.Series:
    """Normalize every string value in a pandas Series.

    Non-null values are converted to ``str`` before normalization.
    ``None`` / ``NaN`` / ``pd.NA`` / ``NaT`` values are preserved as-is.

    Args:
        series:
            The Series to normalize.
        options:
            Normalization configuration. Defaults to :class:`NormalizationOptions`.

    Returns:
        A new ``object``-dtype Series with normalized values in the same order.
    """
    if options is None:
        options = NormalizationOptions()
    if not isinstance(series, pd.Series):
        raise TypeError(
            f"normalize_series expects a pandas.Series, got {type(series).__name__}"
        )

    result = series.astype(object).copy()
    mask = series.notna()
    if not mask.any():
        return result

    # Positional assignment to remain correct even with duplicate index labels.
    positions = mask.to_numpy().nonzero()[0]
    result.iloc[positions] = [
        _normalize_text(_to_text(value), options) for value in series[mask]
    ]
    return result
```

### E. DataFrame normalization

`src/ar_tabular/normalizer.py`

```python
def normalize_dataframe(
    df: pd.DataFrame,
    columns: Union[Hashable, Sequence[Hashable]],
    suffix: str = "_normalized",
    options: Optional[NormalizationOptions] = None,
) -> pd.DataFrame:
    """Add normalized columns to a DataFrame without modifying source values.

    Args:
        df:
            The source DataFrame.
        columns:
            Column name or sequence of column names to normalize.
        suffix:
            Suffix appended to each source column name for the new column.
        options:
            Normalization configuration. Defaults to :class:`NormalizationOptions`.

    Returns:
        A copy of ``df`` with additional ``<column><suffix>`` columns.

    Raises:
        KeyError: if any requested column is not present in ``df``.
        ValueError: if a requested column name is duplicated, or a new column
            would overwrite an existing one.
    """
    if options is None:
        options = NormalizationOptions()
    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            f"normalize_dataframe expects a pandas.DataFrame, got {type(df).__name__}"
        )
    requested: Sequence[Hashable] = (
        [columns] if pd.api.types.is_scalar(columns) else columns  # type: ignore
    )
    column_list: List[Hashable] = list(dict.fromkeys(requested))

    missing = [c for c in column_list if c not in df.columns]
    if missing:
        raise KeyError(f"Columns not found in DataFrame: {missing}")

    ambiguous = [c for c in column_list if (df.columns == c).sum() > 1]
    if ambiguous:
        raise ValueError(f"Column names are duplicated in DataFrame: {ambiguous}")
    clashes = [f"{c}{suffix}" for c in column_list if f"{c}{suffix}" in df.columns]
    if clashes:
        raise ValueError(f"Output columns would overwrite existing ones: {clashes}")

    result = df.copy()
    for col in column_list:
        result[f"{col}{suffix}"] = normalize_series(df[col], options=options)
    return result
```
