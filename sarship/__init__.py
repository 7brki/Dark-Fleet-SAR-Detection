"""sarship: CFAR ship detection and evaluation for Sentinel-1 SAR (xView3-SAR benchmark code).

The functions here are the ones used in the benchmark and CNN notebooks, moved into one place.
tests/test_equivalence.py checks that they give results identical to the notebook copies.
"""
from .config import BENCHMARK_CONFIG
from .cfar import background_maps, algo_table, detect, extract_centroids, detect_points
from .evaluate import (wilson_ci, evaluate_predictions, matched_pairs, eval_both, print_table,
                       f1_from, paired_bootstrap)
from .xview3 import window_offsets, read_scene_window, scene_labels, prepare_scene
from .chips import CHIP, CLIP_DB, make_chips, label_candidates, chip_features

__version__ = "0.1.0"
