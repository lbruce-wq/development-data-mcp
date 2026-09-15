import httpx

from development_data_mcp.adapters.adb import AdbSdmxAdapter


async def test_adb_multiplier_is_preserved() -> None:
    csv = "DATAFLOW,FREQ,INDICATOR,ECONOMY_CODE,TIME_PERIOD,OBS_VALUE,UNIT,UNIT_MULT,OBS_STATUS\nADB:DF_NA(1.0),A,NGDP_XDC,PHI,2022,22028.2,PHP,9,A\n"

    def handler(r):
        if "indicators" in str(r.url):
            return httpx.Response(200, json=[{"code": "NGDP_XDC", "name": "GDP"}])
        return httpx.Response(200, text=csv)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        result = await AdbSdmxAdapter(c).get_observations(
            "DF_NA/A.NGDP_XDC.PHI", ["PHI"], 2022, 2022
        )
    assert result.observations[0].scale_factor == 1_000_000_000
