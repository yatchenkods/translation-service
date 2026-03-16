#!/usr/bin/env python3
"""
Load test for translation-service.

Usage:
    python scripts/load_test.py --host http://localhost:8000 --concurrency 4 --requests-per-combo 3

Requirements:
    pip install psutil
"""

import argparse
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field

try:
    import psutil
except ImportError:
    print("ERROR: psutil not installed. Run: pip install psutil")
    sys.exit(1)


# ---------------------------------------------------------------------------
# Test data
# ---------------------------------------------------------------------------

TEXTS = {
    "short": (
        "The weather today is sunny and warm. "
        "It's a perfect day for a walk in the park."
    ),
    "medium": (
        "Artificial intelligence has transformed the way we interact with technology. "
        "Modern machine learning models can understand and generate human language with "
        "remarkable accuracy. These systems are trained on vast datasets and can perform "
        "tasks that were once thought to be exclusively within the domain of human "
        "intelligence. From translation to summarization, AI is reshaping many industries "
        "and creating new opportunities for innovation and efficiency."
    ),
    "long": (
        "The history of computing spans several decades and has fundamentally changed "
        "human civilization. In the mid-twentieth century, the first electronic computers "
        "were massive machines that filled entire rooms and required teams of engineers "
        "to operate. These early systems were used primarily for scientific calculations "
        "and military applications.\n\n"
        "Over time, advances in semiconductor technology led to the development of "
        "transistors and integrated circuits, which dramatically reduced the size and "
        "cost of computers while increasing their processing power. The personal computer "
        "revolution of the 1970s and 1980s brought computing into homes and offices "
        "around the world. Companies like Apple and IBM became household names, and "
        "software applications began to address everyday needs.\n\n"
        "The rise of the internet in the 1990s connected billions of people and devices, "
        "creating a global network for communication, commerce, and information exchange. "
        "Search engines, email, and later social media platforms transformed how people "
        "find and share information. E-commerce disrupted traditional retail, while "
        "streaming services changed how we consume entertainment.\n\n"
        "Today, artificial intelligence and machine learning are driving the next major "
        "wave of technological change. Neural networks can recognize images, understand "
        "speech, translate languages, and generate creative content. Autonomous vehicles, "
        "smart assistants, and personalized recommendation systems are becoming part of "
        "daily life. The pace of innovation shows no sign of slowing, and the coming "
        "decades promise even more profound transformations in how humans live and work."
    ),
}

LANG_PAIRS = [
    ("en", "ru"),
    ("en", "de"),
    ("en", "fr"),
    ("ru", "en"),
    ("de", "en"),
    ("fr", "en"),
]


# ---------------------------------------------------------------------------
# System monitor
# ---------------------------------------------------------------------------

class SystemMonitor:
    def __init__(self, interval: float = 0.5):
        self.interval = interval
        self._cpu_samples: list[float] = []
        self._ram_samples: list[float] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join()

    def _run(self):
        while not self._stop.is_set():
            self._cpu_samples.append(psutil.cpu_percent(interval=None))
            self._ram_samples.append(psutil.virtual_memory().used / 1024 / 1024)
            time.sleep(self.interval)

    @property
    def cpu_avg(self) -> float:
        return statistics.mean(self._cpu_samples) if self._cpu_samples else 0.0

    @property
    def cpu_max(self) -> float:
        return max(self._cpu_samples) if self._cpu_samples else 0.0

    @property
    def ram_avg_mb(self) -> float:
        return statistics.mean(self._ram_samples) if self._ram_samples else 0.0

    @property
    def ram_max_mb(self) -> float:
        return max(self._ram_samples) if self._ram_samples else 0.0


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def _post(host: str, path: str, payload: dict, timeout: int = 120) -> tuple[int, dict]:
    url = f"{host}{path}"
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, {}
    except Exception as exc:
        return 0, {"error": str(exc)}


def _get(host: str, path: str, timeout: int = 10) -> tuple[int, dict]:
    url = f"{host}{path}"
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, {}
    except Exception as exc:
        return 0, {"error": str(exc)}


def check_health(host: str) -> bool:
    status, body = _get(host, "/health")
    if status != 200:
        print(f"  /health returned HTTP {status}")
        return False
    model_ready = body.get("model_loaded", body.get("status") == "ok")
    return bool(model_ready)


# ---------------------------------------------------------------------------
# Single request
# ---------------------------------------------------------------------------

@dataclass
class Result:
    latency_ms: float
    success: bool
    error: str = ""


def translate_once(host: str, text: str, src: str, tgt: str) -> Result:
    t0 = time.perf_counter()
    status, body = _post(host, "/api/v1/translate", {"text": text, "source_lang": src, "target_lang": tgt})
    elapsed = (time.perf_counter() - t0) * 1000
    if status == 200 and "translated_text" in body:
        return Result(latency_ms=elapsed, success=True)
    return Result(latency_ms=elapsed, success=False, error=body.get("error", f"HTTP {status}"))


