import httpx

from development_data_mcp.adapters.unicef import UnicefSdmxAdapter


async def test_unicef_csv_normalization_and_multiplier() -> None:
    csv_body = """REF_AREA,INDICATOR,RESIDENCE,SEX,AGE,DATA_SOURCE,UNIT_MEASURE,UNIT_MULTIPLIER,SOURCE_LINK,TIME_PERIOD,OBS_VALUE,OBS_STATUS
UGA,DM_POP_TOT,_T,_T,_T,UN WPP,PS,3,https://population.un.org/wpp/,2025,51384.894,PRED
"""

    def handler(request: httpx.Request) -> httpx.Response:
        assert "UGA.DM_POP_TOT._T._T._T" in str(request.url)
        return httpx.Response(200, text=csv_body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await UnicefSdmxAdapter(client).get_observations(
            "DM/DM_POP_TOT", ["uga"], latest_only=True
        )

    observation = result.observations[0]
    assert observation.value == 51384.894
    assert observation.scale_factor == 1000
    assert observation.estimate_type == "projected"
    assert observation.canonical_url == "https://population.un.org/wpp/"
