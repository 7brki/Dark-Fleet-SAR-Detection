"""Locked benchmark configuration (thresholds chosen on the calibration scene, see benchmark/README.md)."""
import numpy as np

BENCHMARK_CONFIG = {
    "data_dir": ".",                       # folder that contains one sub-folder per scene id
    "csv_path": "./validation.csv",
    "calibration_scene": "590dd08f71056cacv",   # scene 1: thresholds chosen here
    "test_scene": "b1844cde847a3942v",          # scene 2 of the two-scene benchmark
    "crop_size": 6000,                     # window (pixels) centred on the median vessel position
    "nan_fill_db": -30.0,                  # value used for missing SAR pixels
    "brightness_floor_db": -30.0,          # absolute brightness cut-off (effectively off)
    "median_filter_size": 3,
    "closing_kernel": (5, 5),              # note: closing slightly erodes objects touching the window edge
    "min_cluster_area": 3,                 # minimum bounding-box area in pixels
    "match_distance_px": 20.0,             # matching radius (20 px = 200 m)

    "ca_guard_win": 9,
    "ca_bg_win": 25,
    "ca_locked_T_db": 11.6,                # scene-1 optimum was the grid point 11.571

    "os_guard_win": 9,
    "os_outer_win": 21,
    "os_percentile": 85,
    "os_locked_T_db": 8.1,                 # scene-1 optimum was the grid point 8.143

    "twoparam_locked_T_std": 5.5,
    "ref_low_T_db": 5.0,                   # low-threshold, high-recall reference point (CNN candidates)

    "db_sweep_grid": np.linspace(3.0, 15.0, 15),
    "std_sweep_grid": np.linspace(2.0, 9.0, 15),
}
