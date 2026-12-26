# Static RhythmIQ player

Use Python 3 and psql from the repository root. Build a fresh staging directory
outside the checkout and outside the current web root. Use an account with
read access to the songs table. Keep the database and its backups separately.

```sh
set -o pipefail
psql -XqAt -v ON_ERROR_STOP=1 -d rhythmiq < archive/catalog.sql |
  python3 -IB archive/build.py /srv/rhythmiq/staging
```

Only the generated directory is public. The read-only query selects completed
songs and aggregate favorite counts. The builder rejects empty input, extra
fields, duplicate IDs, and media links outside the expected HTTPS CDN pattern.
It requires the existing common/stations.py, app/static/css/custom.css and
app/static/images/favicon.svg. It never downloads audio or artwork.

Verify the song, station and favorite totals before switching the site root.
The files keep the original media URLs, so playback depends on CDN availability.
The general catalog includes songs with no station. Shared song links start
with the selected track and include up to nine others. Favorites are a snapshot
of the all-time ranking. The JSON omits style and model fields. Time filters,
accounts, writes, generation and live queue endpoints are absent.

Example Caddy site directives after moving validated output into place:

```caddyfile
root * /srv/rhythmiq/current
encode gzip
header Content-Security-Policy "default-src 'none'; img-src 'self' https://*.suno.ai; media-src https://*.suno.ai; style-src 'self'; script-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
try_files {path}.html {path}
file_server
```

Check that GET requests for /, /stations/99.1FM, /favorites, /favorites.json
and a known /song/ID succeed, and that /queue, /login, /create_song and
unknown song IDs return 404. Do this against the isolated static site only.
The previous live queue can trigger generation.

Run offline tests with `python3 -IB archive/test_build.py` and check the optional
player enhancement with `node --check archive/player.js`.
