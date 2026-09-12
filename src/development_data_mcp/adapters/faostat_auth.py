from __future__ import annotations

import os
import time
from dataclasses import dataclass

import httpx


@dataclass
class CachedToken:
    access_token: str
    expires_at: float


class FaostatTokenProvider:
    """Acquire and cache a FAOSTAT bearer token only when it is needed."""

    base_url = "https://faostatservices.fao.org/api/v1"

    def __init__(
        self,
        username: str | None = None,
        password: str | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.username = username or os.getenv("FAOSTAT_USER")
        self.password = password or os.getenv("FAOSTAT_PASSWORD")
        self._client = client
        self._cached: CachedToken | None = None

    @property
    def configured(self) -> bool:
        return bool(self.username and self.password)

    async def get_token(self) -> str:
        now = time.time()
        if self._cached and self._cached.expires_at > now + 60:
            return self._cached.access_token
        if not self.configured:
            raise RuntimeError(
                "FAOSTAT is not configured on this server. Set FAOSTAT_USER and "
                "FAOSTAT_PASSWORD after registering at https://www.fao.org/faostat/."
            )
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=30)
        try:
            response = await client.post(
                f"{self.base_url}/auth/login",
                data={"username": self.username, "password": self.password},
            )
            response.raise_for_status()
            result = response.json().get("AuthenticationResult", {})
            token = result.get("AccessToken")
            if not token:
                raise RuntimeError("FAOSTAT authentication returned no access token.")
            # Cognito-style responses commonly provide ExpiresIn. Use a conservative
            # one-hour default and refresh with a one-minute safety margin.
            lifetime = int(result.get("ExpiresIn") or 3600)
            self._cached = CachedToken(token, now + lifetime)
            return token
        finally:
            if owns_client:
                await client.aclose()
