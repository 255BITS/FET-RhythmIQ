"""Exercise the real Quart routes with database access replaced by a fixture."""

import asyncio
import logging
from pathlib import Path
import sys
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import main
import models
import pg_simple_auth.auth as auth
import sentry_sdk
from error_tracking import init_error_tracking


def check_error_tracking():
    """Logged errors are reported, and passwords in local variables are not."""
    events = []

    class Transport(sentry_sdk.Transport):
        def capture_envelope(self, envelope):
            if envelope.get_event():
                events.append(envelope.get_event())

    def fail(password):
        raise RuntimeError("offline failure")

    init_error_tracking("https://public@example.invalid/1", transport=Transport())
    try:
        fail("a real password")
    except RuntimeError:
        logging.exception("Request failed")
        logging.error("Provider answered 500")
    finally:
        sentry_sdk.init()
    assert len(events) == 2, events
    # Without an exception there is no stack, so no local variables are sent.
    assert "threads" not in events[1], events[1]
    frame = events[0]["exception"]["values"][0]["stacktrace"]["frames"][-1]
    assert frame["function"] == "fail", frame
    # The SDK stores the repr of each local variable, hence the inner quotes.
    assert frame["vars"] == {"password": "'[Filtered]'"}, frame


def check_signing_configuration():
    case = unittest.TestCase()
    for value in (None, " ", "a" * 31):
        with patch.dict(os.environ, {}, clear=True):
            if value is not None:
                os.environ["APP_SECRET"] = value
            with case.assertRaisesRegex(RuntimeError, "Configure APP_SECRET"):
                main.load_app_secret("production")
    key = "é" * 16
    with patch.dict(os.environ, {"APP_SECRET": key}):
        assert main.load_app_secret("production") == key
    with patch.dict(os.environ, {}, clear=True):
        assert main.load_app_secret("test")


async def check():
    client = main.app.test_client()
    for route in ["/login", "/signup"]:
        response = await client.get(route)
        assert response.status_code == 200, (route, response.status_code)
    song = main.Song(id=1, name="Offline song", status="complete",
                     audio_url="https://example.com/audio.mp3")
    with patch.object(main.Song, "last_complete", new=AsyncMock(return_value=song)):
        response = await client.get("/")
        assert response.status_code == 200, response.status_code
        assert b"Offline song" in await response.get_data()


def database(**methods):
    """A stand-in asyncpg pool whose connection has the given async methods."""
    connection = SimpleNamespace(**{k: AsyncMock(**v) for k, v in methods.items()})
    pool = MagicMock()
    pool.acquire.return_value.__aenter__ = AsyncMock(return_value=connection)
    pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)
    return pool


async def check_queue_song_id():
    client = main.app.test_client()
    # asyncpg refuses to encode an id that does not fit the integer column.
    def fetchrow(_query, song_id):
        if not -2**31 <= song_id < 2**31:
            raise models.asyncpg.DataError("value out of int32 range")

    with patch.object(models, "pool", database(fetchrow={"side_effect": fetchrow})):
        for path, status in (
            ("/queue", 400), ("/queue?currentSongId=", 400),
            ("/queue?currentSongId=undefined", 400), ("/queue?currentSongId=1", 404),
            ("/queue?currentSongId=2147483648", 404), ("/song/2147483648", 404),
        ):
            response = await client.get(path)
            assert response.status_code == status, (path, response.status_code)


async def check_queue_generation():
    """Songs are started only if the agent can finish them and nobody else has begun."""
    client = main.app.test_client()
    song = main.Song(id=1, name="Offline song", status="complete")
    started = main.Song(id=2, name="Started elsewhere", status="generating")
    reply = main.httpx.Response
    for answer, queues, creates in (
        ({"return_value": reply(200, json={"available": False})}, [[]], 0),
        ({"return_value": reply(200, json={"available": True})}, [[], []], 2),
        ({"return_value": reply(200, json={"available": True})}, [[], [started]], 0),
        # An agent that cannot answer must not hide the failure of the attempt.
        ({"return_value": reply(404, json={"error": "not found"})}, [[], []], 2),
        ({"side_effect": main.httpx.ConnectError("down")}, [[], []], 2),
    ):
        with patch.object(main.Song, "get", new=AsyncMock(return_value=song)), \
                patch.object(main.Song, "get_songs_after", new=AsyncMock(side_effect=queues)), \
                patch.object(main.Song, "create", new=AsyncMock(return_value=song)) as create, \
                patch.object(main, "generate_song_with_agent", new=AsyncMock()) as generate, \
                patch.object(main.httpx.AsyncClient, "get", new=AsyncMock(**answer)):
            response = await client.get("/queue?currentSongId=1")
        assert response.status_code == 200, (answer, response.status_code)
        assert create.await_count == creates, (answer, create.await_count)
        assert generate.call_count == creates // 2, (answer, generate.call_count)


async def check_credentials():
    """Incomplete or weak credentials get a message, and never reach an INSERT."""
    client = main.app.test_client()
    missing = b"Enter an email and a password"
    email = "someone@example.com"
    account = {"id": 1, "email": email, "password_hash": "unused", "verified": True,
               "failed_login_attempts": 0, "last_failed_login": None}
    for route, form, user, message in (
        ("/signup", {}, None, missing),
        ("/signup", {"email": email}, None, missing),
        ("/signup", {"password": "long enough"}, None, missing),
        ("/signup", {"email": email, "password": "short"}, None, b"strength requirements"),
        ("/signup", {"email": email, "password": "long enough"}, account, b"already exists"),
        ("/login", {}, None, missing),
        ("/login", {"email": email}, account, missing),
        ("/login", {"password": "long enough"}, None, missing),
    ):
        for headers in ({}, {"HX-Request": "true"}):
            pool = database(fetchrow={"return_value": user}, fetchval={}, execute={})
            config = main.pg_simple_auth.AuthConfig(password_min_length=6)
            with patch.object(auth, "db_pool", pool), \
                    patch.object(auth, "table_name", "public.user"), \
                    patch.object(auth, "config", config):
                response = await client.post(route, form=form, headers=headers)
            body = await response.get_data()
            assert response.status_code == 200, (route, form, response.status_code)
            assert message in body, (route, form, headers, body)
            connection = pool.acquire.return_value.__aenter__.return_value
            connection.fetchval.assert_not_awaited()
            connection.execute.assert_not_awaited()


if __name__ == "__main__":
    check_error_tracking()
    check_signing_configuration()
    asyncio.run(check())
    asyncio.run(check_queue_song_id())
    asyncio.run(check_queue_generation())
    asyncio.run(check_credentials())
