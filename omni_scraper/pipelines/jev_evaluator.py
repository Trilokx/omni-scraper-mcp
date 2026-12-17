"""Type-safe local and remote evaluation of normalized documents."""

from __future__ import annotations

import json
import logging
import math
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from omni_scraper.connectors.http import HttpClient, get_settings
from omni_scraper.paths import CONFIG_DIR
from omni_scraper.pipelines.normalize import NormalizedDocument

LOGGER = logging.getLogger(__name__)
DEFAULT_PRESET_PATH = CONFIG_DIR / "jev_presets.json"

PAIN_POINT_CRITERIA = {
    "Acute pain": "The document describes an urgent, concrete operational or commercial problem.",
    "Missing capability": "A required feature, integration or workflow is absent or inadequate.",
    "Pricing friction": "Cost, seat minimums or packaging are creating explicit resistance.",
    "Support friction": "Poor support, reliability or response time is causing active dissatisfaction.",
    "Trend signal": "The document shows accelerating demand or attention without a specific defect.",
    "None": "The available evidence does not support a meaningful commercial pain point.",
}

SCORE_RUBRIC = [
    "0: no useful commercial fit",
    "1: very weak fit",
    "2: weak fit",
    "3: limited fit",
    "4: below-average fit",
    "5: neutral to reasonable fit",
    "6: reasonable fit",
    "7: good fit with concrete evidence",
    "8: very strong fit with clear commercial potential",
    "9: exceptional, directly actionable opportunity",
]


class JevPreset(BaseModel):
    """A reusable evaluation profile loaded from ``jev_presets.json``."""

    model_config = ConfigDict(extra="allow")

    description: str = ""
    positive_keywords: dict[str, float] = Field(default_factory=dict)
    negative_keywords: dict[str, float] = Field(default_factory=dict)
    minimum_score: float = 0.0
    weights: dict[str, float] = Field(default_factory=dict)


class JevSignal(BaseModel):
    """One evidence signal found in a document."""

    phrase: str
    weight: float
    occurrences: int


class JevEvaluation(BaseModel):
    """Typed evaluator output suitable for JSON or MCP transport."""

    document_id: str
    source: str
    preset: str
    score: float
    raw_score: float
    passed: bool
    confidence: float
    signals: list[JevSignal] = Field(default_factory=list)
    summary: str = ""
    recommended_action: str = ""
    evaluator: str = "local"
    problem_probability: float | None = None
    pain_point: str | None = None
    model: str | None = None
    usage: dict[str, int] = Field(default_factory=dict)


class JevBatchResult(BaseModel):
    """Evaluation results for a collection of documents."""

    preset: str
    minimum_score: float
    results: list[JevEvaluation] = Field(default_factory=list)


class _NoulAnswer(BaseModel):
    type: str = "noul"
    noul: float


class _ChoiceAnswer(BaseModel):
    type: str = "choice"
    choice: str
    confidence: float = 0.0


class _ScoreAnswer(BaseModel):
    type: str = "score"
    score: float
    confidence: float = 0.0


class _DecisionAnswers(BaseModel):
    problem_probability: _NoulAnswer
    pain_point: _ChoiceAnswer
    commercial_fit: _ScoreAnswer


class _DecisionUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0


class _DecisionResponse(BaseModel):
    model: str
    answers: _DecisionAnswers
    usage: _DecisionUsage = Field(default_factory=_DecisionUsage)


