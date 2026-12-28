"""Real system resource telemetry using psutil (zero fake metrics)."""

from __future__ import annotations

import os
import platform
import time
from datetime import datetime, timezone
from typing import Any

import psutil

_START_TIME = time.time()
_PROCESS = psutil.Process(os.getpid())
# Prime CPU percent so subsequent non-blocking calls return meaningful deltas
psutil.cpu_percent(interval=None)


def collect_system_snapshot() -> dict[str, Any]:
    vm = psutil.virtual_memory()
    swap = psutil.swap_memory()
    root_path = os.path.abspath(os.sep)
    disk = psutil.disk_usage(root_path)
    cpu_pct = round(psutil.cpu_percent(interval=None), 1)
    rss_mb = round(_PROCESS.memory_info().rss / (1024 * 1024), 1)
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "os": f"{platform.system()} {platform.release()}",
        "architecture": platform.machine(),
        "python_version": platform.python_version(),
        "cpu_count": psutil.cpu_count(logical=True) or 1,
        "cpu_percent": cpu_pct,
        "ram_total_mb": round(vm.total / (1024 * 1024), 1),
        "ram_used_mb": round(vm.used / (1024 * 1024), 1),
        "ram_available_mb": round(vm.available / (1024 * 1024), 1),
        "ram_percent": round(vm.percent, 1),
        "swap_used_mb": round(swap.used / (1024 * 1024), 1),
        "swap_total_mb": round(swap.total / (1024 * 1024), 1),
        "disk_total_gb": round(disk.total / (1024**3), 2),
        "disk_free_gb": round(disk.free / (1024**3), 2),
        "disk_percent": round(disk.percent, 1),
        "process_rss_mb": rss_mb,
        "uptime_seconds": round(time.time() - _START_TIME, 1),
        "low_memory_warning": vm.available < 1200 * 1024 * 1024,
    }
