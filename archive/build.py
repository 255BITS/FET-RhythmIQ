"""Compile catalog.sql output into a fresh static site. No database or network client."""

import argparse
from html import escape
import json
from pathlib import Path
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "common"))
from stations import STATIONS, frequency_to_slug

FIELDS = {"id", "name", "station", "audio_url", "image_url", "image_large_url", "favorite_count"}
CDN = re.compile(r"https://cdn[0-9]+\.suno\.ai/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_.-]+")
STATION_NAMES = {s["id"]: s["name"] for s in STATIONS}


def validate(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected completed songs from catalog.sql")
    ids = set()
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict) or row.keys() != FIELDS:
            raise ValueError(f"Unexpected fields in row {n}")
        if (type(row["id"]) is not int or row["id"] <= 0 or row["id"] in ids
                or not isinstance(row["name"], str) or type(row["favorite_count"]) is not int):
            raise ValueError(f"Invalid or duplicate song in row {n}")
        ids.add(row["id"])
        for field in ("audio_url", "image_url", "image_large_url"):
            url = row[field]
            if field != "audio_url" and url in (None, ""):
                continue
            if not isinstance(url, str) or not CDN.fullmatch(url) or ".." in url:
                raise ValueError(f"Unexpected {field} in row {n}")


def cover(song):
    return song["image_large_url"] or song["image_url"] or "/favicon.svg"


def track_link(song):
    return f'/song/{song["id"]}'


def title(song):
    return escape(song["name"].strip() or "Untitled")


def row_markup(song):
    station = escape(STATION_NAMES.get(song["station"], ""))
    return (f'<li><a href="{track_link(song)}" data-audio="{song["audio_url"]}" '
            f'data-cover="{cover(song)}">{title(song)}</a><small>{station}</small></li>')


def page(label, tracks):
    links = "".join(
        f'<a href="/stations/{frequency_to_slug(s["frequency"])}">{escape(s["frequency"])}</a>'
        for s in STATIONS
    )
    body = "<p>No tracks in this collection.</p>"
    if tracks:
        song = tracks[0]
        items = "\n".join(map(row_markup, tracks))
        body = f"""
<section class="now-playing">
  <div class="current-track-container">
    <img class="cover-image" src="{cover(song)}" alt="" width="80" height="80">
    <div class="track-info">
      <span class="label">Now playing</span>
      <a id="current" class="song-title" aria-live="polite" href="{track_link(song)}">{title(song)}</a>
    </div>
  </div>
  <audio controls preload="none" src="{song['audio_url']}" aria-label="Track player"></audio>
</section>
<div class="options" hidden>
  <button id="previous" type="button">Previous</button>
  <button id="next" type="button">Next</button>
  <input type="search" aria-label="Search this list" placeholder="Find a track">
</div>
<ol>{items}</ol>"""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{label} · RhythmIQ</title>
<link rel="icon" href="/favicon.svg">
<link rel="stylesheet" href="/player.css">
<script defer src="/player.js"></script>
</head>
<body>
<main class="retro-player-container">
<header class="player-header">
  <a class="logo-container retro-title" href="/"><img src="/favicon.svg" alt="" width="40" height="40">RhythmIQ</a>
  <nav aria-label="Collections"><a href="/">All tracks</a><a href="/favorites">Favorites</a>{links}</nav>
</header>
<h1>{label}</h1>
{body}
</main>
</body>
</html>
"""


def write_page(target, label, tracks):
    target.write_text(page(label, tracks), encoding="utf-8")


def build(rows, output):
    validate(rows)
    output.mkdir()  # Refuse existing directories to avoid serving stale or unrelated files.
    static = ROOT / "app/static"
    shutil.copyfile(static / "images/favicon.svg", output / "favicon.svg")
    shutil.copyfile(HERE / "player.js", output / "player.js")
    css = (static / "css/custom.css").read_text() + "\n" + (HERE / "player.css").read_text()
    (output / "player.css").write_text(css, encoding="utf-8")

    write_page(output / "index.html", "All tracks", rows)
    favorites = sorted((r for r in rows if r["favorite_count"] > 0),
                       key=lambda r: -r["favorite_count"])
    write_page(output / "favorites.html", "Favorites", favorites)
    public = [{k: row[k] for k in row if k != "station"} for row in favorites]
    (output / "favorites.json").write_text(json.dumps(public), encoding="utf-8")

    (output / "stations").mkdir()
    for station in STATIONS:
        tracks = [r for r in rows if r["station"] == station["id"]]
        slug = frequency_to_slug(station["frequency"])
        write_page(output / "stations" / (slug + ".html"), escape(station["name"]), tracks)

    (output / "song").mkdir()
    for i, song in enumerate(rows):
        # Short, bounded playlist on share links instead of copying the catalog N times.
        nearby = [rows[(i + j) % len(rows)] for j in range(min(10, len(rows)))]
        write_page(output / "song" / f"{song['id']}.html", title(song), nearby)

    print(f"Built {len(rows)} song pages, {len(favorites)} favorites, {len(STATIONS)} stations")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(json.load(sys.stdin), args.output)
