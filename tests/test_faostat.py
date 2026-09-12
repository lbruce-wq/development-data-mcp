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
        assert request.url.params["area"] == "226"
        return httpx.Response(200, text=csv_body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = FaostatAdapter(StaticTokenProvider(), client)  # type: ignore[arg-type]
        result = await adapter.get_observations("QCL/56/5510", ["UGA"], 2023, 2023)

    observation = result.observations[0]
    assert observation.value == 2800000
    assert observation.geo_iso3 == "UGA"
    assert observation.unit == "t"
    assert observation.status_flags == ["A"]
