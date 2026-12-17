"""Provider capability discovery and dynamic MCP passthrough."""

from __future__ import annotations

from typing import Any

from omni_scraper.connectors.http import get_settings
from omni_scraper.connectors.public_sources.runner import Last30DaysRunner
from omni_scraper.connectors.remote_mcp import RemoteMCPClient
from omni_scraper.pipelines.jev_evaluator import JevEvaluator
from omni_scraper.pipelines.normalize import NormalizedDocument
from omni_scraper.pipelines.provider_registry import (
    ProviderRegistry,
    load_provider_registry,
)

REMOTE_PROVIDERS = {"brightdata", "apify", "scrapecreators"}


class ProviderGateway:
    """Resolve provider capabilities and call upstream tools without exposing every schema."""

    def __init__(self, registry: ProviderRegistry | None = None) -> None:
        self.registry = registry or load_provider_registry()

    def capabilities(self, provider_id: str | None = None) -> dict[str, Any]:
        return self.registry.manifest(provider_id)

    async def list_tools(self, provider_id: str) -> dict[str, Any]:
        provider = provider_id.strip().casefold()
        if provider in REMOTE_PROVIDERS:
            client = self._remote_client(provider)
            tools = await client.list_tools()
            return {"provider": provider, "transport": "remote-mcp", "tools": tools}
        if provider == "last30days":
            return {
                "provider": provider,
                "transport": "local-cli",
                "tools": [
                    {
                        "name": "research",
                        "description": "Run the vendored Last30Days research engine.",
                        "input_schema": {
                            "type": "object",
                            "properties": {
                                "topic": {"type": "string"},
                                "depth": {"type": "string", "enum": ["quick", "default", "deep"]},
                                "search": {"type": "string"},
                                "max_results": {"type": "integer"},
                                "include_sources": {"type": "array", "items": {"type": "string"}},
                                "exclude_sources": {"type": "array", "items": {"type": "string"}},
                                "save": {"type": "boolean"},
                                "store": {"type": "boolean"},
                                "mock": {"type": "boolean"},
                            },
                            "required": ["topic"],
                        },
                    },
                    {
                        "name": "preflight",
                        "description": "Report Last30Days permissions and reads without running research.",
                        "input_schema": {"type": "object", "properties": {}},
                    },
                ],
            }
        if provider in {"openrouter", "typesafe"}:
            return {
                "provider": provider,
                "transport": "rest",
                "tools": [
                    {
                        "name": "evaluate",
                        "description": "Evaluate one normalized document with Jev.",
                        "input_schema": {
                            "type": "object",
                            "properties": {
                                "document": {"type": "object"},
                                "preset": {"type": "string"},
                            },
                            "required": ["document"],
                        },
                    }
                ],
            }
        raise KeyError(f"Unsupported provider: {provider_id}")

    async def call_tool(
        self,
        provider_id: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        provider = provider_id.strip().casefold()
        args = arguments or {}
        if provider in REMOTE_PROVIDERS:
            result = await self._remote_client(provider).call_tool(tool_name, args)
            return {"provider": provider, "tool": tool_name, **result}
        if provider == "last30days":
            return await self._call_last30days(tool_name, args)
        if provider == "openrouter":
            return await self._call_openrouter(tool_name, args)
        if provider == "typesafe":
            if not get_settings().openrouter_api_key:
                raise RuntimeError(
                    "Direct TypeSafe support is not implemented; set OPENROUTER_API_KEY "
                    "and use provider='openrouter'."
                )
            return await self._call_openrouter(tool_name, args)
        raise KeyError(f"Unsupported provider: {provider_id}")

    def _remote_client(self, provider: str) -> RemoteMCPClient:
        settings = get_settings()
        if provider == "brightdata":
            if not settings.brightdata_mcp_url:
                raise RuntimeError("BRIGHTDATA_MCP_URL is not configured")
            return RemoteMCPClient(settings.brightdata_mcp_url, timeout=settings.http_timeout)
        if provider == "apify":
            if not settings.apify_api_token:
                raise RuntimeError("APIFY_API_TOKEN is not configured")
            return RemoteMCPClient(
                settings.apify_mcp_url,
                headers={"Authorization": f"Bearer {settings.apify_api_token}"},
                timeout=settings.http_timeout,
            )
        if provider == "scrapecreators":
            if not settings.scrapecreators_api_key:
                raise RuntimeError("SCRAPECREATORS_API_KEY is not configured")
            return RemoteMCPClient(
                settings.scrapecreators_mcp_url,
                headers={"x-api-key": settings.scrapecreators_api_key},
                timeout=settings.http_timeout,
            )
        raise KeyError(provider)

    async def _call_last30days(self, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        runner = Last30DaysRunner()
        if tool_name == "research":
            topic = str(args.get("topic") or args.get("query") or "").strip()
            if not topic:
                raise ValueError("last30days.research requires topic")
            report = await runner.run(
                topic,
                depth=str(args.get("depth", "quick")),
                search=args.get("search"),
                max_results=int(args.get("max_results", 50)),
                include_sources=args.get("include_sources"),
                exclude_sources=args.get("exclude_sources"),
                store=bool(args.get("store", False)),
                mock=bool(args.get("mock", False)),
            )
            if bool(args.get("save", False)):
                report["save_requested"] = True
            return {"provider": "last30days", "tool": "research", "report": report}
        if tool_name == "preflight":
            return {"provider": "last30days", "tool": "preflight", "preflight": await runner.preflight()}
        raise ValueError(f"Unsupported Last30Days tool: {tool_name}")

    async def _call_openrouter(self, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        if tool_name not in {"evaluate", "evaluate_jev", "run"}:
            raise ValueError(f"Unsupported OpenRouter/Jev tool: {tool_name}")
        document_payload = args.get("document") or args
        document = NormalizedDocument.model_validate(document_payload)
        evaluator = JevEvaluator(preset_name=str(args.get("preset", "market_opportunity_scanner")))
        result = await evaluator.evaluate(document)
        return {"provider": "openrouter", "tool": tool_name, "evaluation": result.model_dump(mode="json")}