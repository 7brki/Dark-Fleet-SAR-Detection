"""Candidate chips, training labels and hand-crafted chip features (CNN stage)."""
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

CHIP = 64               # chip size in pixels
CLIP_DB = (-35.0, 5.0)  # dB range mapped to [0, 1]


def make_chips(vh_db, vv_db, centres):
    """64 x 64 VH + VV chips (unfiltered dB) around each centre, edge-padded with the clip minimum.
    Returns float16 array (n, 2, 64, 64) scaled to [0, 1]."""
    h = CHIP // 2
    lo, hi = CLIP_DB
    stack = np.stack([np.nan_to_num(vh_db, nan=lo), np.nan_to_num(vv_db, nan=lo)])
    stack = np.pad(np.clip(stack, lo, hi), ((0, 0), (h, h), (h, h)), constant_values=lo)
    out = np.empty((len(centres), 2, CHIP, CHIP), dtype=np.float16)
    for k, (r, c) in enumerate(centres):
        r, c = int(round(r)) + h, int(round(c)) + h
        out[k] = ((stack[:, r - h:r + h, c - h:c + h] - lo) / (hi - lo)).astype(np.float16)
    return out


def label_candidates(pts, S, eval_df, max_dist):
    """1 = matched vessel, 0 = clean negative, -1 = excluded from training (with a reason).

    eval_df: the evaluated vessels in the same order as S["gt_all"] (for label source and confidence).
    """
    n = len(pts)
    lab = np.zeros(n, dtype=int)
    reason, src, conf = [""] * n, [""] * n, [""] * n
    if n and len(S["gt_all"]):
        d = cdist(pts, S["gt_all"])
        p_idx, g_idx = linear_sum_assignment(d)
        for p, g in zip(p_idx, g_idx):
            if d[p, g] <= max_dist:
                lab[p] = 1
                src[p] = str(eval_df.iloc[g]["source"])
                conf[p] = str(eval_df.iloc[g]["confidence"])
        near_vessel = d.min(axis=1) <= max_dist
    else:
        near_vessel = np.zeros(n, dtype=bool)
    near_ignore = ((cdist(pts, S["ig_all"]).min(axis=1) <= max_dist) if (n and len(S["ig_all"]))
                   else np.zeros(n, dtype=bool))
    for i in range(n):
        if lab[i] == 1:
            continue
        if near_ignore[i]:
            lab[i] = -1
            reason[i] = "near_ignore_object"
        elif near_vessel[i]:
            lab[i] = -1
            reason[i] = "near_vessel_unmatched"
    return lab, reason, src, conf


def chip_features(Xc):
    """11 hand-crafted features per chip (input: chips scaled to [0, 1], shape (n, 2, 64, 64))."""
    db = Xc * 40.0 - 35.0                                  # back to dB
    vh, vv = db[:, 0], db[:, 1]
    core = (slice(None), slice(28, 37), slice(28, 37))     # 9 x 9 around the candidate
    core15 = (slice(None), slice(25, 40), slice(25, 40))
    ring = np.zeros((64, 64), bool)
    ring[12:53, 12:53] = True
    ring[22:43, 22:43] = False
    vh_peak, vv_peak = vh[core].max(axis=(1, 2)), vv[core].max(axis=(1, 2))
    vh_ring, vv_ring = vh[:, ring], vv[:, ring]
    vh_rmed, vv_rmed = np.median(vh_ring, axis=1), np.median(vv_ring, axis=1)
    n_bright = (vh[core15] > (vh_rmed + 5.0)[:, None, None]).sum(axis=(1, 2))
    return np.column_stack([vh_peak, vv_peak, vh[core].mean(axis=(1, 2)), vv[core].mean(axis=(1, 2)),
                            vh_rmed, vv_rmed, vh_ring.std(axis=1), vh_peak - vh_rmed, vv_peak - vv_rmed,
                            vh_peak - vv_peak, n_bright])
