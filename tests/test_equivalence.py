"""The sarship package must give results identical to the code inside the notebooks.

The notebooks are the record of the published results, so they are not changed. These tests load the
function definitions straight from the notebooks and compare them with sarship on synthetic scenes.
Run with:  pytest -q
"""
import ast
import copy
import json
import os

import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin

import sarship

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOTEBOOKS_WITH_HELPERS = [
    "benchmark/cfar_xview3_benchmark.ipynb",
    "benchmark/cfar_xview3_multiscene.ipynb",
    "cnn/build_cache_and_chips.ipynb",
    "cnn/train_eval.ipynb",
]
SHARED = ["prepare_scene", "extract_centroids", "wilson_ci", "evaluate_predictions",
          "detect", "algo_table", "eval_both", "print_table"]


def code_cells(path):
    nb = json.load(open(os.path.join(REPO, path)))
    return ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]


def function_sources(path):
    """{function name: source} for every top-level function defined in the notebook."""
    out = {}
    for cell in code_cells(path):
        if cell.lstrip().startswith(("!", "%")):
            continue
        for node in ast.parse(cell).body:
            if isinstance(node, ast.FunctionDef):
                out[node.name] = ast.get_source_segment(cell, node)
    return out


def helper_cell(path):
    return next(c for c in code_cells(path) if "def prepare_scene" in c)


def load_notebook_namespace():
    """Namespace with the locked helpers (multiscene notebook) plus the CNN functions."""
    ns = {}
    exec(helper_cell("benchmark/cfar_xview3_multiscene.ipynb"), ns)
    cache_cell = next(c for c in code_cells("cnn/build_cache_and_chips.ipynb") if "def make_chips" in c)
    exec(cache_cell, ns)
    te = function_sources("cnn/train_eval.ipynb")
    ns.update({"cdist": ns["cdist"], "linear_sum_assignment": ns["linear_sum_assignment"]})
    for name in ["scene_labels", "matched_pairs", "background_maps", "chip_features",
                 "f1_from", "per_scene_array", "paired_bootstrap"]:
        exec(te[name], ns)
    return ns


NB = load_notebook_namespace()


