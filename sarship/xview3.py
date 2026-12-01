"""Reading xView3-SAR scenes: the benchmark window, the water mask and the ground-truth lists."""
import os
import numpy as np
import rasterio
from rasterio.windows import Window

from .cfar import background_maps


def window_offsets(df, scene_id, height, width, crop):
    """Window rule of the benchmark: a crop x crop window centred on the median labelled-vessel position,
    clipped to the image. Returns (row offset, column offset)."""
    vessels = df[(df["scene_id"] == scene_id) & (df["is_vessel"] == True)]
    med_r = int(vessels["detect_scene_row"].median())
    med_c = int(vessels["detect_scene_column"].median())
    r_off = max(0, min(height - crop, med_r - crop // 2))
    c_off = max(0, min(width - crop, med_c - crop // 2))
    return r_off, c_off


def read_scene_window(df, scene_id, cfg):
    """VH (dB, missing pixels filled) and water mask (owiMask == 0) for the benchmark window."""
    scene_dir = os.path.join(cfg["data_dir"], scene_id)
    crop = cfg["crop_size"]
    with rasterio.open(os.path.join(scene_dir, "VH_dB.tif")) as src:
        r_off, c_off = window_offsets(df, scene_id, src.height, src.width, crop)
        win = Window(c_off, r_off, crop, crop)
        vh_db = np.nan_to_num(src.read(1, window=win).astype(np.float32), nan=cfg["nan_fill_db"])
        full_w, full_h = src.width, src.height
    with rasterio.open(os.path.join(scene_dir, "owiMask.tif")) as owi:
        sx, sy = owi.width / full_w, owi.height / full_h
        owin = Window(c_off * sx, r_off * sy, crop * sx, crop * sy)
        water_mask = owi.read(1, window=owin, out_shape=(crop, crop)) == 0
    return vh_db, water_mask, r_off, c_off


def scene_labels(df, scene_id, r_off, c_off, crop, water_mask):
    """Ground truth inside the window (local pixel coordinates).

    gt_all: evaluated vessels (on water); ig_all: labelled non-vessels on water (ignored when matched);
    gt_high / ig_high: the same for HIGH-confidence labels only (non-HIGH labels become ignore objects).
    source: label source of each gt_all vessel ('ais', 'ais/manual' or 'manual').
    """
    rows = df[df["scene_id"] == scene_id].copy()
    in_win = rows[
        (rows["detect_scene_row"] >= r_off) & (rows["detect_scene_row"] < r_off + crop) &
        (rows["detect_scene_column"] >= c_off) & (rows["detect_scene_column"] < c_off + crop)
    ].copy().reset_index(drop=True)
    in_win["local_row"] = in_win["detect_scene_row"] - r_off
    in_win["local_col"] = in_win["detect_scene_column"] - c_off
    ri = in_win["local_row"].astype(int).clip(0, crop - 1).values
    ci = in_win["local_col"].astype(int).clip(0, crop - 1).values
    in_win["in_water_mask"] = water_mask[ri, ci]

    win_vessels = in_win[in_win["is_vessel"] == True]
    water_rec = in_win[in_win["in_water_mask"]].reset_index(drop=True)
    eval_vessels = water_rec[water_rec["is_vessel"] == True].reset_index(drop=True)
    high = eval_vessels[eval_vessels["confidence"] == "HIGH"]
    cols = ["local_row", "local_col"]
    not_vessel = water_rec["is_vessel"] != True
    not_high = water_rec["confidence"] != "HIGH"
    return {
        "n_window": len(win_vessels), "n_masked": int((~win_vessels["in_water_mask"]).sum()),
        "n_eval": len(eval_vessels), "n_high": len(high),
        "gt_all": eval_vessels[cols].values, "ig_all": water_rec[not_vessel][cols].values,
        "gt_high": high[cols].values, "ig_high": water_rec[not_vessel | not_high][cols].values,
        "source": eval_vessels["source"].astype(str).values,
        "eval_vessels": eval_vessels,
    }


def prepare_scene(df, scene_id, cfg):
    """Benchmark window of one scene: background maps of the three detectors plus ground truth.

    Same output keys as the prepare_scene of the benchmark notebooks (plus 'source' and 'eval_vessels').
    """
    vh_db, water_mask, r_off, c_off = read_scene_window(df, scene_id, cfg)
    S = {"scene_id": scene_id}
    S.update(background_maps(vh_db, cfg))
    S["water_mask"] = water_mask
    S.update(scene_labels(df, scene_id, r_off, c_off, cfg["crop_size"], water_mask))
    return S
