"""Exercise the exporter without opening a database or fetching any media."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build


def track(song_id, station=None, count=0):
    return {
        "id": song_id,
        "name": f"Fixture {song_id}",
        "station": station,
        "favorite_count": count,
        "audio_url": f"https://cdn1.suno.ai/fixture-{song_id}.mp3",
        "image_url": f"https://cdn2.suno.ai/image_fixture-{song_id}.jpeg",
        "image_large_url": None,
    }


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "site"

    def test_catalog(self):
        rows = [track(3), track(2, "workout", 1), track(1, "relaxation", 5)]
        rows[0]["name"] = '<script>alert("test")</script> & café'
        rows[0]["image_url"] = None
        build.build(rows, self.root)
        home = (self.root / "index.html").read_text()
        self.assertIn('&lt;script&gt;alert(&quot;test&quot;)&lt;/script&gt; &amp; café', home)
        self.assertIn('<img class="cover-image" src="/favicon.svg"', home)
        self.assertNotIn("<script>alert", home)
        for path in ["player.css", "player.js", "favicon.svg"]:
            self.assertTrue((self.root / path).is_file())
        for song in rows:
            link = f'/song/{song["id"]}'
            self.assertIn(f'href="{link}"', home)
            page = (self.root / (link[1:] + ".html")).read_text()
            self.assertIn(f'<audio controls preload="none" src="{song["audio_url"]}"', page)
        for slug in ["99.1FM", "88.5FM", "104.3FM", "95.7FM"]:
            self.assertIn(f'href="/stations/{slug}"', home)
            self.assertTrue((self.root / "stations" / (slug + ".html")).is_file())
        workout = (self.root / "stations/99.1FM.html").read_text()
        self.assertIn('href="/song/2"', workout)
        self.assertNotIn('href="/song/1"', workout)
        self.assertNotIn('href="/song/3"', workout)
        favorites = json.loads((self.root / "favorites.json").read_text())
        self.assertEqual([song["id"] for song in favorites], [1, 2])
        self.assertEqual(set(favorites[0]), {
            "id", "name", "favorite_count", "audio_url", "image_url", "image_large_url"
        })
        self.assertNotIn('href="/song/3"', (self.root / "favorites.html").read_text())
        self.assertEqual(len([p for p in self.root.rglob("*") if p.is_file()]), 13)
        with self.assertRaises(FileExistsError):
            build.build(rows, self.root)

    def test_invalid_input_creates_no_files(self):
        for rows in [[], [track(1), track(1)], [dict(track(3), id="../3")],
                     [dict(track(3), lyrics="hidden")], [dict(track(3), user_id=1)],
                     [dict(track(3), audio_url=None)],
                     [dict(track(3), image_url="https://cdn1.suno.ai/x?token=example")],
                     [dict(track(3), audio_url="https://cdn1.suno.ai.example.org/file.mp3")],
                     [dict(track(3), image_large_url="javascript:evil()")]]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                build.build(rows, self.root)
            self.assertFalse(self.root.exists())


if __name__ == "__main__":
    unittest.main()
