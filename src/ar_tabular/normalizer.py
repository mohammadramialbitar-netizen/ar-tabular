"""Arabic text normalization utilities for tabular data."""

from __future__ import annotations

import re
import string
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from typing import Hashable, List, Optional, Sequence, Union

import pandas as pd

__all__ = [
    "NormalizationOptions",
    "normalize_arabic",
    "normalize_series",
    "normalize_dataframe",
]


# ---------------------------------------------------------------------------
# Character inventories
# ---------------------------------------------------------------------------

# Arabic diacritics (tashkeel) and Quranic annotation marks.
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

# Invisible / directional formatting characters.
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

# Hamza-bearing letters -> base form.
_HAMZA_MAP: dict[str, str] = {
    "\u0623": "\u0627",  # أ -> ا
    "\u0625": "\u0627",  # إ -> ا
    "\u0622": "\u0627",  # آ -> ا
    "\u0624": "\u0648",  # ؤ -> و
    "\u0626": "\u064A",  # ئ -> ي
}

# Alef maqsura -> ya; ta marbuta -> ha.
_ALEF_MAQSURA_MAP: dict[str, str] = {"\u0649": "\u064A"}  # ى -> ي
_TA_MARBUTA_MAP: dict[str, str] = {"\u0629": "\u0647"}    # ة -> ه

# Arabic-Indic and Extended Arabic-Indic digits -> ASCII.
_DIGIT_MAP: dict[str, str] = {
    **{chr(0x0660 + i): str(i) for i in range(10)},
    **{chr(0x06F0 + i): str(i) for i in range(10)},
}

# Punctuation to remove when remove_punctuation=True.
_ARABIC_PUNCT = "\u060C\u061B\u061F\u066A\u066B\u066C\u066D\u06D4"
_TYPOGRAPHIC_PUNCT = "\u00AB\u00BB\u2013\u2014\u2018\u2019\u201C\u201D\u2026"
_ALL_PUNCT = re.escape(_ARABIC_PUNCT + _TYPOGRAPHIC_PUNCT + string.punctuation)
# Any punctuation mark, except a decimal/grouping separator between two digits.
_PUNCT_RE = re.compile(rf"(?!(?<=\d)[.,\u066B\u066C](?=\d))[{_ALL_PUNCT}]")

# Arabic presentation forms (common in PDF extracts and legacy systems) -> base letters.
_PRESENTATION_FORMS: dict[int, str] = {
    cp: unicodedata.normalize("NFKC", chr(cp))
    for start, stop in ((0xFB50, 0xFE00), (0xFE70, 0xFEFF))
    for cp in range(start, stop)
    if unicodedata.normalize("NFKC", chr(cp)) != chr(cp)
}

_INVISIBLE_TABLE = str.maketrans("", "", _INVISIBLE_CHARS)

# Whitespace collapsing (works on Unicode whitespace incl. NBSP, NNBSP, etc.).
_WHITESPACE_RE = re.compile(r"\s+")


# ---------------------------------------------------------------------------
# Public options
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class NormalizationOptions:
    """Configure Arabic text normalization behavior.

    Attributes:
        remove_diacritics:
            Remove Arabic vowel marks and diacritical characters.
        remove_tatweel:
            Remove the Arabic tatweel character (U+0640).
        normalize_hamza_forms:
            Normalize hamza-bearing letters:
            ``أ``, ``إ``, ``آ`` -> ``ا``; ``ؤ`` -> ``و``; ``ئ`` -> ``ي``.
        normalize_alef_maqsura:
            Normalize alef maqsura: ``ى`` -> ``ي``.
        normalize_ta_marbuta:
            Normalize ta marbuta: ``ة`` -> ``ه``.
        normalize_whitespace:
            Trim leading/trailing whitespace and collapse consecutive
            whitespace characters into a single ASCII space.
        remove_punctuation:
            Remove Arabic and Latin punctuation characters.
        normalize_digits:
            Convert Arabic-Indic (``٠-٩``) and Extended Arabic-Indic
            (``۰-۹``) digits to ASCII (``0-9``).
        remove_invisible_chars:
            Strip directional / zero-width Unicode formatting characters
            (RLM, LRM, ZWJ, ZWNJ, BOM, etc.).
        normalize_unicode:
            Compose to Unicode NFC (so ``ا`` + combining hamza equals ``أ``) and
            replace Arabic presentation forms with their base letters.
    """

    remove_diacritics: bool = True
    remove_tatweel: bool = True
    normalize_hamza_forms: bool = True
    normalize_alef_maqsura: bool = True
    normalize_ta_marbuta: bool = True
    normalize_whitespace: bool = True
    remove_punctuation: bool = False
    normalize_digits: bool = True
    remove_invisible_chars: bool = True
    normalize_unicode: bool = True


# ---------------------------------------------------------------------------
# Internals
# ---------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _build_translation_table(options: NormalizationOptions) -> dict:
    """Build (and cache) a ``str.translate`` table for the given options."""
    table: dict = {}
    if options.remove_diacritics:
        for ch in _DIACRITICS:
            table[ord(ch)] = None
    if options.remove_tatweel:
        table[0x0640] = None
    if options.normalize_hamza_forms:
        for src, dst in _HAMZA_MAP.items():
            table[ord(src)] = dst
    if options.normalize_alef_maqsura:
        for src, dst in _ALEF_MAQSURA_MAP.items():
            table[ord(src)] = dst
    if options.normalize_ta_marbuta:
        for src, dst in _TA_MARBUTA_MAP.items():
            table[ord(src)] = dst
    if options.normalize_digits:
        for src, dst in _DIGIT_MAP.items():
            table[ord(src)] = dst
    return table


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


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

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
