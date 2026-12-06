"""Command-line interface for ar-tabular."""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path
from typing import List, Optional, Sequence

import pandas as pd

from ar_tabular.__about__ import __version__
from ar_tabular.deduplicator import find_dataframe_duplicates
from ar_tabular.exporter import _xlsx_path, export_excel
from ar_tabular.normalizer import NormalizationOptions, normalize_dataframe

__all__ = ["build_parser", "main"]

_EXCEL_SUFFIXES = {".xlsx", ".xlsm"}
_CSV_SUFFIXES = {".csv"}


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


def _build_options(args: argparse.Namespace) -> NormalizationOptions:
    return NormalizationOptions(
        normalize_ta_marbuta=not getattr(args, "keep_ta_marbuta", False)
    )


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


def build_parser() -> argparse.ArgumentParser:
    """Build the ar-tabular command-line argument parser.

    Supported commands:
        normalize:
            Normalize selected columns in an Excel or CSV file and export the
            result to an Excel workbook.
        deduplicate:
            Find fuzzy duplicate candidates in a selected column and export
            the candidate-pair report to an Excel workbook.
    """
    parser = argparse.ArgumentParser(
        prog="ar-tabular",
        description=(
            "Arabic text normalization, fuzzy deduplication, and RTL Excel "
            "exporting for tabular data."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    # -- normalize --------------------------------------------------------
    p_norm = sub.add_parser(
        "normalize",
        help="Normalize selected columns and export to Excel.",
        description="Normalize selected columns and export to an RTL workbook.",
    )
    p_norm.add_argument("input", help="Input Excel (.xlsx/.xlsm) or CSV (.csv) file.")
    p_norm.add_argument("output", help="Destination .xlsx file.")
    p_norm.add_argument(
        "--columns",
        required=True,
        metavar="COL[,COL...]",
        help="Comma-separated list of columns to normalize.",
    )
    p_norm.add_argument(
        "--keep-ta-marbuta",
        action="store_true",
        help="Disable the default ة -> ه normalization rule.",
    )
    p_norm.add_argument(
        "--encoding",
        default="utf-8-sig",
        help="Text encoding of CSV input (default: utf-8-sig).",
    )
    p_norm.add_argument(
        "--force",
        action="store_true",
        help="Overwrite the output file if it already exists.",
    )

    # -- deduplicate ------------------------------------------------------
    p_dedup = sub.add_parser(
        "deduplicate",
        help="Find fuzzy duplicate candidates in a column and export the report.",
        description=(
            "Find fuzzy duplicate candidates in a column and export the "
            "pair-report to an RTL workbook."
        ),
    )
    p_dedup.add_argument(
        "input", help="Input Excel (.xlsx/.xlsm) or CSV (.csv) file."
    )
    p_dedup.add_argument(
        "output", help="Destination .xlsx file for the duplicate report."
    )
    p_dedup.add_argument(
        "--column",
        required=True,
        help="Column containing the values to compare.",
    )
    p_dedup.add_argument(
        "--threshold",
        type=float,
        default=0.90,
        help="Minimum similarity score [0.0-1.0] (default: 0.90).",
    )
    p_dedup.add_argument(
        "--min-length",
        type=int,
        default=0,
        help="Minimum normalized length required to consider a value (default: 0).",
    )
    p_dedup.add_argument(
        "--keep-ta-marbuta",
        action="store_true",
        help="Disable the default ة -> ه normalization rule.",
    )
    p_dedup.add_argument(
        "--encoding",
        default="utf-8-sig",
        help="Text encoding of CSV input (default: utf-8-sig).",
    )
    p_dedup.add_argument(
        "--force",
        action="store_true",
        help="Overwrite the output file if it already exists.",
    )

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Execute the ar-tabular CLI.

    Returns:
        Process exit code (``0`` on success, non-zero on failure).
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    if not getattr(args, "command", None):
        parser.print_help()
        return 2

    try:
        if args.command == "normalize":
            return _cmd_normalize(args)
        if args.command == "deduplicate":
            return _cmd_deduplicate(args)
    except FileExistsError as exc:
        _say(f"Error: {exc}", sys.stderr)
        return 1
    except (FileNotFoundError, pd.errors.EmptyDataError) as exc:
        _say(f"Error: {exc}", sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 - surface a clean CLI error
        _say(f"Error: {exc}", sys.stderr)
        return 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
