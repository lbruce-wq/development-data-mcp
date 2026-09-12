from __future__ import annotations

import json
from functools import lru_cache
from importlib.resources import files

from .models import IndicatorMetadata, SourceDefinition


@lru_cache(maxsize=1)
def load_registry() -> tuple[list[SourceDefinition], list[IndicatorMetadata]]:
    registry_path = files("development_data_mcp.data").joinpath("sources.json")
    payload = json.loads(registry_path.read_text(encoding="utf-8"))
    sources = [SourceDefinition.model_validate(item) for item in payload["sources"]]
    indicators = [IndicatorMetadata.model_validate(item) for item in payload["seed_indicators"]]
    return sources, indicators


def source_by_id(source_id: str) -> SourceDefinition:
    sources, _ = load_registry()
    for source in sources:
        if source.id == source_id:
            return source
    raise KeyError(f"Unknown source: {source_id}")


def indicator_by_ref(series_ref: str) -> IndicatorMetadata:
    _, indicators = load_registry()
    for indicator in indicators:
        if indicator.series_ref == series_ref:
            return indicator
    raise KeyError(f"Unknown series reference: {series_ref}")


def search_seed_indicators(
    query: str, source_ids: list[str] | None = None, limit: int = 10
) -> list[IndicatorMetadata]:
    _, indicators = load_registry()
    terms = [term.casefold() for term in query.split() if term.strip()]

    def score(indicator: IndicatorMetadata) -> tuple[int, str]:
        text = " ".join(
            [indicator.name, indicator.description or "", " ".join(indicator.topics)]
        ).casefold()
        return sum(1 for term in terms if term in text), indicator.name

    candidates = [
        item for item in indicators if not source_ids or item.source_id in set(source_ids)
    ]
    ranked = sorted(candidates, key=lambda item: (-score(item)[0], score(item)[1]))
    return [item for item in ranked if score(item)[0] > 0][: max(1, min(limit, 50))]

