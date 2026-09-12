import pytest

from development_data_mcp.server import validate_observation_query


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
    ],
)
def test_query_validation_rejects_unsafe_envelopes(
    countries: list[str], start: int, end: int, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        validate_observation_query(countries, start, end)
