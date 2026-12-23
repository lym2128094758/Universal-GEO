"""Measure independent audit on a synthetic article in a fresh Windows process."""

import argparse
import ctypes
import json
import time
import tracemalloc
from ctypes import wintypes

from geo.verification.independent_shadow import audit


class MemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("page_faults", wintypes.DWORD),
        ("peak_working_set", ctypes.c_size_t),
        ("working_set", ctypes.c_size_t),
        ("quota_peak_paged", ctypes.c_size_t),
        ("quota_paged", ctypes.c_size_t),
        ("quota_peak_nonpaged", ctypes.c_size_t),
        ("quota_nonpaged", ctypes.c_size_t),
        ("pagefile", ctypes.c_size_t),
        ("peak_pagefile", ctypes.c_size_t),
    ]


def peak_working_set():
    counters = MemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    process = ctypes.windll.kernel32.GetCurrentProcess
    process.restype = wintypes.HANDLE
    read = ctypes.windll.psapi.GetProcessMemoryInfo
    read.argtypes = [wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD]
    if not read(process(), ctypes.byref(counters), counters.cb):
        raise OSError("GetProcessMemoryInfo failed")
    return counters.peak_working_set


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("characters", type=int)
    args = parser.parse_args()
    clauses = ["棱浦工坊提供3次巡检。"]
    while (i := len(clauses)) * 28 <= args.characters + 28:
        clauses.append(f"合成记录第{i:05d}行，工单由资料组归档并保留纸质签收回执。")
    text = "".join(clauses)[: args.characters]
    source = text.encode()
    candidate = text.replace("提供3次", "提供8次", 1).encode()
    tracemalloc.start()
    wall, cpu = time.perf_counter(), time.process_time()
    result = audit(source, candidate)
    elapsed, cpu_s = time.perf_counter() - wall, time.process_time() - cpu
    _, traced_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(
        json.dumps(
            {
                "characters": len(text),
                "wall_s": elapsed,
                "cpu_s": cpu_s,
                "python_peak_bytes": traced_peak,
                "process_peak_working_set_bytes": peak_working_set(),
                "status": result["status"],
                "gpu_used_by_audit": False,
                "gpu_utilization_measured": False,
                "nli": result["nli"]["status"],
            }
        )
    )


if __name__ == "__main__":
    main()
