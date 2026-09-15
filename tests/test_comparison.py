import pytest

from development_data_mcp import server
from development_data_mcp.models import IndicatorMetadata, ObservationResult


@pytest.mark.asyncio
async def test_comparison_returns_partial_results(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_get_observations(series_ref: str, **kwargs) -> ObservationResult:
        if series_ref.startswith("unicef:"):
            raise RuntimeError("404 upstream series not found")
        return ObservationResult(
            metadata=IndicatorMetadata(
                series_ref=series_ref,
                source_id=series_ref.partition(":")[0],
                series_code=series_ref.partition(":")[2],
                name="Maternal mortality ratio",
                unit="per 100,000 live births",
                source_url="https://example.test",
            ),
            observations=[],
        )

    monkeypatch.setattr(server, "get_observations", fake_get_observations)
    result = await server.compare_observations(
        ["who_gho:MMR", "unicef:MMR", "unsd_sdg:MMR"], ["GHA"], 2022, 2022
    )
    assert len(result.series) == 2
    assert len(result.source_errors) == 1
    assert result.source_errors[0].error_code == "UPSTREAM_404"
    assert result.source_errors[0].series_ref == "unicef:MMR"
