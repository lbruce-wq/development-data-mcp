import httpx

from development_data_mcp.adapters.unicef import UnicefSdmxAdapter


async def test_unicef_csv_normalization_and_multiplier() -> None:
    csv_body = """REF_AREA,INDICATOR,RESIDENCE,SEX,AGE,DATA_SOURCE,UNIT_MEASURE,UNIT_MULTIPLIER,SOURCE_LINK,TIME_PERIOD,OBS_VALUE,OBS_STATUS
UGA,DM_POP_TOT,_T,_T,_T,UN WPP,PS,3,https://population.un.org/wpp/,2025,51384.894,PRED
"""

    def handler(request: httpx.Request) -> httpx.Response:
        if "/dataflow/" in request.url.path:
            return httpx.Response(
                200,
                json={
                    "data": {
                        "dataStructures": [
                            {
                                "dataStructureComponents": {
                                    "dimensionList": {
                                        "dimensions": [
                                            {"id": "REF_AREA", "position": 1},
                                            {"id": "INDICATOR", "position": 2},
                                            {"id": "RESIDENCE", "position": 3},
                                            {"id": "SEX", "position": 4},
                                            {"id": "AGE", "position": 5},
                                        ]
                                    }
                                }
                            }
                        ]
                    }
                },
            )
        assert "UGA.DM_POP_TOT._T._T._T" in str(request.url)
        return httpx.Response(200, text=csv_body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await UnicefSdmxAdapter(client).get_observations(
            "DM/DM_POP_TOT", ["uga"], latest_only=True
        )

    observation = result.observations[0]
    assert observation.value == 51384.894
    assert observation.scale_factor == 1000
    assert observation.normalized_value == 51384894
    assert observation.estimate_type == "projected"
    assert observation.canonical_url == "https://population.un.org/wpp/"


async def test_unicef_search_uses_indicator_codelist() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": {
                    "codelists": [
                        {
                            "codes": [
                                {
                                    "id": "NT_ANT_HAZ_NE2",
                                    "name": "Height-for-age <-2 SD (stunting)",
                                    "description": "Percentage of under-fives with stunting",
                                    "parent": "NUTRITION",
                                }
                            ]
                        }
                    ]
                }
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        results = await UnicefSdmxAdapter(client).search_indicators("stunting")

    assert results[0].series_ref == "unicef:NUTRITION/NT_ANT_HAZ_NE2"
