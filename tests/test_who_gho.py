import httpx

from development_data_mcp.adapters.who_gho import WhoGhoAdapter


async def test_who_observations_preserve_uncertainty_and_dimensions() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/Indicator"):
            return httpx.Response(
                200,
                json={
                    "value": [
                        {
                            "IndicatorCode": "WHOSIS_000001",
                            "IndicatorName": "Life expectancy at birth (years)",
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "value": [
                    {
                        "IndicatorCode": "WHOSIS_000001",
                        "SpatialDim": "UGA",
                        "TimeDim": 2021,
                        "Dim1Type": "SEX",
                        "Dim1": "SEX_FMLE",
                        "Dim2Type": None,
                        "Dim2": None,
                        "Dim3Type": None,
                        "Dim3": None,
                        "Value": "64.3 [63.2-65.4]",
                        "NumericValue": 64.3,
                        "Low": 63.2,
                        "High": 65.4,
                        "Date": "2024-08-02T00:00:00Z",
                    }
                ]
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await WhoGhoAdapter(client).get_observations(
            "WHOSIS_000001", ["uga"], start_year=2021, end_year=2021
        )

    observation = result.observations[0]
    assert observation.value == 64.3
    assert observation.lower_bound == 63.2
    assert observation.upper_bound == 65.4
    assert observation.dimensions == {"SEX": "SEX_FMLE"}
    assert observation.geo_iso3 == "UGA"


async def test_who_search_returns_source_qualified_references() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "value": [
                    {
                        "IndicatorCode": "NUTSTUNTINGPREV",
                        "IndicatorName": "Stunting prevalence, model-based estimates",
                    }
                ]
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        results = await WhoGhoAdapter(client).search_indicators("stunting")

    assert results[0].series_ref == "who_gho:NUTSTUNTINGPREV"
