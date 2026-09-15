from __future__ import annotations

import re

from .models import IndicatorMetadata, IndicatorSearchResult

ALIASES = {
    "cpi": ["consumer price index", "inflation"],
    "gdp": ["gross domestic product"],
    "mmr": ["maternal mortality ratio", "maternal mortality"],
    "wash": ["water sanitation hygiene", "drinking water sanitation hygiene"],
    "unemployment": ["unemployment rate", "unemployed"],
}


def normalize(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold().replace("%", " percent ")))


def _query_phrases(query: str) -> tuple[str, list[str], list[str]]:
    phrase = normalize(query)
    original = phrase.split()
    expanded = list(original)
    for token in original:
        for alias in ALIASES.get(token, []):
            expanded.extend(normalize(alias).split())
    for acronym, aliases in ALIASES.items():
        if any(normalize(alias) in phrase for alias in aliases):
            expanded.append(acronym)
    return phrase, original, list(dict.fromkeys(expanded))


def rank_indicator(item: IndicatorMetadata, query: str) -> IndicatorSearchResult | None:
    phrase, original, expanded = _query_phrases(query)
    name = normalize(item.name)
    description = normalize(item.description or "")
    topics = normalize(" ".join(item.topics))
    code = normalize(item.series_code)
    reasons: list[str] = []
    score = 0.0

    if phrase and phrase == name:
        score += 140
        reasons.append("exact_name")
    elif phrase and name.startswith(phrase):
        score += 110
        reasons.append("name_starts_with_phrase")
    elif phrase and phrase in name:
        score += 90
        reasons.append("phrase_in_name")
    if phrase and phrase == code:
        score += 150
        reasons.append("exact_code")
    elif phrase and phrase in code:
        score += 70
        reasons.append("code_match")
    for acronym, aliases in ALIASES.items():
        if any(normalize(alias) == phrase for alias in aliases) and (
            acronym in name.split() or acronym in code.split()
        ):
            score += 120
            reasons.append(f"alias:{acronym}")
            if name.startswith(acronym):
                score += 60
                reasons.append(f"name_starts_with_alias:{acronym}")

    name_hits = sum(token in name for token in expanded)
    description_hits = sum(token in description for token in expanded)
    topic_hits = sum(token in topics for token in expanded)
    score += name_hits * 14 + description_hits * 4 + topic_hits * 3
    if name_hits:
        reasons.append(f"name_terms:{name_hits}")
    if description_hits:
        reasons.append(f"description_terms:{description_hits}")
    if topic_hits:
        reasons.append(f"topic_terms:{topic_hits}")

    combined = f"{name} {description} {topics} {code}"
    alias_covers_query = any(
        acronym in combined.split() and any(normalize(alias) in phrase for alias in aliases)
        for acronym, aliases in ALIASES.items()
    )
    missing = [] if alias_covers_query else [token for token in original if token not in combined]
    if missing:
        score -= 18 * len(missing)
        reasons.append("missing:" + ",".join(missing))
    if score <= 0:
        return None
    if re.match(r"^\d", item.series_code):
        score -= 25
        reasons.append("legacy_code_penalty")
    if item.series_code.startswith("TRGT_"):
        score -= 80
        reasons.append("target_series_penalty")
    frequency = "unknown"
    if item.source_id == "ilostat":
        suffix = item.series_code.rsplit("_", 1)[-1].upper()
        frequency = {"A": "annual", "Q": "quarterly", "M": "monthly"}.get(suffix, "other")
        reasons.append(f"frequency:{frequency}")
    return IndicatorSearchResult(
        **item.model_dump(),
        match_score=round(score, 2),
        match_reason=reasons,
        frequency=frequency,
    )


def rank_indicators(
    items: list[IndicatorMetadata], query: str, limit: int
) -> list[IndicatorSearchResult]:
    unique = {item.series_ref: item for item in items}
    ranked = [result for item in unique.values() if (result := rank_indicator(item, query))]
    ranked.sort(key=lambda item: (-item.match_score, item.name.casefold()))
    return ranked[: max(1, min(limit, 50))]
