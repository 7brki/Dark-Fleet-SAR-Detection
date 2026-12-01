"""CFAR background maps, detection masks and candidate extraction."""
import numpy as np
from scipy.ndimage import (median_filter, percentile_filter, uniform_filter,
                           label, find_objects, binary_closing)


def background_maps(vh_db, cfg, with_os=True, with_std=True):
    """Median-filtered VH and the background maps of the three CFAR detectors.

    vh_db: 2-D VH image in dB with missing pixels already filled (see cfg["nan_fill_db"]).
    The OS background (a percentile filter) is the slow part; skip it with with_os=False.
    """
    vh_clean = median_filter(vh_db, size=cfg["median_filter_size"])
    bg_w, gd_w = cfg["ca_bg_win"], cfg["ca_guard_win"]
    n_bg = bg_w ** 2 - gd_w ** 2
    ca_bg = (uniform_filter(vh_clean, size=bg_w) * bg_w ** 2
             - uniform_filter(vh_clean, size=gd_w) * gd_w ** 2) / n_bg
    ca_std = None
    if with_std:
        sq = (uniform_filter(vh_clean ** 2, size=bg_w) * bg_w ** 2
              - uniform_filter(vh_clean ** 2, size=gd_w) * gd_w ** 2) / n_bg
        ca_std = np.sqrt(np.maximum(sq - ca_bg ** 2, 1e-4))
    os_bg = None
    if with_os:
        out_w, os_gd = cfg["os_outer_win"], cfg["os_guard_win"]
        fp = np.ones((out_w, out_w), dtype=bool)
        pad = (out_w - os_gd) // 2
        fp[pad:pad + os_gd, pad:pad + os_gd] = False
        os_bg = percentile_filter(vh_clean, percentile=cfg["os_percentile"], footprint=fp)
    return {"vh_clean": vh_clean, "ca_bg": ca_bg, "ca_std": ca_std, "os_bg": os_bg}


def algo_table(S, cfg):
    """The three detectors: background map, optional std map, threshold grid, locked and reference T."""
    return {
        "2D CA-CFAR": dict(bg=S["ca_bg"], std=None, grid=cfg["db_sweep_grid"],
                           locked=cfg["ca_locked_T_db"], ref=cfg["ref_low_T_db"], color="tab:red"),
        "Hollow OS-CFAR": dict(bg=S["os_bg"], std=None, grid=cfg["db_sweep_grid"],
                               locked=cfg["os_locked_T_db"], ref=cfg["ref_low_T_db"], color="tab:cyan"),
        "Two-Param CFAR": dict(bg=S["ca_bg"], std=S["ca_std"], grid=cfg["std_sweep_grid"],
                               locked=cfg["twoparam_locked_T_std"], ref=None, color="tab:orange"),
    }


def detect(S, algo, T, cfg):
    """Binary detection mask for one algorithm at threshold T (dB above background, or std units)."""
    thr = algo["bg"] + (T * algo["std"] if algo["std"] is not None else T)
    return (S["vh_clean"] > thr) & (S["vh_clean"] > cfg["brightness_floor_db"])


def extract_centroids(binary_mask, water_mask, cfg):
    """Closing + connected components; returns one centroid (row, col) per candidate."""
    clean = binary_closing(binary_mask & water_mask, structure=np.ones(cfg["closing_kernel"]))
    lbl, _ = label(clean)
    pts = []
    for box in find_objects(lbl):
        area = (box[0].stop - box[0].start) * (box[1].stop - box[1].start)
        if area >= cfg["min_cluster_area"]:
            pts.append([(box[0].start + box[0].stop) / 2.0, (box[1].start + box[1].stop) / 2.0])
    return np.array(pts) if pts else np.empty((0, 2))


def detect_points(vh_db, water_mask, cfg, detector="Hollow OS-CFAR", T=None):
    """Convenience wrapper: VH in dB -> candidate centres (row, col) for one detector.

    T defaults to the detector's locked threshold. Missing pixels are filled with cfg["nan_fill_db"].
    """
    vh_db = np.nan_to_num(np.asarray(vh_db, dtype=np.float32), nan=cfg["nan_fill_db"])
    S = background_maps(vh_db, cfg, with_os=(detector == "Hollow OS-CFAR"),
                        with_std=(detector == "Two-Param CFAR"))
    algo = algo_table(S, cfg)[detector]
    return extract_centroids(detect(S, algo, algo["locked"] if T is None else T, cfg), water_mask, cfg)
