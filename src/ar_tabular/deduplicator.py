"""Fuzzy duplicate detection for Arabic names and text values."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Callable, Iterator, List, Optional, Sequence, Tuple

import pandas as pd

from ar_tabular.normalizer import (
    NormalizationOptions,
    _is_missing,
    _to_text,
    normalize_arabic,
)

__all__ = [
    "SimilarityScorer",
    "DuplicateMatch",
    "sequence_similarity",
    "find_duplicates",
    "find_dataframe_duplicates",
]


SimilarityScorer = Callable[[str, str], float]
"""Type alias for custom string similarity functions returning ``[0.0, 1.0]``."""


@dataclass(frozen=True)
class DuplicateMatch:
    """Represent a candidate duplicate pair.

    Attributes:
        left_position:
            Zero-based position of the first value in the input sequence.
        right_position:
            Zero-based position of the second value in the input sequence.
        left_value:
            Original value of the first candidate.
        right_value:
            Original value of the second candidate.
        normalized_left:
            Normalized comparison value of the first candidate.
        normalized_right:
            Normalized comparison value of the second candidate.
        similarity:
            Similarity score in ``[0.0, 1.0]``.
    """

    left_position: int
    right_position: int
    left_value: str
    right_value: str
    normalized_left: str
    normalized_right: str
    similarity: float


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


_REPORT_COLUMNS = [
    "left_index",
    "right_index",
    "left_position",
    "right_position",
    "left_value",
    "right_value",
    "normalized_left",
    "normalized_right",
    "similarity",
]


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
