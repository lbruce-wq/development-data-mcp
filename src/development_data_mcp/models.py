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


class IndicatorMetadata(BaseModel):
    series_ref: str
    source_id: str
    series_code: str
    name: str
    description: str | None = None
    unit: str | None = None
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
