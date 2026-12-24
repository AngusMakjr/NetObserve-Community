# NetObserve Community Edition

A lightweight, open-source network availability toolkit for IT teams, students and small infrastructure operators. Built in Senegal by Makhary Fall, a telecommunications engineer.

**Status:** early-stage MVP (0.1.0); not a production monitoring platform yet.

## Features

- Monitor explicitly configured TCP endpoints and HTTP(S) services.
- Measure check duration and classify availability.
- Export a timestamped JSON report and a portable HTML dashboard.
- Run on Windows, Linux or macOS with Python 3.10+; no third-party Python dependencies.

Only monitor systems you own or have explicit permission to monitor. The tool does not discover or scan address ranges, collect credentials, exploit services, or remediate devices.

## Quick start

```bash
git clone https://github.com/AngusMakjr/NetObserve-Community.git
cd NetObserve-Community
python -m http.server 8000 --bind 127.0.0.1
```

Open a second terminal in the same directory:

```bash
python netobserve.py --config examples/local.json --output reports
python -m unittest discover -s tests -v
```

Open `reports/dashboard.html` in a browser. The example checks your own local test service; stop the HTTP server with Ctrl+C afterward.

For your own authorized endpoints, copy `examples/local.json` to `targets.local.json` and edit it. Each target has a unique name, a type (`tcp` or `http`) and either `host` + `port`, or `url`. Optional timeout is in seconds (0.1–30). HTTP checks do not follow redirects and verify HTTPS certificates. HTTP 200–399 is considered reachable; other status codes are reported as down. Latency includes connection and request time; it is not ICMP round-trip time.

The command exits 0 if all checks are up, 1 if any check is down, and 2 on invalid configuration or output errors. Generated reports overwrite the previous snapshot; archive them separately if needed. Keep real inventory and reports private.

## Roadmap

- SNMPv3 read-only polling with secure credential handling.
- Device inventory and historical measurements.
- Scheduled local monitoring and alerting.
- French documentation and accessibility improvements.

Contributions and bug reports are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE). This independent community project does not include proprietary NetObserve editions or non-public university infrastructure data.
