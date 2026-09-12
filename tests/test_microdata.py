from development_data_mcp.registry import search_microdata_catalogues


def test_microdata_search_returns_access_conditions() -> None:
    results = search_microdata_catalogues("child nutrition", country="Uganda")
    assert any(item["id"] == "dhs" for item in results)
    assert all(item["access_note"] for item in results)
    assert all(item["country_query_hint"] == "Uganda" for item in results)
