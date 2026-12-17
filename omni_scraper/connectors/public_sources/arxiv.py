"""arXiv connector for scientific paper search."""

from __future__ import annotations

from xml.etree import ElementTree

from omni_scraper.connectors.base import BaseConnector
from omni_scraper.connectors.http import HttpClient
from omni_scraper.pipelines.normalize import NormalizedDocument, normalize_document

ATOM = "http://www.w3.org/2005/Atom"


class ArxivConnector(BaseConnector):
    """Search arXiv through its public Atom API."""

    name = "arxiv"
    endpoint = "https://export.arxiv.org/api/query"

    def __init__(self, client: HttpClient | None = None) -> None:
        self._client = client or HttpClient()
        self._owns_client = client is None

    async def fetch(self, query: str, limit: int = 25) -> list[NormalizedDocument]:
        text = await self._client.get_text(
            self.endpoint,
            params={
                "search_query": f'all:"{query}"',
                "start": 0,
                "max_results": min(max(limit, 1), 100),
                "sortBy": "submittedDate",
                "sortOrder": "descending",
            },
        )
        root = ElementTree.fromstring(text)
        documents: list[NormalizedDocument] = []
        for entry in root.findall(f"{{{ATOM}}}entry"):
            entry_id = _text(entry, "id")
            title = " ".join(_text(entry, "title").split())
            summary = " ".join(_text(entry, "summary").split())
            authors = [
                _text(author, "name")
                for author in entry.findall(f"{{{ATOM}}}author")
                if _text(author, "name")
            ]
            documents.append(
                normalize_document(
                    source=self.name,
                    record_id=entry_id.rsplit("/", 1)[-1] if entry_id else None,
                    title=title,
                    content=summary,
                    url=entry_id,
                    timestamp=_text(entry, "published") or _text(entry, "updated"),
                    engagement=0,
                    raw_metadata={"authors": authors, "categories": [node.attrib.get("term") for node in entry.findall(f"{{{ATOM}}}category")]},
                )
            )
        return documents

    async def close(self) -> None:
        if self._owns_client:
            await self._client.close()


def _text(element: ElementTree.Element, tag: str) -> str:
    child = element.find(f"{{{ATOM}}}{tag}")
    return (child.text or "").strip() if child is not None else ""