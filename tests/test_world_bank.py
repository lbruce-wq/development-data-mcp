import httpx
import pytest

from development_data_mcp.adapters.world_bank import WorldBankIndicatorsAdapter


@pytest.mark.asyncio
async def test_world_bank_observations_are_normalized() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "/indicator/SP.POP.TOTL" in str(request.url) and "/country/" not in str(request.url):
            return httpx.Response(
                200,
                json=[
                    {"page": 1},
                    [
                        {
                            "id": "SP.POP.TOTL",
                            "name": "Population, total",
                            "unit": "people",
                            "sourceNote": "Total population.",
                            "sourceOrganization": "World Bank",
                        }
                    ],
                ],
            )
        return httpx.Response(
            200,
            json=[
                {"page": 1},
                [
                    {
                        "indicator": {"id": "SP.POP.TOTL", "value": "Population, total"},
                        "country": {"id": "UG", "value": "Uganda"},
                        "countryiso3code": "UGA",
                        "date": "2023",
                        "value": 48582334,
                        "unit": "",
                        "obs_status": "",
                        "decimal": 0,
                    }
                ],
            ],
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        result = await WorldBankIndicatorsAdapter(client).get_observations(
            "SP.POP.TOTL", ["UGA"], start_year=2023, end_year=2023
        )

    assert result.metadata.series_ref == "world_bank:SP.POP.TOTL"
    assert len(result.observations) == 1
    observation = result.observations[0]
    assert observation.geo_iso3 == "UGA"
    assert observation.value == 48582334
    assert "World Bank" in observation.citation


@pytest.mark.asyncio
async def test_gateway_failure_retries_complete_histories_by_country():
    def handler(request):
        if "/country/" not in request.url.path:
            return httpx.Response(200, json=[{}, [{"id": "X", "name": "Example"}]])
        if request.url.params["per_page"] == "20000":
            return httpx.Response(502)
        country = request.url.path.split("/country/")[1].split("/")[0]
        years = [2024, 2023, 2022] if country == "FJI" else [2022, 2021]
        rows = [{"countryiso3code": country, "date": str(y), "value": y} for y in years]
        return httpx.Response(200, json=[{"pages": 1, "total": len(rows)}, rows])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await WorldBankIndicatorsAdapter(client).get_observations(
            "X", ["FJI", "TON"], 2022, 2023, latest_only=True
        )
    assert [(r.geo_iso3, r.time_period) for r in result.observations] == [
        ("FJI", "2023"),
        ("TON", "2022"),
    ]
    assert "individual" in result.warnings[0]
