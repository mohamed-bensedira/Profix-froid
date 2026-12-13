#!/usr/bin/env python3
"""Test de charge simple de l'API ProFix Froid.

Ouvre une session, puis envoie des requêtes de lecture en parallèle et mesure
la latence et le taux d'erreur. Aucune dépendance externe.

Exemple :
    python scripts/loadtest.py --base-url http://127.0.0.1:8000 \
        --email admin@profix.dz --password 'mot-de-passe' --workers 10 --seconds 20
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import statistics
import threading
import time
import urllib.error
import urllib.request

PATHS = ["/api/v1/dashboard/summary", "/api/v1/customers?page=1&page_size=20", "/api/v1/interventions?page=1&page_size=20", "/api/v1/invoices?page=1&page_size=20"]

latencies: list[float] = []
statuses: dict[int, int] = {}
lock = threading.Lock()
stop = threading.Event()


def login(base_url: str, email: str, password: str, opener: urllib.request.OpenerDirector) -> None:
    body = json.dumps({"email": email, "password": password}).encode()
    request = urllib.request.Request(f"{base_url}/api/v1/auth/login", data=body, method="POST", headers={"Content-Type": "application/json", "Origin": base_url})
    opener.open(request, timeout=15).read()


def worker(base_url: str, opener: urllib.request.OpenerDirector, counter: list[int]) -> None:
    while not stop.is_set():
        path = PATHS[counter[0] % len(PATHS)]
        counter[0] += 1
        started = time.perf_counter()
        code = 0
        try:
            with opener.open(f"{base_url}{path}", timeout=15) as response:
                response.read()
                code = response.status
        except urllib.error.HTTPError as exc:
            code = exc.code
        except OSError:
            code = 0
        elapsed = (time.perf_counter() - started) * 1000
        with lock:
            latencies.append(elapsed)
            statuses[code] = statuses.get(code, 0) + 1


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(pct / 100 * len(ordered)) - 1))
    return ordered[index]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--email", default="admin@profix.dz")
    parser.add_argument("--password", required=True)
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--seconds", type=int, default=20)
    args = parser.parse_args()

    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    try:
        login(args.base_url, args.email, args.password, opener)
    except (urllib.error.URLError, urllib.error.HTTPError) as exc:
        print(f"Connexion impossible : {exc}")
        return 1

    threads = [threading.Thread(target=worker, args=(args.base_url, opener, [index * 10]), daemon=True) for index in range(args.workers)]
    start = time.perf_counter()
    for thread in threads:
        thread.start()
    time.sleep(args.seconds)
    stop.set()
    for thread in threads:
        thread.join(timeout=20)
    duration = time.perf_counter() - start

    total = len(latencies)
    errors = sum(count for code, count in statuses.items() if code != 200)
    print(f"requêtes      : {total}")
    print(f"durée         : {duration:.1f} s")
    print(f"débit         : {total / duration:.1f} req/s")
    print(f"latence moyenne: {statistics.fmean(latencies):.0f} ms" if latencies else "latence moyenne: —")
    print(f"p50 / p95 / p99: {percentile(latencies, 50):.0f} / {percentile(latencies, 95):.0f} / {percentile(latencies, 99):.0f} ms")
    print(f"erreurs       : {errors} ({errors / total * 100:.1f} %)" if total else "erreurs       : —")
    print(f"codes HTTP    : {dict(sorted(statuses.items()))}")
    return 0 if errors == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
