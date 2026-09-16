import pytest

from development_data_mcp.models import IndicatorMetadata
from development_data_mcp.server import (
    mcp,
    normalize_metadata_unit,
    resolve_geographies,
    validate_observation_query,
)


def test_query_validation_normalizes_iso3_codes() -> None:
    assert validate_observation_query([" uga ", "ken"], 2000, 2025) == ["UGA", "KEN"]


@pytest.mark.parametrize(
    ("countries", "start", "end", "message"),
    [
        ([], 2000, 2020, "At least one"),
        (["UG"], 2000, 2020, "three-letter"),
        (["UGA", "uga"], 2000, 2020, "Duplicate"),
        (["UGA"], 2021, 2020, "later"),
        (["UGA"], 1700, 2020, "between"),
        (["UGA"], 1800, 2000, "span at most"),
    ],
)
def test_query_validation_rejects_unsafe_envelopes(
    countries: list[str], start: int, end: int, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        validate_observation_query(countries, start, end)


def test_metadata_unit_is_normalized_from_who_title() -> None:
    metadata = IndicatorMetadata(
        series_ref="who_gho:MMR",
        source_id="who_gho",
        series_code="MMR",
        name="Maternal mortality ratio (per 100 000 live births)",
        source_url="https://example.test",
    )
    assert normalize_metadata_unit(metadata).unit == "per 100,000 live births"


def test_geography_resolution_preserves_partial_success() -> None:
    result = resolve_geographies(["Ghana", "Atlantis", "KEN"])
    assert [item.iso3 for item in result.resolved] == ["GHA", "KEN"]
    assert result.unresolved[0].input == "Atlantis"
    assert result.unresolved[0].error_code == "UNKNOWN_GEOGRAPHY"


async def test_mcp_uses_compact_text_with_structured_output() -> None:
    result = await mcp.call_tool(
        "resolve_geographies", {"names_or_codes": ["Ghana", "Atlantis"]}
    )
    assert result.content[0].text.startswith("Resolved 1 geographies; 1 unresolved.\n\n{")
    assert '"iso3":"GHA"' in result.content[0].text
    assert '"input":"Atlantis"' in result.content[0].text
    assert result.structuredContent["resolved"][0]["iso3"] == "GHA"
