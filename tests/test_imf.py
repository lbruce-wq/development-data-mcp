import httpx

from development_data_mcp.adapters.imf import ImfDataMapperAdapter


async def test_imf_observations_are_normalized() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/indicators"):
            return httpx.Response(
                200,
                json={"indicators": {"NGDP_RPCH": {"label": "Real GDP growth", "unit": "percent"}}},
            )
        return httpx.Response(200, json={"values": {"NGDP_RPCH": {"UGA": {"2022": 4.6}}}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await ImfDataMapperAdapter(client).get_observations(
            "NGDP_RPCH", ["UGA"], 2022, 2022
        )
    assert result.observations[0].value == 4.6
    assert result.observations[0].geo_iso3 == "UGA"
