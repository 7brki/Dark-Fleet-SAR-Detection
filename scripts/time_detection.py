"""Time single-stage detection on one 6000 x 6000 benchmark-sized window of synthetic sea clutter.

Usage: python scripts/time_detection.py
Times depend on the CPU; the numbers in the README were measured on one core of a cloud VM.
"""
import platform
import time

import numpy as np

import sarship

cfg = sarship.BENCHMARK_CONFIG
rng = np.random.default_rng(0)
vh = rng.normal(-25, 1.3, (6000, 6000)).astype(np.float32)
water = np.ones_like(vh, dtype=bool)

print(f"Python {platform.python_version()}, numpy {np.__version__}, CPU: {platform.processor() or platform.machine()}")
for det in ["2D CA-CFAR", "Hollow OS-CFAR"]:
    t0 = time.perf_counter()
    pts = sarship.detect_points(vh, water, cfg, detector=det)
    dt = time.perf_counter() - t0
    print(f"{det:<15} 6000 x 6000 window (60 km x 60 km): {dt:6.1f} s, {len(pts)} candidates")
