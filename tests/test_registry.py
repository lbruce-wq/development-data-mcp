from development_data_mcp.registry import load_registry, search_seed_indicators


def test_registry_loads_active_world_bank_source() -> None:
    sources, indicators = load_registry()
    world_bank = next(source for source in sources if source.id == "world_bank")
    assert world_bank.auth_type == "none"
    assert world_bank.status == "active"
    assert indicators


def test_indicator_search_finds_stunting() -> None:
    results = search_seed_indicators("child stunting")
    assert results
    assert results[0].series_code == "SH.STA.STNT.ZS"


def test_indicator_search_respects_source_filter() -> None:
    results = search_seed_indicators("population", source_ids=["unicef"])
    assert len(results) == 1
    assert results[0].series_ref == "unicef:DM/DM_POP_TOT"
