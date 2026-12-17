"""Normalization and evaluation pipelines."""

from pipelines.jev_evaluator import (
    JevBatchResult,
    JevEvaluation,
    JevEvaluator,
    load_preset,
)
from pipelines.normalize import (
    ConnectorError,
    Metrics,
    NormalizedDocument,
    ScrapeResult,
    deduplicate_documents,
    normalize_document,
)

__all__ = [
    "ConnectorError",
    "JevBatchResult",
    "JevEvaluation",
    "JevEvaluator",
    "Metrics",
    "NormalizedDocument",
    "ScrapeResult",
    "deduplicate_documents",
    "load_preset",
    "normalize_document",
]