"""Excel exporting utilities with Arabic RTL worksheet formatting."""

from __future__ import annotations

import os
import tempfile
import warnings
from pathlib import Path
from typing import Mapping, Optional, Union

import pandas as pd
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

__all__ = ["export_excel"]

_INVALID_SHEET_CHARS = set('[]:*?/\\')
_MAX_SHEET_NAME_LEN = 31
_MAX_AUTOFIT_WIDTH = 80
_MIN_AUTOFIT_WIDTH = 10
_WIDTH_SAMPLE_ROWS = 1000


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


def _normalize_hex(color: str) -> str:
    return color.lstrip("#").upper()


def _estimate_width(header: object, values: pd.Series) -> float:
    """Estimate a sensible column width from a header and (a sample of) values."""
    max_len = len(str(header)) if header is not None else 0
    sample = values.iloc[:_WIDTH_SAMPLE_ROWS] if len(values) > _WIDTH_SAMPLE_ROWS else values
    for v in sample.tolist():
        if v is None:
            continue
        s = str(v)
        # Arabic script tends to render wider than Latin at the same length.
        weight = 1.0
        if any("\u0600" <= ch <= "\u06FF" for ch in s):
            weight = 1.25
        max_len = max(max_len, int(len(s) * weight))
    return float(min(max(_MIN_AUTOFIT_WIDTH, max_len + 2), _MAX_AUTOFIT_WIDTH))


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
