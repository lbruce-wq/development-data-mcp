from development_data_mcp.models import IndicatorMetadata
from development_data_mcp.relevance import rank_indicators


def indicator(code: str, name: str, description: str = "") -> IndicatorMetadata:
    return IndicatorMetadata(
        series_ref=f"test:{code}",
        source_id="test",
        series_code=code,
        name=name,
        description=description,
        source_url="https://example.test",
    )


def test_exact_concept_outranks_partial_description_hits() -> None:
    ranked = rank_indicators(
        [
            indicator("NY.GDP.PCAP", "GDP per capita", "Annual GDP growth context"),
            indicator("NY.GDP.GROWTH", "GDP growth (annual %)", "Economic growth"),
            indicator("SH.STA.STNT", "Child stunting", "GDP scenario metadata"),
        ],
        "GDP growth annual percent",
        10,
    )
    assert ranked[0].series_code == "NY.GDP.GROWTH"
    assert ranked[0].match_score > ranked[-1].match_score
    assert "exact_name" in ranked[0].match_reason


def test_acronym_alias_matches_expanded_query() -> None:
    ranked = rank_indicators(
        [
            indicator("NGDP", "GDP, current prices"),
            indicator("DEBT", "Gross public debt, percent of GDP"),
        ],
        "gross domestic product",
        10,
    )
    assert ranked[0].series_code == "NGDP"
    assert "alias:gdp" in ranked[0].match_reason


def test_unicef_target_series_is_penalized() -> None:
    ranked = rank_indicators(
        [
            indicator("TRGT_NT/STUNT", "National target for stunting"),
            indicator("NT_ANT_HAZ_NE2", "Stunting prevalence among children"),
        ],
        "stunting children",
        10,
    )
    assert ranked[0].series_code == "NT_ANT_HAZ_NE2"


def test_ilostat_frequency_is_exposed_in_ranked_results() -> None:
    item = IndicatorMetadata(
        series_ref="ilostat:UNE_DEAP_SEX_AGE_RT_Q",
        source_id="ilostat",
        series_code="UNE_DEAP_SEX_AGE_RT_Q",
        name="Unemployment rate",
        source_url="https://example.test",
    )
    ranked = rank_indicators([item], "unemployment", 10)
    assert ranked[0].frequency == "quarterly"
    assert "frequency:quarterly" in ranked[0].match_reason