# ------------------------------------------------------------------ synthetic scenes
def make_scene(tmp, sid, seed, H=700, W=820, crop=500):
    rng = np.random.default_rng(seed)
    vh = rng.normal(-25, 1.3, (H, W)).astype(np.float32)
    rows = []
    for k in range(40):
        r, c = int(rng.integers(20, H - 20)), int(rng.integers(20, W - 20))
        s = int(rng.integers(1, 4))
        vh[r - s:r + s + 1, c - 1:c + 2] += rng.uniform(6, 20)
        is_v = bool(rng.random() < 0.8)
        rows.append({"scene_id": sid, "detect_scene_row": r + rng.normal(0, 2),
                     "detect_scene_column": c + rng.normal(0, 2), "is_vessel": is_v,
                     "confidence": str(rng.choice(["HIGH", "MEDIUM", "LOW"])),
                     "source": str(rng.choice(["ais", "ais/manual", "manual"]))})
    for _ in range(60):                                   # clutter spikes (false alarms)
        r, c = int(rng.integers(5, H - 5)), int(rng.integers(5, W - 5))
        vh[r:r + 4, c:c + 3] += rng.uniform(5, 12)
    vh[rng.integers(0, H, 300), rng.integers(0, W, 300)] = np.nan
    vh[:, :15] = np.nan                                   # missing strip
    owi = np.zeros((H // 4, W // 4), np.uint8)            # coarse water mask, lower resolution
    owi[:20, :] = 1                                       # land at the top
    owi[60:80, 100:130] = 1                               # an island
    d = os.path.join(tmp, sid)
    os.makedirs(d)
    for name, arr, scale in [("VH_dB.tif", vh, 10), ("owiMask.tif", owi, 40)]:
        with rasterio.open(os.path.join(d, name), "w", driver="GTiff", height=arr.shape[0], width=arr.shape[1],
                           count=1, dtype=arr.dtype, transform=from_origin(0, 0, scale, scale)) as dst:
            dst.write(arr, 1)
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def scenes(tmp_path_factory):
    tmp = str(tmp_path_factory.mktemp("xview3"))
    dfs = [make_scene(tmp, f"synth{k}v", seed=k) for k in range(3)]
    cfg = copy.deepcopy(sarship.BENCHMARK_CONFIG)
    cfg.update(data_dir=tmp, crop_size=500)
    return pd.concat(dfs, ignore_index=True), cfg


def assert_same(a, b, key=""):
    if isinstance(a, pd.DataFrame):
        pd.testing.assert_frame_equal(a, b)
        return
    if hasattr(a, "__array__") and not isinstance(a, np.ndarray):   # pandas extension arrays
        assert list(a) == list(b), key
        return
    if isinstance(a, np.ndarray):
        nan_ok = np.issubdtype(a.dtype, np.floating)
        assert a.dtype == b.dtype and a.shape == b.shape and np.array_equal(a, b, equal_nan=nan_ok), key
    else:
        assert a == b, key


# ------------------------------------------------------------------ tests
def test_notebook_copies_are_identical():
    """The locked helpers are copied in four notebooks; all copies must be the same code."""
    ref = function_sources(NOTEBOOKS_WITH_HELPERS[1])
    for path in NOTEBOOKS_WITH_HELPERS:
        src = function_sources(path)
        for name in SHARED:
            if name == "prepare_scene" and path == "benchmark/cfar_xview3_benchmark.ipynb":
                continue  # the two-scene notebook reads all files of its two scenes; compared in its own test
            assert src[name] == ref[name], f"{name} differs in {path}"


def test_config_identical():
    nb, pk = NB["CONFIG"], sarship.BENCHMARK_CONFIG
    assert nb.keys() == pk.keys()
    for k in nb:
        assert_same(np.asarray(nb[k]) if isinstance(nb[k], np.ndarray) else nb[k],
                    np.asarray(pk[k]) if isinstance(pk[k], np.ndarray) else pk[k], k)


def test_prepare_scene_and_detection_identical(scenes):
    df, cfg = scenes
    for sid in df["scene_id"].unique():
        S_nb = NB["prepare_scene"](df, sid, cfg)
        S_pk = sarship.prepare_scene(df, sid, cfg)
        for k in S_nb:
            assert_same(S_nb[k], S_pk[k], f"{sid}:{k}")
        a_nb, a_pk = NB["algo_table"](S_nb, cfg), sarship.algo_table(S_pk, cfg)
        for name in a_nb:
            Ts = list(a_nb[name]["grid"]) + [a_nb[name]["locked"]] + ([a_nb[name]["ref"]] if a_nb[name]["ref"] else [])
            for T in Ts:
                p_nb = NB["extract_centroids"](NB["detect"](S_nb, a_nb[name], T, cfg), S_nb["water_mask"], cfg)
                p_pk = sarship.extract_centroids(sarship.detect(S_pk, a_pk[name], T, cfg), S_pk["water_mask"], cfg)
                assert_same(p_nb, p_pk, f"{sid}:{name}:{T}")
                assert NB["eval_both"](S_nb, p_nb, cfg) == sarship.eval_both(S_pk, p_pk, cfg)


def test_detect_points_wrapper(scenes):
    df, cfg = scenes
    sid = df["scene_id"].unique()[0]
    S = NB["prepare_scene"](df, sid, cfg)
    vh_db, water, _, _ = sarship.read_scene_window(df, sid, cfg)
    for det in ["Hollow OS-CFAR", "2D CA-CFAR", "Two-Param CFAR"]:
        a = NB["algo_table"](S, cfg)[det]
        expected = NB["extract_centroids"](NB["detect"](S, a, a["locked"], cfg), S["water_mask"], cfg)
        assert_same(expected, sarship.detect_points(vh_db, water, cfg, detector=det), det)


def test_cnn_stage_functions_identical(scenes):
    df, cfg = scenes
    rng = np.random.default_rng(0)
    for sid in df["scene_id"].unique():
        S = sarship.prepare_scene(df, sid, cfg)
        vh_db, water, r_off, c_off = sarship.read_scene_window(df, sid, cfg)
        # ground truth as rebuilt in train_eval.ipynb
        meta = {"r_off": r_off, "c_off": c_off, "crop": cfg["crop_size"]}
        G_nb = NB["scene_labels"](df, sid, meta, water, cfg)
        G_pk = sarship.scene_labels(df, sid, r_off, c_off, cfg["crop_size"], water)
        for k in G_nb:
            assert_same(G_nb[k], G_pk[k], f"{sid}:{k}")
        # background maps as recomputed from the cache in train_eval.ipynb (no Two-Param std map)
        vh16 = vh_db.astype(np.float16)
        B_nb = NB["background_maps"](vh16, cfg)
        B_pk = sarship.background_maps(np.nan_to_num(vh16.astype(np.float32), nan=cfg["nan_fill_db"]), cfg, with_std=False)
        for k in ["vh_clean", "ca_bg", "os_bg"]:
            assert_same(B_nb[k], B_pk[k], k)
        # candidates, labels, chips, features
        a = sarship.algo_table(S, cfg)["Hollow OS-CFAR"]
        pts = sarship.extract_centroids(sarship.detect(S, a, cfg["ref_low_T_db"], cfg), S["water_mask"], cfg)
        ev = G_pk["eval_vessels"]
        for x, y in zip(NB["label_candidates"](pts, S, ev, 20.0), sarship.label_candidates(pts, S, ev, 20.0)):
            assert_same(np.asarray(x), np.asarray(y))
        vv = vh_db + rng.normal(0, 1, vh_db.shape).astype(np.float32)
        c_nb, c_pk = NB["make_chips"](vh_db, vv, pts), sarship.make_chips(vh_db, vv, pts)
        assert_same(c_nb, c_pk, "chips")
        f = c_pk.astype(np.float32)
        assert_same(NB["chip_features"](f), sarship.chip_features(f), "features")
        for p, g in sarship.matched_pairs(pts, G_pk["gt_all"], 20.0):
            assert (p, g) in NB["matched_pairs"](pts, G_pk["gt_all"], 20.0)


def test_metrics_identical():
    rng = np.random.default_rng(1)
    for _ in range(200):
        pred = rng.uniform(0, 100, (rng.integers(0, 15), 2))
        gt = rng.uniform(0, 100, (rng.integers(0, 15), 2))
        ig = rng.uniform(0, 100, (rng.integers(0, 5), 2))
        assert NB["evaluate_predictions"](pred, gt, ig, 20.0) == sarship.evaluate_predictions(pred, gt, ig, 20.0)
        k, n = int(rng.integers(0, 50)), int(rng.integers(0, 50))
        assert NB["wilson_ci"](min(k, n), n) == sarship.wilson_ci(min(k, n), n)
    # paired bootstrap: the notebook version reads per-scene counts from a global table
    scenes = [f"s{i}" for i in range(12)]
    rows = [{"system": s, "scene_id": sc, "tp": int(rng.integers(0, 30)), "fp": int(rng.integers(0, 20)),
             "fn": int(rng.integers(0, 20))} for s in ["A", "B"] for sc in scenes]
    NB["counts"], NB["SCENES"] = pd.DataFrame(rows), scenes
    A = NB["per_scene_array"]("A")
    B = NB["per_scene_array"]("B")
    assert NB["paired_bootstrap"]("A", "B") == sarship.paired_bootstrap(A, B)
