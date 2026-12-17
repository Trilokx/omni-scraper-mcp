"""Shared data models and normalization helpers for Omni Scraper."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class Metrics(BaseModel):
    """Normalized engagement and sentiment metrics.

    Connectors may expose different counters. They are collapsed into a single
    comparable engagement number while preserving source-specific counters in
    ``raw_metadata``.
    """

    model_config = ConfigDict(extra="allow")

    engagement: float = 0.0
    sentiment_score: float | None = None


class NormalizedDocument(BaseModel):
    """Canonical record consumed by evaluators and downstream applications."""

    model_config = ConfigDict(extra="forbid")

    id: str
    source: str
    title: str
    content: str = ""
    url: str = ""
    timestamp: datetime
    metrics: Metrics = Field(default_factory=Metrics)
    raw_metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("timestamp", mode="before")
    @classmethod
    def parse_timestamp(cls, value: Any) -> datetime:
        return ensure_datetime(value)

    @field_validator("url", mode="before")
    @classmethod
    def stringify_url(cls, value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, HttpUrl):
            return str(value)
        return str(value)


class ConnectorError(BaseModel):
    """Serializable connector failure used by CLI and MCP responses."""

    source: str
    message: str
    retryable: bool = False


class ScrapeResult(BaseModel):
    """Complete execution result for one scraper request."""

    query: str
    documents: list[NormalizedDocument] = Field(default_factory=list)
    errors: list[ConnectorError] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


def ensure_datetime(value: Any) -> datetime:
    """Coerce common API timestamp formats to timezone-aware datetimes."""

    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, (int, float)):
        # Heuristics cover seconds, milliseconds, microseconds and nanoseconds.
        numeric = float(value)
        while numeric > 10_000_000_000:
            numeric /= 1000
        return datetime.fromtimestamp(numeric, tz=UTC)
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return datetime.now(tz=UTC)
        if raw.isdigit():
            return ensure_datetime(int(raw))
        normalized = raw.replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(normalized)
        except ValueError:
            from email.utils import parsedate_to_datetime

            parsed = parsedate_to_datetime(raw)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    return datetime.now(tz=UTC)


def stable_id(source: str, *parts: Any) -> str:
    """Create a deterministic identifier from source and source-specific fields."""

    material = "\x1f".join(str(part or "") for part in (source, *parts))
    return sha256(material.encode("utf-8")).hexdigest()[:24]


def normalize_document(
    *,
    source: str,
    title: Any,
    content: Any = "",
    url: Any = "",
    timestamp: Any = None,
    engagement: Any = 0,
    sentiment_score: Any = None,
    raw_metadata: Mapping[str, Any] | None = None,
    record_id: str | None = None,
) -> NormalizedDocument:
    """Build a canonical document from connector-specific values."""

    metadata = dict(raw_metadata or {})
    identifier = record_id or stable_id(source, url, title, timestamp)
    try:
        normalized_engagement = float(engagement or 0)
    except (TypeError, ValueError):
        normalized_engagement = 0.0
    try:
        normalized_sentiment = (
            None if sentiment_score is None else float(sentiment_score)
        )
    except (TypeError, ValueError):
        normalized_sentiment = None
    return NormalizedDocument(
        id=identifier,
        source=source,
        title=str(title or "Untitled").strip() or "Untitled",
        content=str(content or "").strip(),
        url=str(url or "").strip(),
        timestamp=ensure_datetime(timestamp),
        metrics=Metrics(
            engagement=normalized_engagement,
            sentiment_score=normalized_sentiment,
        ),
        raw_metadata=metadata,
    )


def deduplicate_documents(
    documents: Iterable[NormalizedDocument],
) -> list[NormalizedDocument]:
    """Keep the first occurrence of each document id."""

    seen: set[str] = set()
    result: list[NormalizedDocument] = []
    for document in documents:
        if document.id in seen:
            continue
        seen.add(document.id)
        result.append(document)
    return result