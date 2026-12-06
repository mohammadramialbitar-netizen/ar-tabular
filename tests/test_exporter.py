import zipfile

import pandas as pd
import pytest

from ar_tabular import export_excel


def test_rtl_and_formatting(tmp_path, names_df, load):
    path = export_excel(names_df, tmp_path / "out.xlsx")
    ws = load(path)["Data"]
    assert ws.sheet_view.rightToLeft is True
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref == "A1:B5"
    assert ws["A1"].font.bold
    assert ws["A1"].fill.start_color.rgb.endswith("17365D")
    assert ws["A2"].value == "أحمد علي"
    assert ws["A5"].value is None


def test_rtl_flag_is_in_raw_xml(tmp_path, names_df):
    path = export_excel({"أ": names_df, "ب": names_df}, tmp_path / "out.xlsx")
    with zipfile.ZipFile(path) as archive:
        for number in (1, 2):
            xml = archive.read(f"xl/worksheets/sheet{number}.xml").decode("utf-8")
            assert 'rightToLeft="1"' in xml


def test_options_disabled(tmp_path, names_df, load):
    path = export_excel(
        names_df, tmp_path / "o.xlsx", rtl=False, freeze_panes=None, auto_filter=False
    )
    ws = load(path).active
    assert not ws.sheet_view.rightToLeft
    assert ws.freeze_panes is None and ws.auto_filter.ref is None


@pytest.mark.parametrize(
    "given, written",
    [("a", "a.xlsx"), ("report.2026.12", "report.2026.12.xlsx"), ("B.XLSX", "B.XLSX")],
)
def test_suffix(tmp_path, names_df, given, written):
    assert export_excel(names_df, tmp_path / given).name == written


def test_creates_parent_directories(tmp_path, names_df):
    assert export_excel(names_df, tmp_path / "a" / "b" / "c.xlsx").exists()


def test_overwrite_protection(tmp_path, names_df):
    path = export_excel(names_df, tmp_path / "a.xlsx")
    with pytest.raises(FileExistsError):
        export_excel(names_df, path)
    assert export_excel(names_df, path, overwrite=True) == path


def test_failed_export_keeps_existing_file(tmp_path, names_df):
    path = export_excel(names_df, tmp_path / "a.xlsx")
    before = path.read_bytes()
    with pytest.raises(ValueError):
        export_excel(names_df, path, overwrite=True, header_fill="red")
    assert path.read_bytes() == before
    assert list(tmp_path.iterdir()) == [path]


def test_formulas_stored_as_text(tmp_path, load):
    df = pd.DataFrame({"=h": ['=HYPERLINK("http://x","y")']})
    ws = load(export_excel(df, tmp_path / "f.xlsx")).active
    assert [ws["A1"].data_type, ws["A2"].data_type] == ["s", "s"]
    assert ws["A2"].value.startswith("=HYPERLINK")


def test_formulas_opt_in(tmp_path, load):
    path = export_excel(pd.DataFrame({"a": ["=1+1"]}), tmp_path / "f.xlsx", allow_formulas=True)
    assert load(path).active["A2"].data_type == "f"


def test_control_characters_removed_with_warning(tmp_path, load):
    df = pd.DataFrame({"a\x01": ["علي\x00\x0b"]})
    with pytest.warns(UserWarning, match="control characters"):
        path = export_excel(df, tmp_path / "c.xlsx")
    ws = load(path).active
    assert (ws["A1"].value, ws["A2"].value) == ("a", "علي")
    assert df.iloc[0, 0] == "علي\x00\x0b"


@pytest.mark.parametrize("frame", [pd.DataFrame(), pd.DataFrame({"a": []})])
def test_empty_frames(tmp_path, frame, load):
    ws = load(export_excel(frame, tmp_path / "e.xlsx")).active
    assert ws.sheet_view.rightToLeft


def test_duplicate_column_names(tmp_path, load):
    df = pd.DataFrame([["a", "b"]], columns=["n", "n"])
    ws = load(export_excel(df, tmp_path / "d.xlsx", column_widths={"n": 33})).active
    assert ws.column_dimensions["B"].width == 33
    export_excel(df, tmp_path / "d2.xlsx")


def test_index_and_multiindex_rows(tmp_path, load):
    index = pd.MultiIndex.from_tuples([("a", 1), ("b", 2)])
    df = pd.DataFrame({"v": ["x" * 40, "y"]}, index=index)
    ws = load(export_excel(df, tmp_path / "m.xlsx", index=True)).active
    assert ws.column_dimensions["C"].width == 42


def test_autofit_is_capped(tmp_path, load):
    ws = load(export_excel(pd.DataFrame({"a": ["م" * 500]}), tmp_path / "w.xlsx")).active
    assert ws.column_dimensions["A"].width == 80


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"": pd.DataFrame()},
        {"x" * 32: pd.DataFrame()},
        {"a/b": pd.DataFrame()},
        {"'q'": pd.DataFrame()},
        {"History": pd.DataFrame()},
        {"A": pd.DataFrame(), "a": pd.DataFrame()},
        pd.DataFrame({("a", "x"): [1]}),
    ],
)
def test_invalid_input(tmp_path, data):
    with pytest.raises(ValueError):
        export_excel(data, tmp_path / "x.xlsx")
    assert not (tmp_path / "x.xlsx").exists()


def test_invalid_data_type(tmp_path):
    with pytest.raises(TypeError):
        export_excel([1, 2], tmp_path / "x.xlsx")
