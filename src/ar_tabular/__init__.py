"""ar-tabular: Arabic-aware data cleaning and deduplication for tabular workflows."""

from ar_tabular.__about__ import __version__
from ar_tabular.deduplicator import (
    DuplicateMatch,
    SimilarityScorer,
    find_dataframe_duplicates,
    find_duplicates,
    sequence_similarity,
)
from ar_tabular.exporter import export_excel
from ar_tabular.normalizer import (
    NormalizationOptions,
    normalize_arabic,
    normalize_dataframe,
    normalize_series,
)

__all__ = [
    "__version__",
    "NormalizationOptions",
    "normalize_arabic",
    "normalize_series",
    "normalize_dataframe",
    "DuplicateMatch",
    "SimilarityScorer",
    "find_duplicates",
    "find_dataframe_duplicates",
    "sequence_similarity",
    "export_excel",
]
