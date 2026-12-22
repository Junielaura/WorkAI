"""Minimal in-process Prometheus metrics (no external dependency)."""

import time
from collections import Counter

_STARTED_AT = time.time()
_REQUESTS: Counter[tuple[str, str, int]] = Counter()


def observe(method: str, path: str, status_code: int) -> None:
    _REQUESTS[(method, path, status_code)] += 1


def render(version: str) -> str:
    lines = [
        "# HELP smartwork_app_info Application metadata.",
        "# TYPE smartwork_app_info gauge",
        f'smartwork_app_info{{version="{version}"}} 1',
        "# HELP smartwork_uptime_seconds Process uptime in seconds.",
        "# TYPE smartwork_uptime_seconds gauge",
        f"smartwork_uptime_seconds {time.time() - _STARTED_AT:.3f}",
        "# HELP smartwork_http_requests_total HTTP requests processed.",
        "# TYPE smartwork_http_requests_total counter",
    ]
    for (method, path, status_code), count in sorted(_REQUESTS.items()):
        safe_path = path.replace('"', '\\"')
        lines.append(
            'smartwork_http_requests_total'
            f'{{method="{method}",path="{safe_path}",status="{status_code}"}} {count}'
        )
    return "\n".join(lines) + "\n"
