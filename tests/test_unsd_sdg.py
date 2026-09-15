import httpx

from development_data_mcp.adapters.unsd_sdg import UnsdSdgAdapter


async def test_unsd_sdg_normalizes_dimensions() -> None:
    payload = {
        "data": [
            {
                "series": "SI_POV_DAY1",
                "seriesDescription": "Poverty rate",
                "indicator": ["1.1.1"],
                "geoAreaCode": "800",
                "geoAreaName": "Uganda",
                "timePeriodStart": 2022,
                "value": "12.3",
                "attributes": {"Nature": "E", "Units": "PERCENT"},
                "dimensions": {"Sex": "BOTHSEX"},
            }
        ]
    }
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload))
    ) as c:
        result = await UnsdSdgAdapter(c).get_observations("SI_POV_DAY1", ["UGA"], 2022, 2022)
    row = result.observations[0]
    assert row.geo_iso3 == "UGA"
    assert row.value == 12.3
    assert row.dimensions["Sex"] == "BOTHSEX"
