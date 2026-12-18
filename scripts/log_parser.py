#!/usr/bin/env python3
"""Summarize common Apache/Nginx combined access logs using only Python's stdlib."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

# Combined Log Format: IP ident user [time] "request" status bytes "referer" "agent"
LOG_PATTERN = re.compile(
    r'^(?P<ip>\S+)\s+\S+\s+\S+\s+\[[^\]]+\]\s+'
    r'"(?P<request>[^"]*)"\s+(?P<status>\d{3})\s+(?P<bytes>\S+)'
)
IPV4_PATTERN = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")


def summarize(lines: list[str], top: int = 10, suspicious_threshold: int = 20) -> dict:
    requests = 0
    malformed = 0
    status_counts: Counter[str] = Counter()
    ip_counts: Counter[str] = Counter()
    error_ips: Counter[str] = Counter()

    for line in lines:
        match = LOG_PATTERN.match(line.strip())
        if not match:
            if line.strip():
                malformed += 1
            continue
        ip = match.group("ip")
        status = match.group("status")
        requests += 1
        status_counts[status] += 1
        ip_counts[ip] += 1
        if status.startswith(("4", "5")):
            error_ips[ip] += 1

    return {
        "parsed_requests": requests,
        "malformed_lines": malformed,
        "status_codes": dict(sorted(status_counts.items())),
        "client_errors_4xx": sum(n for code, n in status_counts.items() if code.startswith("4")),
        "server_errors_5xx": sum(n for code, n in status_counts.items() if code.startswith("5")),
        "top_clients": [{"ip": ip, "requests": count} for ip, count in ip_counts.most_common(top)],
        "error_clients": [
            {"ip": ip, "4xx_5xx": count, "review": count >= suspicious_threshold}
            for ip, count in error_ips.most_common(top)
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logfile", type=Path, help="Path to a combined-format access log, or - for stdin")
    parser.add_argument("--top", type=int, default=10, help="Number of clients to show (default: 10)")
    parser.add_argument("--suspicious-threshold", type=int, default=20,
                        help="Flag clients with at least this many 4xx/5xx responses")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args()

    if args.top < 1 or args.suspicious_threshold < 1:
        parser.error("--top and --suspicious-threshold must be positive integers")
    try:
        lines = sys.stdin if str(args.logfile) == "-" else args.logfile.open(encoding="utf-8", errors="replace")
        with lines if hasattr(lines, "__enter__") else _closing(lines):
            report = summarize(list(lines), args.top, args.suspicious_threshold)
    except OSError as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Parsed requests: {report['parsed_requests']}")
        print(f"Malformed lines: {report['malformed_lines']}")
        print(f"4xx responses: {report['client_errors_4xx']}")
        print(f"5xx responses: {report['server_errors_5xx']}")
        print("Status codes:", report["status_codes"])
        print("Top clients:")
        for row in report["top_clients"]:
            print(f"  {row['ip']}: {row['requests']} requests")
        print("Clients with 4xx/5xx responses:")
        for row in report["error_clients"]:
            flag = " REVIEW" if row["review"] else ""
            print(f"  {row['ip']}: {row['4xx_5xx']}{flag}")
    return 0


class _closing:
    """Context manager for stdin, which must not be closed by the parser."""
    def __init__(self, stream):
        self.stream = stream
    def __enter__(self):
        return self.stream
    def __exit__(self, *_):
        return False


if __name__ == "__main__":
    raise SystemExit(main())