# ---------------------------------------------------------------------------
# Scenario runners
# ---------------------------------------------------------------------------

@dataclass
class ScenarioStats:
    text_size: str
    lang_pair: str
    mode: str  # "sequential" | "parallel"
    latencies: list[float] = field(default_factory=list)
    errors: int = 0

    def record(self, result: Result):
        self.latencies.append(result.latency_ms)
        if not result.success:
            self.errors += 1

    @property
    def count(self) -> int:
        return len(self.latencies)

    def percentile(self, p: float) -> float:
        if not self.latencies:
            return 0.0
        s = sorted(self.latencies)
        idx = int(len(s) * p / 100)
        return s[min(idx, len(s) - 1)]

    @property
    def avg(self) -> float:
        return statistics.mean(self.latencies) if self.latencies else 0.0


def run_sequential(host: str, text: str, src: str, tgt: str, n: int) -> list[Result]:
    results = []
    for _ in range(n):
        results.append(translate_once(host, text, src, tgt))
    return results


def run_parallel(host: str, text: str, src: str, tgt: str, n: int, concurrency: int) -> list[Result]:
    results = []
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(translate_once, host, text, src, tgt) for _ in range(n)]
        for f in as_completed(futures):
            results.append(f.result())
    return results


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def print_report(stats: list[ScenarioStats], monitor: SystemMonitor, total_time: float):
    # Group by mode
    for mode in ("sequential", "parallel"):
        group = [s for s in stats if s.mode == mode]
        if not group:
            continue

        print(f"\n{'='*90}")
        print(f"  Mode: {mode.upper()}")
        print(f"{'='*90}")
        header = f"{'text_size':<10} {'lang_pair':<10} {'count':>6} {'avg ms':>9} {'p50 ms':>9} {'p95 ms':>9} {'p99 ms':>9} {'errors':>7}"
        print(header)
        print("-" * 90)
        for s in group:
            print(
                f"{s.text_size:<10} {s.lang_pair:<10} "
                f"{s.count:>6} "
                f"{s.avg:>9.0f} "
                f"{s.percentile(50):>9.0f} "
                f"{s.percentile(95):>9.0f} "
                f"{s.percentile(99):>9.0f} "
                f"{s.errors:>7}"
            )

    total_requests = sum(s.count for s in stats)
    rps = total_requests / total_time if total_time > 0 else 0

    print(f"\n{'='*90}")
    print("  System resources")
    print(f"{'='*90}")
    print(f"  CPU avg: {monitor.cpu_avg:.1f}%   CPU max: {monitor.cpu_max:.1f}%")
    print(f"  RAM avg: {monitor.ram_avg_mb:.0f} MB   RAM max: {monitor.ram_max_mb:.0f} MB")
    print(f"\n  Total requests : {total_requests}")
    print(f"  Total time     : {total_time:.1f}s")
    print(f"  Throughput     : {rps:.2f} RPS")
    print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Load test for translation-service")
    parser.add_argument("--host", default="http://localhost:8000", help="Service base URL")
    parser.add_argument("--concurrency", type=int, default=4, help="Parallel workers for parallel scenario")
    parser.add_argument("--requests-per-combo", type=int, default=3, help="Requests per (text_size × lang_pair) combination")
    args = parser.parse_args()

    print(f"\nLoad test: {args.host}")
    print(f"Concurrency: {args.concurrency}, requests-per-combo: {args.requests_per_combo}")

    print("\nChecking /health ...")
    if not check_health(args.host):
        print("ERROR: service is not ready. Start it first.")
        sys.exit(1)
    print("  Service is ready.")

    monitor = SystemMonitor(interval=0.5)
    monitor.start()

    all_stats: list[ScenarioStats] = []
    t_start = time.perf_counter()

    combos = [(sz, (src, tgt)) for sz in TEXTS for (src, tgt) in LANG_PAIRS]
    total_combos = len(combos)

    for i, (size, (src, tgt)) in enumerate(combos, 1):
        text = TEXTS[size]
        pair_label = f"{src}→{tgt}"
        print(f"  [{i:2d}/{total_combos}] {size:<8} {pair_label} ", end="", flush=True)

        # Sequential
        seq_stat = ScenarioStats(text_size=size, lang_pair=pair_label, mode="sequential")
        for r in run_sequential(args.host, text, src, tgt, args.requests_per_combo):
            seq_stat.record(r)
        print(f"seq {seq_stat.avg:.0f}ms ", end="", flush=True)

        # Parallel
        par_stat = ScenarioStats(text_size=size, lang_pair=pair_label, mode="parallel")
        for r in run_parallel(args.host, text, src, tgt, args.requests_per_combo, args.concurrency):
            par_stat.record(r)
        print(f"par {par_stat.avg:.0f}ms")

        all_stats.extend([seq_stat, par_stat])

    total_time = time.perf_counter() - t_start
    monitor.stop()

    print_report(all_stats, monitor, total_time)


if __name__ == "__main__":
    main()
