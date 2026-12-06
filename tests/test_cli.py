import io
import sys

import pandas as pd
import pytest

from ar_tabular import __version__
from ar_tabular.cli import main


def write_csv(path, text, encoding="utf-8"):
    path.write_bytes(text.encode(encoding))
    return str(path)


def rows(load, path):
    return [[c.value for c in row] for row in load(path).active.iter_rows()]


def test_normalize_preserves_source_values(tmp_path, load):
    src = write_csv(tmp_path / "in.csv", "name,id,code\nأحمد,007,NA\n,008,null\n", "utf-8-sig")
    out = tmp_path / "out.xlsx"
    assert main(["normalize", src, str(out), "--columns", "name"]) == 0
    assert rows(load, out) == [
        ["name", "id", "code", "name_normalized"],
        ["أحمد", "007", "NA", "احمد"],
        [None, "008", "null", None],
    ]


@pytest.mark.parametrize("encoding", ["cp1256", "utf-16"])
def test_legacy_encodings(tmp_path, encoding, load, capsys):
    src = write_csv(tmp_path / "in.csv", "name\nأحمد\n", encoding)
    out = tmp_path / "out.xlsx"
    args = ["normalize", src, str(out), "--columns", "name"]
    assert main(args) == 1
    assert "--encoding" in capsys.readouterr().err
    assert main(args + ["--encoding", encoding]) == 0
    assert rows(load, out)[1] == ["أحمد", "احمد"]


def test_keep_ta_marbuta(tmp_path, load):
    src = write_csv(tmp_path / "in.csv", "name\nسارة\n")
    out = tmp_path / "o.xlsx"
    assert main(["normalize", src, str(out), "--columns", "name", "--keep-ta-marbuta"]) == 0
    assert rows(load, out)[1][1] == "سارة"


def test_deduplicate(tmp_path, load):
    src = write_csv(tmp_path / "in.csv", "name\nأحمد\nاحمد\n")
    out = tmp_path / "dups"
    assert main(["deduplicate", src, str(out), "--column", "name"]) == 0
    wb = load(tmp_path / "dups.xlsx")
    assert wb.sheetnames == ["Duplicate Candidates"]
    assert wb.active.sheet_view.rightToLeft and wb.active.max_row == 2


def test_numeric_excel_header(tmp_path):
    src = tmp_path / "in.xlsx"
    pd.DataFrame({2026: ["أ"]}).to_excel(src, index=False)
    assert main(["normalize", str(src), str(tmp_path / "o.xlsx"), "--columns", "2026"]) == 0


def test_multi_sheet_warns(tmp_path, capsys):
    src = tmp_path / "in.xlsx"
    with pd.ExcelWriter(src) as writer:
        for sheet in ("one", "two"):
            pd.DataFrame({"n": ["a"]}).to_excel(writer, sheet_name=sheet, index=False)
    assert main(["normalize", str(src), str(tmp_path / "o.xlsx"), "--columns", "n"]) == 0
    assert "two" in capsys.readouterr().err


@pytest.mark.parametrize("command", [["normalize", "--columns"], ["deduplicate", "--column"]])
def test_refuses_in_place(tmp_path, command):
    src = tmp_path / "in.xlsx"
    pd.DataFrame({"n": ["a"]}).to_excel(src, index=False)
    before = src.read_bytes()
    assert main([command[0], str(src), str(src), command[1], "n", "--force"]) == 1
    assert src.read_bytes() == before


@pytest.mark.parametrize(
    "name, content",
    [
        ("junk.xlsx", b"not a zip"),
        ("truncated.xlsx", b"PK\x03\x04broken"),
        ("empty.xlsx", b""),
        ("empty.csv", b""),
        ("ragged.csv", b'n,b\n"unterminated,1\n'),
        ("binary.csv", b"\xff\xfe\x00\xd8\x01"),
        ("data.txt", b"n\na\n"),
    ],
)
def test_corrupted_inputs(tmp_path, capsys, name, content):
    src = tmp_path / name
    src.write_bytes(content)
    out = tmp_path / "o.xlsx"
    assert main(["normalize", str(src), str(out), "--columns", "n"]) == 1
    assert capsys.readouterr().err.startswith("Error:")
    assert not out.exists()


@pytest.mark.parametrize(
    "extra",
    [
        ["--column", "missing"],
        ["--column", "n", "--threshold", "2"],
        ["--column", "n", "--min-length", "-1"],
    ],
)
def test_deduplicate_argument_errors(tmp_path, extra):
    src = write_csv(tmp_path / "in.csv", "n\na\n")
    assert main(["deduplicate", src, str(tmp_path / "o.xlsx"), *extra]) == 1


@pytest.mark.parametrize("columns", ["missing", " , "])
def test_normalize_column_errors(tmp_path, columns):
    src = write_csv(tmp_path / "in.csv", "n\na\n")
    assert main(["normalize", src, str(tmp_path / "o.xlsx"), "--columns", columns]) == 1


def test_missing_file_and_existing_output(tmp_path):
    out = tmp_path / "o.xlsx"
    assert main(["normalize", str(tmp_path / "no.csv"), str(out), "--columns", "n"]) == 1
    src = write_csv(tmp_path / "in.csv", "n\na\n")
    args = ["normalize", src, str(out), "--columns", "n"]
    assert main(args) == 0
    assert main(args) == 1
    assert main(args + ["--force"]) == 0


def test_non_utf8_console(tmp_path, monkeypatch):
    src = write_csv(tmp_path / "in.csv", "n\na\n")
    stream = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", stream)
    assert main(["normalize", src, str(tmp_path / "ملف.xlsx"), "--columns", "n"]) == 0


def test_version_and_no_command(capsys):
    with pytest.raises(SystemExit) as info:
        main(["--version"])
    assert info.value.code == 0
    assert __version__ in capsys.readouterr().out
    assert main([]) == 2
