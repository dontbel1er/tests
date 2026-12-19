# -*- coding: utf-8 -*-
"""Минимальный синхронный клиент для тестов ASGI-приложения.

В проекте закреплены fastapi==0.104.1 (starlette 0.27) и httpx==0.28.1.
В этой связке starlette.testclient.TestClient не работает: httpx 0.28 убрал
аргумент ``app=`` из конструктора клиента. Чтобы не понижать версии,
зафиксированные в проекте, тесты ходят в приложение напрямую через
``httpx.ASGITransport``.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx


class ASGIClient:
    """Синхронная обёртка над httpx.AsyncClient с ASGI-транспортом.

    Поддерживает подмётку ``app.dependency_overrides`` и выполнение фоновых
    задач FastAPI так же, как это делает TestClient.
    """

    BASE_URL = "http://testserver"

    def __init__(self, app: Any) -> None:
        self._app = app
        self._transport = httpx.ASGITransport(app=app)

    def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """Выполнить запрос к приложению и вернуть ответ."""

        async def call() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=self._transport, base_url=self.BASE_URL
            ) as client:
                return await client.request(method, url, **kwargs)

        return asyncio.run(call())

    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("POST", url, **kwargs)

    def patch(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("PATCH", url, **kwargs)

    def delete(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("DELETE", url, **kwargs)
