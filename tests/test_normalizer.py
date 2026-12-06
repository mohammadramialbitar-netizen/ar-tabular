import numpy as np
import pandas as pd
import pytest

from ar_tabular import (
    NormalizationOptions,
    normalize_arabic,
    normalize_dataframe,
    normalize_series,
)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("مُحَمَّدٌ", "محمد"),
        ("محـــمد", "محمد"),
        ("أإآ", "ااا"),
        ("مؤمن", "مومن"),
        ("هانئ", "هاني"),
        ("مصطفى", "مصطفي"),
        ("فاطمة", "فاطمه"),
        ("١٢٣ ۴۵۶", "123 456"),
        ("  علي  \t\n حسن  ", "علي حسن"),
        ("‏علي‎﻿", "علي"),
        ("مح­مد", "محمد"),
        ("Ahmed أحمد 2026", "Ahmed احمد 2026"),
        ("", ""),
        ("علي 😀", "علي 😀"),
    ],
)
def test_defaults(raw, expected):
    assert normalize_arabic(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("ﻣﺤﻤﺩ", "محمد"),  # presentation forms
        ("ﻷ", "لا"),  # lam-alef-hamza ligature
        ("أحمد", "احمد"),  # decomposed hamza
        ("ا‏ٔ", "ا"),  # invisible char between the two
        ("اللهؐ ࣰ", "الله"),
        ("١٢٫٥", "12.5"),
        ("١٬٠٠٠", "1000"),
    ],
)
def test_unicode_edge_cases(raw, expected):
    assert normalize_arabic(raw) == expected


def test_decomposed_hamza_kept_when_hamza_normalization_off():
    options = NormalizationOptions(normalize_hamza_forms=False)
    assert normalize_arabic("أ", options) == "أ"


@pytest.mark.parametrize(
    "flag, raw",
    [
        ("remove_diacritics", "مَ"),
        ("remove_tatweel", "مـ"),
        ("normalize_hamza_forms", "أ"),
        ("normalize_alef_maqsura", "ى"),
        ("normalize_ta_marbuta", "ة"),
        ("normalize_digits", "١"),
        ("remove_invisible_chars", "a‏b"),
        ("normalize_unicode", "ﻣ"),
    ],
)
def test_each_rule_can_be_disabled(flag, raw):
    assert normalize_arabic(raw, NormalizationOptions(**{flag: False})) == raw


def test_whitespace_can_be_preserved():
    options = NormalizationOptions(normalize_whitespace=False)
    assert normalize_arabic(" a  b ", options) == " a  b "


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("علي,محمد", "علي محمد"),
        ("علي، محمد؟", "علي محمد"),
        ("«سلام» — Hi!", "سلام Hi"),
        ("12.5", "12.5"),
        ("١٢٫٥", "12.5"),
        ("end.", "end"),
    ],
)
def test_remove_punctuation(raw, expected):
    assert normalize_arabic(raw, NormalizationOptions(remove_punctuation=True)) == expected


@pytest.mark.parametrize("missing", [None, np.nan, pd.NA, pd.NaT])
def test_missing_scalar_returns_none(missing):
    assert normalize_arabic(missing) is None


def test_bytes_rejected():
    with pytest.raises(TypeError, match="bytes"):
        normalize_arabic("علي".encode("utf-8"))
    with pytest.raises(TypeError, match="bytes"):
        normalize_series(pd.Series([b"x"]))


def test_idempotent():
    once = normalize_arabic("  إِسْــلَامَةٌ ١  ")
    assert normalize_arabic(once) == once


def test_series_preserves_missing_index_and_source():
    series = pd.Series(["أ", None, np.nan, pd.NA, 5], index=[0, 0, 1, 1, 2], dtype=object)
    result = normalize_series(series)
    assert result.iloc[0] == "ا"
    assert result.iloc[1] is None
    assert pd.isna(result.iloc[2]) and result.iloc[3] is pd.NA
    assert result.iloc[4] == "5"
    assert list(result.index) == [0, 0, 1, 1, 2]
    assert series.iloc[0] == "أ"


@pytest.mark.parametrize(
    "series",
    [
        pd.Series([], dtype=object),
        pd.Series([np.nan, np.nan]),
        pd.Series(["أ", None], dtype="string"),
        pd.Series(["أ", "ب"], dtype="category"),
    ],
)
def test_series_dtypes(series):
    result = normalize_series(series)
    assert result.dtype == object
    assert len(result) == len(series)


def test_series_matches_scalar_api():
    values = ["أ  ة", "A B", "ﻻ"]
    assert normalize_series(pd.Series(values)).tolist() == [normalize_arabic(v) for v in values]


def test_series_type_check():
    with pytest.raises(TypeError):
        normalize_series(["a"])


def test_dataframe_adds_columns_without_mutating(names_df):
    original = names_df.copy()
    result = normalize_dataframe(names_df, "name")
    assert result["name_normalized"].iloc[0] == "احمد علي"
    pd.testing.assert_frame_equal(names_df, original)


def test_dataframe_empty():
    result = normalize_dataframe(pd.DataFrame({"name": []}), ["name"])
    assert result.empty and "name_normalized" in result


def test_dataframe_integer_column_label():
    assert normalize_dataframe(pd.DataFrame([["أ"]]), 0)["0_normalized"].iloc[0] == "ا"


@pytest.mark.parametrize(
    "frame, kwargs, error",
    [
        (pd.DataFrame({"n": ["a"]}), {"columns": "missing"}, KeyError),
        (pd.DataFrame([["a", "b"]], columns=["n", "n"]), {"columns": "n"}, ValueError),
        (pd.DataFrame({"n": ["a"]}), {"columns": "n", "suffix": ""}, ValueError),
        (pd.DataFrame({"n": ["a"], "n_normalized": ["keep"]}), {"columns": "n"}, ValueError),
        (["not a frame"], {"columns": "n"}, TypeError),
    ],
)
def test_dataframe_errors(frame, kwargs, error):
    with pytest.raises(error):
        normalize_dataframe(frame, **kwargs)
