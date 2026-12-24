"""NetObserve Community Edition - authorized endpoint availability checks."""
import argparse
import html
import http.client
import json
import socket
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

VERSION = "0.1.0"


def load_targets(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("targets"), list):
        raise ValueError("Configuration must contain a targets list")
    if not 1 <= len(data["targets"]) <= 100:
        raise ValueError("Configure 1 to 100 explicit targets")
    seen = set()
    for target in data["targets"]:
        if not isinstance(target, dict):
            raise ValueError("Each target must be an object")
        name = target.get("name")
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ValueError("Target names must be nonempty and unique")
        seen.add(name)
        timeout = target.get("timeout", 3)
        if type(timeout) not in (int, float) or not 0.1 <= timeout <= 30:
            raise ValueError(f"{name}: timeout must be 0.1–30 seconds")
        if target.get("type") == "tcp":
            host, port = target.get("host"), target.get("port")
            if not isinstance(host, str) or not host.strip() or "/" in host:
                raise ValueError(f"{name}: specify one host, not an address range")
            if type(port) is not int or not 1 <= port <= 65535:
                raise ValueError(f"{name}: invalid port")
        elif target.get("type") == "http":
            raw = target.get("url")
            if not isinstance(raw, str):
                raise ValueError(f"{name}: URL required")
            url = urlsplit(raw)
            if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password:
                raise ValueError(f"{name}: use HTTP(S) without embedded credentials")
            if url.fragment or (url.port is not None and not 1 <= url.port <= 65535):
                raise ValueError(f"{name}: invalid URL")
        else:
            raise ValueError(f"{name}: type must be tcp or http")
    return data["targets"]


def check(target):
    start = time.monotonic()
    status, detail = "down", ""
    timeout = target.get("timeout", 3)
    try:
        if target["type"] == "tcp":
            with socket.create_connection((target["host"], target["port"]), timeout):
                status, detail = "up", "TCP connected"
        else:
            url = urlsplit(target["url"])
            cls = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
            connection = cls(url.hostname, url.port, timeout=timeout)
            try:
                path = url.path or "/"
                if url.query:
                    path += "?" + url.query
                connection.request("GET", path, headers={"User-Agent": "NetObserve-Community/0.1"})
                response = connection.getresponse()
                status = "up" if 200 <= response.status < 400 else "down"
                detail = f"HTTP {response.status}"
            finally:
                connection.close()
    except (OSError, ValueError, http.client.HTTPException) as exc:
        detail = type(exc).__name__
    return {"name": target["name"], "type": target["type"], "status": status,
            "duration_ms": round((time.monotonic() - start) * 1000, 1), "detail": detail}


def dashboard(report):
    esc = lambda value: html.escape(str(value), quote=True)
    rows = "".join(
        f'<tr><td>{esc(r["name"])}</td><td>{esc(r["type"].upper())}</td>'
        f'<td><span class="{esc(r["status"])}">{esc(r["status"].upper())}</span></td>'
        f'<td>{esc(r["duration_ms"])} ms</td><td>{esc(r["detail"])}</td></tr>'
        for r in report["results"]
    )
    up = sum(r["status"] == "up" for r in report["results"])
    total = len(report["results"])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NetObserve | Availability report</title><style>
*{{box-sizing:border-box}}body{{font:16px system-ui,sans-serif;color:#e2e8f0;background:#0f172a;margin:0;padding:40px}}
main{{max-width:1100px;margin:auto}}small{{color:#94a3b8}}h1{{font-size:32px;margin-bottom:4px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:16px;margin:32px 0}}
.card,table{{background:#182334;border:1px solid #334155;border-radius:12px;padding:18px}}
b{{display:block;font-size:34px;margin-top:8px}}table{{border-collapse:separate;border-spacing:0;width:100%;text-align:left}}
th,td{{padding:14px;border-bottom:1px solid #334155}}tr:last-child td{{border:0}}
.up,.down{{font-weight:600;padding:5px 10px;border-radius:20px}}.up{{background:#064e3b;color:#a7f3d0}}.down{{background:#7f1d1d;color:#fecaca}}
.scroll{{overflow:auto}}@media(max-width:600px){{body{{padding:16px}}}}
</style></head><body><main><small>NETOBSERVE COMMUNITY · {esc(report["timestamp"])}</small>
<h1>Infrastructure availability</h1><p>Latest snapshot of explicitly configured endpoints.</p>
<section class="grid"><div class="card">Targets<b>{total}</b></div><div class="card">Up<b>{up}</b></div>
<div class="card">Down<b>{total-up}</b></div></section><div class="scroll"><table>
<thead><tr><th>Target</th><th>Protocol</th><th>Status</th><th>Duration</th><th>Result</th></tr></thead>
<tbody>{rows}</tbody></table></div><p><small>Check duration is not ICMP latency. Snapshot only.</small></p></main></body></html>"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, help="JSON configuration path")
    parser.add_argument("--output", default="reports", help="Private report directory")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args(argv)
    try:
        targets = load_targets(args.config)
        report = {"version": VERSION, "timestamp": datetime.now(timezone.utc).isoformat(),
                  "results": [check(target) for target in targets]}
        output = Path(args.output)
        output.mkdir(parents=True, exist_ok=True)
        (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        (output / "dashboard.html").write_text(dashboard(report), encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    for result in report["results"]:
        print(f'{result["status"].upper():4} {result["name"]}: {result["detail"]} ({result["duration_ms"]} ms)')
    print(f"Reports saved to {output}")
    return int(any(r["status"] != "up" for r in report["results"]))


if __name__ == "__main__":
    raise SystemExit(main())