class JevEvaluator:
    """Evaluate documents with TypeSafe Jev through OpenRouter or a local fallback."""

    def __init__(
        self,
        *,
        preset_path: str | Path = DEFAULT_PRESET_PATH,
        preset_name: str = "market_opportunity_scanner",
        client: HttpClient | None = None,
    ) -> None:
        self.preset_path = Path(preset_path)
        self.preset_name = preset_name
        self.preset = load_preset(self.preset_path, preset_name)
        self._client = client
        self._owns_client = client is None

    async def evaluate_many(
        self,
        documents: Iterable[NormalizedDocument],
    ) -> JevBatchResult:
        """Evaluate every document with the selected preset."""

        results: list[JevEvaluation] = []
        for document in documents:
            results.append(await self.evaluate(document))
        return JevBatchResult(
            preset=self.preset_name,
            minimum_score=self.preset.minimum_score,
            results=results,
        )

    async def evaluate(self, document: NormalizedDocument) -> JevEvaluation:
        """Evaluate one document, preferring OpenRouter Jev when configured."""

        settings = get_settings()
        if settings.openrouter_api_key:
            try:
                return await self._evaluate_openrouter(
                    document,
                    settings.openrouter_base_url,
                    settings.openrouter_api_key,
                    settings.openrouter_jev_model,
                )
            except Exception as exc:  # noqa: BLE001 - local scoring is the fallback
                LOGGER.warning("OpenRouter Jev evaluation failed; using local scorer: %s", exc)
        if settings.jev_api_url:
            try:
                return await self._evaluate_remote(document, settings.jev_api_url)
            except Exception as exc:  # noqa: BLE001 - local scoring is the fallback
                LOGGER.warning("Remote Jev evaluation failed; using local scorer: %s", exc)
        return self._evaluate_local(document)

    async def _evaluate_openrouter(
        self,
        document: NormalizedDocument,
        base_url: str,
        api_key: str,
        model: str,
    ) -> JevEvaluation:
        payload = self._openrouter_payload(document, model)
        owns_client = self._client is None
        client = self._client or HttpClient()
        try:
            response = await client.request(
                "POST",
                f"{base_url.rstrip('/')}/alpha/decisions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://localhost/omni-scraper",
                    "X-Title": "Omni Scraper Jev Evaluation",
                },
                json=payload,
            )
            parsed = _DecisionResponse.model_validate(response.json())
        finally:
            if owns_client:
                await client.close()
        score = max(0.0, min(100.0, (parsed.answers.commercial_fit.score / 9.0) * 100))
        confidence = max(0.0, min(1.0, parsed.answers.commercial_fit.confidence))
        passed = score >= self.preset.minimum_score
        summary = (
            f"Jev found {parsed.answers.pain_point.choice!r} with "
            f"{parsed.answers.problem_probability.noul:.0%} problem probability."
        )
        return JevEvaluation(
            document_id=document.id,
            source=document.source,
            preset=self.preset_name,
            score=round(score, 2),
            raw_score=round(parsed.answers.commercial_fit.score, 2),
            passed=passed,
            confidence=round(confidence, 4),
            summary=summary,
            recommended_action=_recommended_action(score, self.preset.minimum_score),
            evaluator="openrouter:typesafe",
            problem_probability=parsed.answers.problem_probability.noul,
            pain_point=parsed.answers.pain_point.choice,
            model=parsed.model,
            usage=parsed.usage.model_dump(),
        )

    def _openrouter_payload(self, document: NormalizedDocument, model: str) -> dict[str, Any]:
        return {
            "model": model,
            "state": {
                "preset": self.preset_name,
                "preset_description": self.preset.description,
                "document": document.model_dump(mode="json"),
            },
            "questions": {
                "problem_probability": {
                    "type": "noul",
                    "instructions": "Does the document provide concrete evidence of an urgent commercial or operational problem?",
                    "criteria": {
                        "true": "The evidence is specific, current and materially painful.",
                        "false": "The evidence is generic, stale or does not establish a real problem.",
                    },
                },
                "pain_point": {
                    "type": "choice",
                    "instructions": "What is the strongest commercial pain point supported only by the supplied state?",
                    "criteria": PAIN_POINT_CRITERIA,
                },
                "commercial_fit": {
                    "type": "score",
                    "instructions": (
                        "Score the document for the selected preset. Weigh evidence quality, urgency, "
                        "commercial intent and actionability."
                    ),
                    "criteria": SCORE_RUBRIC,
                },
            },
        }

    async def _evaluate_remote(self, document: NormalizedDocument, base_url: str) -> JevEvaluation:
        client = self._client or HttpClient()
        owns_client = self._client is None
        try:
            headers = {"Content-Type": "application/json"}
            if get_settings().jev_api_key:
                headers["Authorization"] = f"Bearer {get_settings().jev_api_key}"
            payload = {
                "preset": self.preset.model_dump(),
                "preset_name": self.preset_name,
                "document": document.model_dump(mode="json"),
            }
            response = await client.request(
                "POST",
                f"{base_url.rstrip('/')}/evaluate",
                headers=headers,
                json=payload,
            )
            return JevEvaluation.model_validate(response.json())
        finally:
            if owns_client:
                await client.close()

    def _evaluate_local(self, document: NormalizedDocument) -> JevEvaluation:
        text = f"{document.title}\n{document.content}".casefold()
        signals: list[JevSignal] = []
        raw_score = 0.0
        for phrase, weight in self.preset.positive_keywords.items():
            occurrences = text.count(phrase.casefold())
            if occurrences:
                raw_score += float(weight) * min(occurrences, 3)
                signals.append(JevSignal(phrase=phrase, weight=float(weight), occurrences=occurrences))
        for phrase, weight in self.preset.negative_keywords.items():
            occurrences = text.count(phrase.casefold())
            if occurrences:
                raw_score += float(weight) * min(occurrences, 3)
                signals.append(JevSignal(phrase=phrase, weight=float(weight), occurrences=occurrences))

        engagement_score = min(1.0, math.log1p(max(document.metrics.engagement, 0.0)) / 10.0)
        recency_score = _recency_score(document.timestamp)
        commercial_score = min(1.0, max(raw_score, 0.0) / 20.0)
        frequency_score = min(1.0, len(signals) / max(len(self.preset.positive_keywords), 1))
        weights = {
            "engagement": self.preset.weights.get("engagement", 0.15),
            "recency": self.preset.weights.get("recency", 0.20),
            "commercial_intent": self.preset.weights.get("commercial_intent", 0.45),
            "frequency": self.preset.weights.get("frequency", 0.20),
        }
        weight_total = sum(weights.values()) or 1.0
        score = 100 * (
            engagement_score * weights["engagement"]
            + recency_score * weights["recency"]
            + commercial_score * weights["commercial_intent"]
            + frequency_score * weights["frequency"]
        ) / weight_total
        negative_penalty = max(0.0, -raw_score) * 4.0
        score = max(0.0, score - negative_penalty)
        passed = score >= self.preset.minimum_score
        strongest = max(signals, key=lambda item: abs(item.weight), default=None)
        summary = (
            f"Matched {len(signals)} signal(s); strongest signal: {strongest.phrase!r}."
            if strongest
            else "No configured evidence signals matched."
        )
        return JevEvaluation(
            document_id=document.id,
            source=document.source,
            preset=self.preset_name,
            score=round(score, 2),
            raw_score=round(raw_score, 2),
            passed=passed,
            confidence=min(1.0, 0.35 + (len(signals) * 0.08)),
            signals=signals,
            summary=summary,
            recommended_action=_recommended_action(score, self.preset.minimum_score),
        )

    async def close(self) -> None:
        if self._client is not None and self._owns_client:
            await self._client.close()


def load_preset(path: str | Path, name: str) -> JevPreset:
    """Load and validate one preset from JSON."""

    payload: Mapping[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
    if name not in payload:
        available = ", ".join(sorted(payload))
        raise KeyError(f"Unknown preset {name!r}. Available: {available}")
    raw = dict(payload[name])
    raw.setdefault("description", "")
    return JevPreset.model_validate(raw)


def _recency_score(timestamp: datetime) -> float:
    now = datetime.now(tz=UTC)
    value = timestamp if timestamp.tzinfo else timestamp.replace(tzinfo=UTC)
    age_days = max((now - value).total_seconds() / 86400, 0.0)
    return max(0.0, 1.0 - min(age_days, 90.0) / 90.0)


def _recommended_action(score: float, minimum: float) -> str:
    if score >= max(minimum * 1.5, minimum + 10):
        return "prioritize"
    if score >= minimum:
        return "review"
    return "archive"