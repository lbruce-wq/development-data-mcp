from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, computed_field


class SourceDefinition(BaseModel):
    id: str
    name: str
    provider: str
    interface: str
    base_url: str
    documentation_url: str
    auth_type: Literal["none", "service_key", "user_key", "oauth"]
    access_notes: str
    topics: list[str] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    status: Literal["active", "planned", "experimental"] = "planned"
    index_health: Literal["live", "limited", "token_required", "not_applicable", "planned"] = (
        "planned"
    )
    observation_health: Literal[
        "live_tested", "available", "token_required", "not_applicable", "planned"
    ] = "planned"


class IndicatorMetadata(BaseModel):
    series_ref: str
    source_id: str
    series_code: str
    name: str
    description: str | None = None
    unit: str | None = None
    source_unit: str | None = None
    topics: list[str] = Field(default_factory=list)
    available_dimensions: list[str] = Field(default_factory=list)
    source_url: str
    source_note: str | None = None
    source_organization: str | None = None


class Observation(BaseModel):
    source_id: str
    dataset: str
    series_code: str
    series_name: str
    geo_code_source: str
    geo_iso3: str | None = None
    geo_name: str
    time_period: str
    frequency: str = "annual"
    value: float | int | None
    value_display: str | None = None
    lower_bound: float | None = None
    upper_bound: float | None = None
    unit: str | None = None
    scale_factor: float = 1
    dimensions: dict[str, str] = Field(default_factory=dict)
    estimate_type: Literal[
        "reported", "survey_estimate", "modelled", "projected", "derived", "unknown"
    ] = "unknown"
    status_flags: list[str] = Field(default_factory=list)
    source_updated_at: str | None = None
    retrieved_at: str = Field(
        default_factory=lambda: datetime.now(UTC).isoformat().replace("+00:00", "Z")
    )
    canonical_url: str
    citation: str
    original: dict[str, Any] | None = None

    @computed_field
    @property
    def normalized_value(self) -> float | int | None:
        """Numeric value after applying the provider's published multiplier."""
        if self.value is None:
            return None
        return self.value * self.scale_factor


class ObservationResult(BaseModel):
    metadata: IndicatorMetadata
    observations: list[Observation]
    warnings: list[str] = Field(default_factory=list)
    query: dict[str, Any] = Field(default_factory=dict)


class IndicatorSearchResult(IndicatorMetadata):
    match_score: float
    match_reason: list[str] = Field(default_factory=list)
    frequency: Literal["annual", "quarterly", "monthly", "other", "unknown"] = "unknown"
    retrievable: bool = True
    retrieval_health: Literal[
        "live_tested", "available", "token_required", "metadata_only", "unknown"
    ] = "available"


class SourceError(BaseModel):
    source_id: str
    series_ref: str | None = None
    error_code: str
    retryable: bool = False
    message: str
    suggested_action: str | None = None


class SourceListResponse(BaseModel):
    sources: list[SourceDefinition]
    total: int
    warnings: list[str] = Field(default_factory=list)


class SearchResponse(BaseModel):
    results: list[IndicatorSearchResult]
    total: int
    failed_sources: list[SourceError] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    cache_hit: bool = False
    cached_at: str | None = None


class ResolvedGeography(BaseModel):
    input: str
    iso3: str
    name: str


class UnresolvedGeography(BaseModel):
    input: str
    error_code: Literal["UNKNOWN_GEOGRAPHY"] = "UNKNOWN_GEOGRAPHY"
    message: str


class GeographyResolutionResponse(BaseModel):
    resolved: list[ResolvedGeography] = Field(default_factory=list)
    unresolved: list[UnresolvedGeography] = Field(default_factory=list)


class SourceSetupResponse(BaseModel):
    source: SourceDefinition
    server_configured: bool | None = None
    registration_url: str | None = None
    operator_environment_variables: list[str] = Field(default_factory=list)
    credential_policy: str | None = None


class ComparisonResult(BaseModel):
    series: list[ObservationResult]
    source_errors: list[SourceError] = Field(default_factory=list)
    comparability_warnings: list[str] = Field(default_factory=list)


class CataloguePage(BaseModel):
    items: list[dict[str, Any]]
    total: int
    cursor: int = 0
    next_cursor: int | None = None
