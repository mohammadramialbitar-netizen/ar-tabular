import random

import numpy as np
import pandas as pd
import pytest

from ar_tabular import find_dataframe_duplicates, find_duplicates, sequence_similarity


def test_arabic_spelling_variants_match():
    [match] = find_duplicates(["أحمد علي", "احمد على"])
    assert (match.left_position, match.right_position, match.similarity) == (0, 1, 1.0)
    assert match.left_value == "أحمد علي"


def test_missing_and_blank_skipped_positions_preserved():
    matches = find_duplicates([None, "علي", np.nan, "  ", pd.NA, "عَلي"])
    assert [(m.left_position, m.right_position) for m in matches] == [(1, 5)]


@pytest.mark.parametrize("values", [[], ["only"], [None, np.nan]])
def test_no_pairs(values):
    assert find_duplicates(values) == []


def test_case_insensitive_by_default():
    values = ["Ahmed أحمد", "AHMED احمد"]
    assert len(find_duplicates(values)) == 1
    assert find_duplicates(values, ignore_case=False) == []


def test_scorer_is_symmetric():
    assert sequence_similarity("tide", "diet") == sequence_similarity("diet", "tide")


def test_long_strings_not_zeroed_by_autojunk():
    base = "محمد عبدالله " * 20
    assert sequence_similarity(base + "x", "y" + base) > 0.99


@pytest.mark.parametrize("a, b, score", [("", "", 1.0), ("a", "", 0.0), ("", "a", 0.0)])
def test_scorer_empty(a, b, score):
    assert sequence_similarity(a, b) == score


@pytest.mark.parametrize("threshold", [0.0, 0.5, 0.8, 0.9, 1.0])
def test_prefilter_agrees_with_brute_force(threshold):
    rng = random.Random(1234)
    values = ["".join(rng.choice("ابتمنل ") for _ in range(rng.randint(1, 12))) for _ in range(150)]
    # A custom scorer disables the prefilter, so it serves as the reference.
    brute = find_duplicates(values, threshold, scorer=lambda a, b: sequence_similarity(a, b))
    assert find_duplicates(values, threshold) == brute


def test_custom_scorer_and_min_length():
    assert len(find_duplicates(["ab", "cd"], scorer=lambda a, b: 1.0)) == 1
    assert find_duplicates(["ab", "abcd"], min_length=3, threshold=0.0) == []


@pytest.mark.parametrize(
    "kwargs", [{"threshold": -0.1}, {"threshold": 1.1}, {"threshold": float("nan")}, {"min_length": -1}]
)
def test_invalid_arguments(kwargs):
    with pytest.raises(ValueError):
        find_duplicates(["a"], **kwargs)


@pytest.mark.parametrize("values", ["abc", b"abc", [b"abc"]])
def test_invalid_input_types(values):
    with pytest.raises(TypeError):
        find_duplicates(values)


def test_dataframe_report_keeps_index_labels():
    df = pd.DataFrame({"n": ["علي", "علي"]}, index=["x", "y"])
    report = find_dataframe_duplicates(df, "n")
    assert report[["left_index", "right_index"]].values.tolist() == [["x", "y"]]


def test_empty_dataframe_report_has_columns():
    report = find_dataframe_duplicates(pd.DataFrame({"n": []}), "n")
    assert report.empty and "similarity" in report.columns


def test_dataframe_errors():
    with pytest.raises(KeyError):
        find_dataframe_duplicates(pd.DataFrame({"n": []}), "x")
    with pytest.raises(ValueError):
        find_dataframe_duplicates(pd.DataFrame([["a", "a"]], columns=["n", "n"]), "n")
