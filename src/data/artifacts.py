"""Bounded artifact hashing and host-resource telemetry; no data builders."""
import hashlib
import os
from pathlib import Path
import platform
import shutil


def sha256_file(path: Path) -> str:
    """Hash an artifact with bounded memory."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024**2):
            digest.update(chunk)
    return digest.hexdigest()


def resource_snapshot() -> dict:
    """Record real host/process resources; Windows peak working set is process RSS."""
    result = {"logical_cpus": os.cpu_count(), "cpu": platform.processor(),
              "disk_free_bytes": shutil.disk_usage(".").free}
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
                (name, ctypes.c_ulonglong) for name in
                ("total_physical", "available_physical", "total_pagefile", "available_pagefile",
                 "total_virtual", "available_virtual", "available_extended_virtual")]

        class ProcessMemory(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("page_faults", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in
                ("peak_working_set", "working_set", "peak_paged_pool", "paged_pool",
                 "peak_nonpaged_pool", "nonpaged_pool", "pagefile", "peak_pagefile")]

        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            result.update(total_physical_bytes=status.total_physical,
                          available_physical_bytes=status.available_physical)
        counters = ProcessMemory()
        counters.cb = ctypes.sizeof(counters)
        current = ctypes.windll.kernel32.GetCurrentProcess
        current.restype = ctypes.c_void_p
        if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(current()), ctypes.byref(counters), counters.cb):
            result.update(process_peak_working_set_bytes=counters.peak_working_set,
                          process_working_set_bytes=counters.working_set)
    return result
