"""Matching, metrics and confidence intervals used by the benchmark and CNN evaluations."""
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist


def wilson_ci(k, n, z=1.96):
    """Wilson score interval for a proportion k / n."""
    if n == 0:
        return 0.0, 0.0
    p = k / n
    denom = 1.0 + z ** 2 / n
    center = (p + z ** 2 / (2.0 * n)) / denom
    half = z * np.sqrt(p * (1.0 - p) / n + z ** 2 / (4.0 * n ** 2)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def evaluate_predictions(pred, target_gt, ignore_gt, max_dist=20.0):
    """One-to-one (Hungarian) matching within max_dist pixels.

    Predictions near an 'ignore' object (labelled non-vessel or low confidence) are not counted as
    false alarms. Returns tp, fp, fn, precision, recall, f1.
    """
    if len(pred) == 0:
        return 0, 0, len(target_gt), 0.0, 0.0, 0.0
    if len(target_gt) == 0:
        return 0, len(pred), 0, 0.0, 0.0, 0.0
    d = cdist(pred, target_gt)
    p_idx, g_idx = linear_sum_assignment(d)
    matched = {p for p, g in zip(p_idx, g_idx) if d[p, g] <= max_dist}
    rest = [i for i in range(len(pred)) if i not in matched]
    ignored = 0
    if rest and len(ignore_gt) > 0:
        ignored = int((cdist(pred[rest], ignore_gt).min(axis=1) <= max_dist).sum())
    tp, fp = len(matched), len(rest) - ignored
    fn = len(target_gt) - tp
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return tp, fp, fn, prec, rec, f1


def matched_pairs(pred, gt, max_dist):
    """Same matching as evaluate_predictions; returns the (prediction index, ground-truth index) pairs."""
    if len(pred) == 0 or len(gt) == 0:
        return []
    d = cdist(pred, gt)
    p_idx, g_idx = linear_sum_assignment(d)
    return [(p, g) for p, g in zip(p_idx, g_idx) if d[p, g] <= max_dist]


def eval_both(S, pts, cfg):
    """Scores against all evaluated vessels and against HIGH-confidence vessels only."""
    md_ = cfg["match_distance_px"]
    return (evaluate_predictions(pts, S["gt_all"], S["ig_all"], md_),
            evaluate_predictions(pts, S["gt_high"], S["ig_high"], md_))


def print_table(title, rows):
    """rows: list of (name, (tp, fp, fn, precision, recall, f1))."""
    print(title)
    print("-" * 104)
    print(f"{'OPERATING POINT':<36}| {'TP':<4}| {'FP':<5}| {'FN':<4}| {'PRECISION (95% CI)':<22}| {'RECALL (95% CI)':<22}| F1")
    print("-" * 104)
    for name, (tp, fp, fn, prec, rec, f1) in rows:
        pl, ph = wilson_ci(tp, tp + fp)
        rl, rh = wilson_ci(tp, tp + fn)
        print(f"{name:<36}| {tp:<4}| {fp:<5}| {fn:<4}| {prec*100:5.1f}% ({pl*100:4.1f}-{ph*100:4.1f})  "
              f"| {rec*100:5.1f}% ({rl*100:4.1f}-{rh*100:4.1f})  | {f1*100:5.1f}%")
    print()


def f1_from(tp, fp, fn):
    return 2 * tp / (2 * tp + fp + fn) if tp else 0.0


def paired_bootstrap(A, B, n_boot=1000, seed=42):
    """Pooled-F1 difference of system A minus system B with a paired scene-level bootstrap.

    A, B: arrays of shape (n_scenes, 3) with per-scene (tp, fp, fn), rows in the same scene order.
    Returns the point estimate and the 2.5th and 97.5th percentiles of the resampled differences.
    """
    A, B = np.asarray(A), np.asarray(B)
    point = f1_from(*A.sum(0)) - f1_from(*B.sum(0))
    rng = np.random.default_rng(seed)
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        s = rng.integers(0, len(A), len(A))
        diffs[i] = f1_from(*A[s].sum(0)) - f1_from(*B[s].sum(0))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return point, lo, hi
