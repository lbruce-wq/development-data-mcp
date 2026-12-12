import pytest

from development_data_mcp import server
from development_data_mcp.adapters.unesco_uis import UnescoUisAdapter


async def test_staggered_country_years_and_ties(monkeypatch):
    adapter = UnescoUisAdapter()
    adapter._definitions = [{"indicatorCode": "X", "name": "Sample"}]

    async def data(path, params):
        iso = params["geoUnit"]
        years = [2020, 2023, 2023] if iso == "FJI" else [2022]
        return {"records": [{"geoUnit": iso, "year": y, "value": 2} for y in years]}

    monkeypatch.setattr(adapter, "_json", data)
    result = await adapter.get_observations("X", ["FJI", "TON"], latest_only=True)
    assert [(r.geo_iso3, r.time_period) for r in result.observations] == [
        ("FJI", "2023"),
        ("FJI", "2023"),
        ("TON", "2022"),
    ]


@pytest.mark.parametrize("source", ["world_bank", "faostat"])
async def test_reject_ambiguous_range(source):
    with pytest.raises(ValueError, match="both"):
        await server.get_observations(source + ":X", ["FJI"], start_year=2020)


async def test_population_dispatch(monkeypatch):
    monkeypatch.delenv("UN_POPULATION_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="UN_POPULATION_TOKEN"):
        await server.get_observations("un_population:1", ["FJI"])

    async def fake(self, path, params=None, protected=False):
        if path == "locations":
            return {"data": [{"id": 1, "iso3": "FJI"}]}
        if path == "indicators/1":
            return [{"id": 1, "name": "Sample"}]
        assert protected
        page = params["pageNumber"]
        return {
            "pages": 2,
            "data": [{"locationId": 1, "year": 2020 + page, "sex": str(page), "value": 10}],
        }

    monkeypatch.setenv("UN_POPULATION_TOKEN", "test")
    monkeypatch.setattr(server.UnPopulationAdapter, "_json", fake)
    result = await server.get_observations("un_population:1", ["FJI"], latest_only=True)
    assert len(result.observations) == 2


async def test_cache_expiry_and_eviction(monkeypatch):
    monkeypatch.setattr(server, "_search_cache", {})
    monkeypatch.setattr(server, "MAX_SEARCH_ENTRIES", 2)
    for term in ["first", "second", "third"]:
        await server.search_indicators(term, ["faostat"])
    assert len(server._search_cache) == 2
    monkeypatch.setattr(server, "SEARCH_CACHE_TTL_SECONDS", 0)
    await server.search_indicators("fourth", ["faostat"])
    assert len(server._search_cache) == 1
