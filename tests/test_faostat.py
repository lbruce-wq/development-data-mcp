import httpx

from development_data_mcp.adapters.faostat import FaostatAdapter


class StaticTokenProvider:
    async def get_token(self) -> str:
        return "test-token"


async def test_faostat_observations_are_normalized() -> None:
    csv_body = """Area Code,Area Code (ISO3),Area,Item Code,Item,Element Code,Element,Year,Unit,Value,Flag
226,UGA,Uganda,56,Maize (corn),5510,Production,2023,t,2800000,A
"""

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-token"
        if "definitions/domain/QCL/area" in str(request.url):
            return httpx.Response(
                200,
                json={"data": [{"Country Code": "226", "ISO3 Code": "UGA"}]},
            )
        if "definitions/domain/QCL/item" in str(request.url):
            return httpx.Response(200, json={"data": [{"Item Code": "56", "Item": "Maize"}]})
        if "definitions/domain/QCL/element" in str(request.url):
            return httpx.Response(
                200, json={"data": [{"Element Code": "5510", "Element": "Production", "Unit": "t"}]}
            )
        if "groupsanddomains" in str(request.url):
            return httpx.Response(
                200, json={"data": [{"domain_code": "QCL", "domain_name": "Crops"}]}
            )
        assert request.url.params["area"] == "226"
        assert request.url.params["element"] == "2510"
        return httpx.Response(200, text=csv_body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = FaostatAdapter(StaticTokenProvider(), client)  # type: ignore[arg-type]
        result = await adapter.get_observations("QCL/56/5510", ["UGA"], 2023, 2023)

    observation = result.observations[0]
    assert observation.value == 2800000
    assert observation.geo_iso3 == "UGA"
    assert observation.unit == "t"
    assert observation.status_flags == ["A"]


async def test_faostat_country_resolution_is_dynamic() -> None:
    csv_body = """Area Code,Area,Item Code,Item,Element Code,Element,Year,Unit,Value,Flag
106,Italy,15,Wheat,5510,Production,2022,t,6609520,A
"""

    def handler(request: httpx.Request) -> httpx.Response:
        if "definitions/domain/QCL/area" in str(request.url):
            return httpx.Response(
                200,
                json={"data": [{"Country Code": "106", "ISO3 Code": "ITA"}]},
            )
        if "definitions/domain/QCL/item" in str(request.url):
            return httpx.Response(200, json={"data": [{"Item Code": "15", "Item": "Wheat"}]})
        if "definitions/domain/QCL/element" in str(request.url):
            return httpx.Response(
                200, json={"data": [{"Element Code": "5510", "Element": "Production"}]}
            )
        if "groupsanddomains" in str(request.url):
            return httpx.Response(200, json={"data": [{"domain_code": "QCL"}]})
        return httpx.Response(200, text=csv_body)

    FaostatAdapter._definition_cache.clear()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await FaostatAdapter(StaticTokenProvider(), client).get_observations(
            "QCL/15/5510", ["ITA"], 2022, 2022
        )
    assert result.observations[0].geo_iso3 == "ITA"


async def test_faostat_dimension_search_exposes_ranking_evidence() -> None:
    adapter = FaostatAdapter(StaticTokenProvider())
    adapter._definition_cache[("QCL", "item")] = [
        {"Item Code": "15", "Item": "Wheat"},
        {"Item Code": "56", "Item": "Maize (corn)"},
    ]
    rows = await adapter.search_dimension("QCL", "item", "Maize (corn)")
    assert rows[0]["Item Code"] == "56"
    assert rows[0]["match_score"] >= 100
    assert "exact_value" in rows[0]["match_reason"]
