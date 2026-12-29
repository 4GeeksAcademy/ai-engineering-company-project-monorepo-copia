"""Generador de tráfico para medir latencia de endpoints HealthCore.

Ejecuta peticiones repetidas por endpoint candidato y reporta
estadísticas de timing.
"""

import json
import sys
import time
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8000"

# Obtener token primero
def get_token():
    data = urllib.parse.urlencode({
        "username": "admin@healthcore.com",
        "password": "S3cur3P@ss!",
    }).encode()
    req = urllib.request.Request(
        f"{BASE}/auth/login",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    resp = urllib.request.urlopen(req)
    return json.loads(resp.read())["access_token"]


def timed_request(method: str, path: str, token: str, data: bytes | None = None):
    """Realiza una petición y devuelve (status, elapsed_ms)."""
    headers = {"Authorization": f"Bearer {token}"}
    if data:
        headers["Content-Type"] = "application/json"

    start = time.perf_counter()
    req = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        headers=headers,
        method=method,
    )
    try:
        resp = urllib.request.urlopen(req)
        elapsed = (time.perf_counter() - start) * 1000
        return resp.status, elapsed
    except urllib.error.HTTPError as e:
        elapsed = (time.perf_counter() - start) * 1000
        return e.code, elapsed


def run_benchmark(label: str, method: str, path: str, token: str, n: int = 30, data: bytes | None = None):
    times = []
    for i in range(n):
        status, ms = timed_request(method, path, token, data)
        times.append(ms)
    times.sort()
    avg = sum(times) / len(times)
    p50 = times[len(times) // 2]
    p95 = times[int(len(times) * 0.95)]
    p99 = times[int(len(times) * 0.99)]
    print(f"\n{'='*60}")
    print(f"📊 {label}")
    print(f"  Endpoint: {method} {path}")
    print(f"  Peticiones: {n}")
    print(f"  Min:    {times[0]:.2f} ms")
    print(f"  P50:    {p50:.2f} ms")
    print(f"  Media:  {avg:.2f} ms")
    print(f"  P95:    {p95:.2f} ms")
    print(f"  P99:    {p99:.2f} ms")
    print(f"  Max:    {times[-1]:.2f} ms")
    return avg, times


def main():
    print("🔑 Obteniendo token JWT...")
    token = get_token()
    print(f"✅ Token obtenido: {token[:20]}...")

    # GET /suppliers (list with country filter)
    run_benchmark("GET /suppliers (sin filtro)", "GET", "/suppliers", token, n=30)

    # GET /suppliers?country=USA
    run_benchmark("GET /suppliers?country=USA", "GET", "/suppliers?country=USA", token, n=30)

    # GET /suppliers?category=medical_supplies
    run_benchmark("GET /suppliers?category=medical_supplies", "GET", "/suppliers?category=medical_supplies", token, n=30)

    # GET /suppliers/{id} (primer supplier)
    run_benchmark("GET /suppliers/1 (por ID)", "GET", "/suppliers/1", token, n=30)

    # GET /suppliers/{id} (último supplier)
    run_benchmark("GET /suppliers/60 (por ID)", "GET", "/suppliers/60", token, n=30)

    # POST /suppliers (creación)
    create_data = json.dumps({
        "name": "Benchmark Test Supplier",
        "country": "USA",
        "categories": ["medical_supplies"],
        "monthly_rate": 1000.0,
        "currency": "USD",
        "status": "active",
    }).encode()
    run_benchmark("POST /suppliers (creación)", "POST", "/suppliers", token, n=10, data=create_data)

    # PATCH /suppliers/1/rate
    patch_data = json.dumps({"monthly_rate": 5000.0}).encode()
    run_benchmark("PATCH /suppliers/1/rate", "PATCH", "/suppliers/1/rate", token, n=10, data=patch_data)

    # GET /auth/me
    run_benchmark("GET /auth/me", "GET", "/auth/me", token, n=30)

    print("\n" + "="*60)
    print("🏁 Benchmark completo")


if __name__ == "__main__":
    main()