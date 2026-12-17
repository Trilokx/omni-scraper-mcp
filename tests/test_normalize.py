from datetime import UTC, datetime

from omni_scraper.pipelines.normalize import deduplicate_documents, normalize_document


def test_normalize_document_coerces_values() -> None:
    document = normalize_document(
        source="test",
        title="  Example  ",
        content=None,
        url=None,
        timestamp="2026-09-20T10:00:00Z",
        engagement="12.5",
        raw_metadata={"kind": "test"},
    )

    assert document.title == "Example"
    assert document.content == ""
    assert document.url == ""
    assert document.metrics.engagement == 12.5
    assert document.timestamp == datetime(2026, 9, 20, 10, 0, tzinfo=UTC)
    assert document.raw_metadata == {"kind": "test"}


def test_deduplicate_documents_keeps_first() -> None:
    first = normalize_document(source="test", record_id="same", title="First")
    second = normalize_document(source="test", record_id="same", title="Second")

    assert [item.title for item in deduplicate_documents([first, second])] == ["First"]