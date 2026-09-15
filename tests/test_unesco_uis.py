import httpx

from development_data_mcp.adapters.unesco_uis import UnescoUisAdapter


async def test_uis_observations_are_normalized() -> None:
    def handler(r):
        if "definitions" in str(r.url):
            return httpx.Response(
                200,
                json=[
                    {
                        "indicatorCode": "10",
                        "name": "Entrance age",
                        "unit": "years",
                        "theme": "EDUCATION",
                    }
                ],
            )
        return httpx.Response(
            200,
            json={
                "records": [
                    {
                        "indicatorId": "10",
                        "geoUnit": "UGA",
                        "year": 2022,
                        "value": 6,
                        "magnitude": None,
                        "qualifier": "A",
                    }
                ]
            },
        )

    UnescoUisAdapter._definitions = None
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        result = await UnescoUisAdapter(c).get_observations("10", ["UGA"], 2022, 2022)
    assert result.observations[0].value == 6
    assert result.observations[0].status_flags == ["A"]
