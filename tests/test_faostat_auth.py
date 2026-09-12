import httpx

from development_data_mcp.adapters.faostat_auth import FaostatTokenProvider


async def test_faostat_token_is_acquired_once_and_cached() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.url.path.endswith("/auth/login")
        return httpx.Response(
            200,
            json={"AuthenticationResult": {"AccessToken": "test-token", "ExpiresIn": 3600}},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = FaostatTokenProvider("user", "password", client)
        assert await provider.get_token() == "test-token"
        assert await provider.get_token() == "test-token"

    assert calls == 1


async def test_faostat_missing_credentials_gives_setup_instructions() -> None:
    provider = FaostatTokenProvider(username=None, password=None)
    provider.username = None
    provider.password = None
    try:
        await provider.get_token()
    except RuntimeError as error:
        assert "FAOSTAT_USER" in str(error)
    else:
        raise AssertionError("Expected missing credentials to fail clearly")
