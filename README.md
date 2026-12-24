# HitAtlas

Watch your website's visitors appear on a live world map. It tails your web server's access logs, finds each visitor's
city, and streams it to a browser. No external APIs, no database, no tracking scripts.

![HitAtlas live visitor map](docs/demo.gif)

**[Live demo](https://sharmadhiraj.github.io/hitatlas/)** (fake visitors, runs entirely in your browser)

## Why HitAtlas

Most visitor maps need a tracking script on every page, a hosted account, or a full analytics stack. HitAtlas needs
none of that: it reads the logs your server already writes, so it works for any site, sees every request, and your
visitors' data never leaves your machine.

## Quick start

Needs Python 3.10+.

```
git clone https://github.com/sharmadhiraj/hitatlas.git
cd hitatlas
pip install -r requirements.txt
python3 -m hitatlas
```

Open http://127.0.0.1:8765/. That is the whole setup:

- **Logs are found automatically** in the usual nginx, Apache and Caddy locations. Or pass them: `python3 -m hitatlas
  /var/log/nginx/access.log "/home/*/logs/nginx/access.log"` (globs are re-scanned, so new sites are picked up).
- **The IP location database is downloaded for you** on first run (free [DB-IP Lite](https://db-ip.com/db/lite.php),
  no account or key). Prefer MaxMind? Put `GeoLite2-City.mmdb` in the folder you run it from, or pass `--geoip path/to/file.mmdb`.
- **No logs handy?** Open http://127.0.0.1:8765/?demo to preview with fake visitors.

Reading logs in `/var/log` usually needs `sudo` or membership of the `adm` group.

## Options

| Flag             | Default       | What it does                                                    |
|------------------|---------------|-----------------------------------------------------------------|
| `logs...`        | auto-detect   | Log files or globs to follow                                    |
| `--host`         | `127.0.0.1`   | Address to listen on (use `0.0.0.0` to expose it directly)      |
| `--port`         | `8765`        | Port to listen on                                               |
| `--geoip`        | auto-download | Path to a `.mmdb` city database                                 |
| `--regex`        | built-in      | Custom line pattern with a named group `(?P<ip>...)`            |
| `--ignore-path`  | none          | Hide hits on a URL path, repeatable ([details](#hide-endpoints)) |
| `--show-ip`      | off           | Show full visitor IPs in the browser (hidden by default)        |

Nginx and Apache logs (common/combined) and Caddy JSON logs work out of the box. Visitor IPs are never sent to the
browser or written to any log unless you pass `--show-ip`. The browser only receives an anonymous per-run visitor id,
the city and the country.

## Hide endpoints

Health checks, uptime monitors and webhooks can flood the map with hits that are not visitors. Hide them by path:

```
python3 -m hitatlas --ignore-path /health --ignore-path "/api/internal/*"
```

- The whole path must match, so `/health` does not hide `/health/db`. `*` matches anything, including slashes.
- Query strings are ignored, matching is case-sensitive, and a path applies to every site being followed.
- Hidden hits are left out of the map, the stats and the feed. Your log files are not touched.
- With `--regex`, this works as long as the line still contains the quoted request (`"GET /path HTTP/1.1"`).

## Run as a service

```ini
# /etc/systemd/system/hitatlas.service
[Unit]
Description=HitAtlas
After=network.target

[Service]
WorkingDirectory=/path/to/hitatlas
ExecStart=/usr/bin/python3 -m hitatlas
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

```
sudo systemctl enable --now hitatlas
```

## Behind a reverse proxy

`proxy_buffering off` is required or the live stream will not arrive in real time. If you serve it on a sub-path, the
page connects to `events` relative to its own URL, so it just works.

```nginx
location / {
    proxy_pass http://127.0.0.1:8765;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_buffering off;
    proxy_read_timeout 24h;
}
```

## How it works

| Path                  | Role                                              |
|-----------------------|---------------------------------------------------|
| `hitatlas/cli.py`     | CLI, wires tailing, lookup and streaming together |
| `hitatlas/tailer.py`  | Follows log files and extracts public visitor IPs, skips ignored paths |
| `hitatlas/geo.py`     | IP to city lookup and the database download       |
| `hitatlas/sse.py`     | Static file server plus the `/events` live stream |
| `hitatlas/frontend/`  | Map, stats and feed (plain JS, no build step)     |
| `tests/`              | Unit tests                                        |

The live demo is just `hitatlas/frontend/` published by a GitHub Actions workflow to GitHub Pages. It switches to fake visitors
when there is no backend (any `github.io` host, `file://`, or `?demo`).

## Development

```
python3 tests/test_hitatlas.py
```

## Credits

IP geolocation by [DB-IP](https://db-ip.com) (CC BY 4.0) when the database is downloaded automatically. Map data from
[Natural Earth](https://www.naturalearthdata.com) via [world-atlas](https://github.com/topojson/world-atlas).

## License

MIT. Feedback and pull requests are welcome.
