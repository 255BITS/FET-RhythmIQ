"""Exercise the real Quart routes with database access replaced by a fixture."""

import asyncio
from pathlib import Path
import sys
import os
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import main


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


if __name__ == "__main__":
    check_signing_configuration()
    asyncio.run(check())
