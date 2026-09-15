import httpx

from development_data_mcp.adapters.oecd import OecdSdmxAdapter


async def test_oecd_sdmx_csv_is_normalized() -> None:
    csv = "REF_AREA,TIME_PERIOD,OBS_VALUE,OBS_STATUS,UNIT_MEASURE,UNIT_MULT,FREQ\nNZL,2023,4.2,A,PC,0,A\n"
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, text=csv))
    ) as c:
        result = await OecdSdmxAdapter(c).get_observations(
            "OECD.TEST,FLOW,1.0/.", ["NZL"], 2023, 2023
        )
    assert result.observations[0].value == 4.2
    assert result.observations[0].dimensions["FREQ"] == "A"
