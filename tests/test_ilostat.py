import httpx

from development_data_mcp.adapters.ilostat import IlostatAdapter


async def test_ilostat_observations_preserve_dimensions() -> None:
    body = "ref_area,source,indicator,sex,classif1,time,obs_value,obs_status\nUGA,BA:1,UNE_DEAP_SEX_AGE_RT,SEX_T,AGE_YTHADULT_YGE25,2022,7.5,E\n"
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, text=body))
    ) as client:
        result = await IlostatAdapter(client).get_observations(
            "UNE_DEAP_SEX_AGE_RT", ["UGA"], 2022, 2022
        )
    row = result.observations[0]
    assert row.value == 7.5
    assert row.dimensions["sex"] == "SEX_T"
    assert row.status_flags == ["E"]
