# Dark-Fleet-SAR-Detection

![tests](https://github.com/7brki/Dark-Fleet-SAR-Detection/actions/workflows/tests.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![Data](https://img.shields.io/badge/Data-Sentinel--1%20SAR-lightgrey.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)
![Status](https://img.shields.io/badge/Status-research%20prototype-orange.svg)

**Ship detection in Sentinel-1 radar images, which work at night and through clouds, built step by step toward a dark-vessel filter: finding ships that are visible on radar but do not broadcast their position over AIS.**

## Key result

On 49 labelled scenes of the [xView3-SAR](https://iuu.xview.us/) dataset (1,642 evaluated vessels):

- **The best single-stage detector, Hollow OS-CFAR, reaches F1 70.7%.** Three CFAR variants were compared, each with its threshold locked on one separate scene.
- **Adding a second classification stage raises F1 to 78.5%** (+7.8 points, 95% paired scene-level bootstrap interval +4.8 to +10.5). The second stage checks a 64 × 64 chip around each low-threshold CFAR candidate.
- **On vessels with no AIS match, recall rises from 47% to 65%.** These vessels are the closest proxy for dark vessels in the dataset.
- **A small CNN and a gradient-boosted model on 11 hand-crafted features perform the same.** The gain comes from the two-stage design, not from deep learning.

![Precision-recall curve of the two-stage system and the single-stage CFAR detectors](cnn/results/cnn_pr_curve.png)

**Status:** detection is evaluated. **The AIS step is not done yet:** the Istanbul case study still uses a random placeholder. Matching detections with real AIS data is the next step (see [Roadmap](#roadmap)).

## Repository

| Part | What it is | What is real, what is not |
|---|---|---|
| [`benchmark/`](benchmark/) | Three CFAR detectors evaluated against real xView3-SAR labels, with thresholds chosen on one scene and tested on the 49 other validation scenes | Real data, real labels, locked thresholds, pre-registered protocol. |
| [`cnn/`](cnn/) | Two-stage detection on the same 49 scenes: a low-threshold CFAR proposes candidates, a classifier keeps or rejects them | Real data, real labels, scene-grouped cross-validation, pre-registered plan. |
| [`sarship/`](sarship/) | The shared detection and evaluation code of the benchmark and CNN notebooks as one Python package, with tests | [`tests/`](tests/) load the functions from the notebooks and check that the package gives identical results. |
| [`Dark_Fleet_SAR_Detection_v2.ipynb`](Dark_Fleet_SAR_Detection_v2.ipynb) | Case study on one Sentinel-1 scene over the Istanbul Ahırkapı anchorage: download, speckle filtering, CFAR detection, land masking, and a placeholder AIS step | Detection and land masking run on real data. **The AIS step is a random placeholder**, so the "legal / dark" labels it produces carry no information. |

## Single-stage CFAR benchmark (49 scenes)

To measure detection quality, three CFAR detectors were evaluated on the [xView3-SAR](https://iuu.xview.us/) validation set. Thresholds were chosen on one calibration scene, then run unchanged on the other 49 validation scenes (1,642 evaluated vessels), following a protocol committed before those scenes were run.

| Detector (locked threshold) | Precision | Recall | F1 (pooled over 49 scenes) | Per-scene F1, median (IQR) |
|---|---|---|---|---|
| Hollow OS-CFAR (8.1 dB) | 74.0% | 67.7% | 70.7% | 66.7% (55.6-76.0) |
| 2D CA-CFAR (11.6 dB) | 76.9% | 60.3% | 67.6% | 66.7% (50.0-72.0) |
| Two-Parameter CFAR (5.5 σ) | 48.1% | 54.4% | 51.1% | 41.2% (25.0-65.5) |

- **A fixed threshold is right on average but not per scene.** The locked CA-CFAR threshold is the best single threshold over all 49 scenes, yet the best threshold of individual scenes ranges from about 5.5 to 15 dB and per-scene F1 from 11% to 96%. This also means the fixed threshold used in the Istanbul notebook is not validated for that scene.
- **An earlier two-scene version suggested CA-CFAR was better; 49 scenes show OS-CFAR ahead** (higher recall, non-overlapping confidence intervals).
- **About half of the labelled vessels (46%) fall on cells of the dataset's coarse water mask marked as land** and are not evaluated.

Full tables, confidence intervals, protocol and limitations are in [`benchmark/README.md`](benchmark/README.md).

## Two-stage detection: CFAR candidates + CNN

A low-threshold OS-CFAR (T = 5.0 dB) proposes candidates, and a small CNN classifies a 64 × 64 VH + VV chip around each one. It is trained and tested with 5-fold cross-validation grouped by scene, so no scene is used for both. The plan, decision rule and success criterion were committed before any model was trained.

| System (49 scenes, 1,642 evaluated vessels) | Precision | Recall | F1 | Recall on `manual` vessels (no AIS match) |
|---|---|---|---|---|
| Hollow OS-CFAR, T = 8.1 dB (best single stage) | 74.0% | 67.7% | 70.7% | 46.8% |
| **CFAR T = 5.0 dB + CNN** | **77.3%** | **79.7%** | **78.5%** | **64.8%** |

- **+7.8 F1 points (95% paired scene-level bootstrap interval +4.8 to +10.5).** The two-stage system finds 198 more vessels with 5 fewer false alarms. The gain holds for all six random seeds tested (+6.4 to +8.7).
- **The biggest gain is on vessels without an AIS match** (the closest proxy for dark vessels in xView3): recall rises from 47% to 65%.
- **The CNN is not what makes the difference.** Gradient-boosted trees on 11 hand-crafted chip features (brightness, contrast, VH minus VV) reach the same F1 (78.9%; the CNN minus this model is −0.4, 95% CI −2.5 to +1.4). The improvement comes from the two-stage design: a low threshold, then a second-stage classifier.

Details, secondary analyses and limitations are in [`cnn/README.md`](cnn/README.md).

## Istanbul case study: pipeline

An end-to-end run on one scene without ground truth: from finding the scene to a list of detections on water. Note that the benchmark detectors use their own window sizes and thresholds (for example CA-CFAR with a 9 × 9 guard window, a 25 × 25 background window and T = 11.6 dB), which differ from the detector in the Istanbul notebook described here (5 × 5 guard window, 15 × 15 background window, 4 dB).

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/7brki/Dark-Fleet-SAR-Detection/blob/main/Dark_Fleet_SAR_Detection_v2.ipynb)

- **Area and data:** bbox `[28.85, 40.85, 29.05, 40.95]` (Ahırkapı anchorage, Sea of Marmara), date range 2023-08-01 to 2023-08-15. The first matching Sentinel-1 RTC scene from Microsoft Planetary Computer is used (`S1A_IW_GRDH_1SDV_20230811T160002_...`).

1. **Read and convert:** VV and VH are read for the bbox window, resampled to 1000 × 1000 pixels, and converted to dB.
2. **Speckle filtering:** 3 × 3 median filter on VH. VH (cross-polarisation) is used because sea clutter is usually weaker there, so ships stand out more.
3. **Detection (CA-CFAR with guard cells, v2.1):** the background of each pixel is the mean of a ring: a 15 × 15 window minus the 5 × 5 guard window around the pixel under test (200 pixels). Pixels more than 4 dB above that ring mean are marked as detections.
4. **Clustering:** connected detection pixels are grouped, and groups with a bounding box smaller than 2 pixels are dropped.
5. **Land masking (v2.0):** the centre of each bounding box is converted from pixel coordinates to longitude/latitude (accounting for the scene CRS and the resampling factor) and tested against Natural Earth 10 m land polygons. Detections on land are removed.
6. **AIS placeholder:** each remaining detection is labelled "legal" or "dark" at random (80% / 20%). No AIS data is used.

## Istanbul results

On the default run the notebook finds **119 detections** in the anchorage area (v2.0 found 109). These are candidates, not confirmed vessels: there is no ground truth for this scene.

Detection and land masking were checked on two areas, with the v2.0 detector (no guard cells) and the v2.1 detector (guard cells):

| Area | Detector | Raw detections | Removed as land | Remaining |
|---|---|---|---|---|
| Ahırkapı anchorage (open water, default notebook run) | v2.0 | 109 | 0 | 109 |
| Ahırkapı anchorage (open water, default notebook run) | v2.1 | 119 | 0 | 119 |
| Bosphorus shoreline, bbox `[28.90, 40.95, 29.10, 41.05]` (same notebook, only the bbox changed) | v2.0 | 3,826 | 3,263 | 563 |
| Bosphorus shoreline, bbox `[28.90, 40.95, 29.10, 41.05]` (same notebook, only the bbox changed) | v2.1 | 3,990 | 3,415 | 575 |

All runs use the same Sentinel-1 scene (`S1A_IW_GRDH_1SDV_20230811T160002_...`) and were run in November 2026; the v2.0 shoreline numbers match an earlier run exactly.

With guard cells, a bright target no longer raises its own background, so more pixels pass the threshold and the detector finds more candidates (+10 in the anchorage). Without ground truth it is not known whether the extra candidates are vessels.

The shoreline run shows that the land mask removes many land-based false alarms (buildings, port structures). It does not show that the remaining 563 detections are ships.

Figures below are from the v2.0 run; the notebook itself contains the v2.1 figures.

| Median-filtered VH | CFAR detections | Random "AIS" labels (placeholder) |
| :---: | :---: | :---: |
| ![Filtered SAR Signal](https://github.com/user-attachments/assets/35258502-6944-47fb-a027-e93ad0ddd689) | ![CA-CFAR Detections](https://github.com/user-attachments/assets/c4675c32-aa17-47c0-b818-73a43082f523) | ![Random AIS labels](https://github.com/user-attachments/assets/c5b43f56-28a3-457f-a474-50608c1ae671) |

## Known limitations (Istanbul notebook)

- **Resampling distorts the grid.** The window is about 17 km × 11 km but is resampled to 1000 × 1000 pixels, so pixels are roughly 17 m × 11 m instead of the native 10 m × 10 m.
- **Coarse land mask, applied late.** Natural Earth 10 m polygons miss small structures such as piers, breakwaters and small islands, and only the box centre is tested. The mask is applied after detection rather than before it. The land polygons are also clipped to a fixed box (`[28.85, 40.90, 29.15, 41.10]`), so other areas need that box changed.
- **No ground truth.** Detections in Istanbul are not scored; the xView3 evaluations (`benchmark/` and `cnn/`) are the only quantitative evaluations in this repository.
- **The AIS step is a random placeholder** (fixed seed, so the output is repeatable). Its "AIS match / no AIS" labels carry no information.

## Roadmap

1. ~~Evaluate on more xView3 scenes~~ (done: all 49 remaining validation scenes, November 2026).
2. ~~Use a low CFAR threshold as a candidate generator and a classifier on the candidates, trained and tested on separate scenes~~ (done, November 2026: +7.8 F1 points over the best single-stage CFAR, see [`cnn/`](cnn/)).
3. **Next: real AIS fusion.** Match detections with real AIS positions on Sentinel-1 scenes over Danish waters (free historical AIS from the Danish Maritime Authority). This includes interpolating AIS tracks to the acquisition time, correcting the azimuth shift of moving ships, and masking offshore wind turbines. The result splits detections into AIS-matched and unmatched.
4. Move the shared code of the notebooks into one Python package, with a test that the results stay identical and a command-line script that turns a scene into a list of detections.
5. An end-to-end detector (a pretrained YOLO model fine-tuned on small boxes derived from the point labels), evaluated on the same 49 scenes, folds and scoring.
6. Use a higher-resolution coastline (for example OpenStreetMap water polygons) and apply the mask before detection.

## History

- **v1.0:** first pipeline. Land structures (coastline, cranes, buildings) were detected as targets and labelled as "dark vessels".
- **v2.0:** land masking with Natural Earth polygons.
- **v2.1 (November 2026):** guard cells added to the CA-CFAR detector (109 → 119 detections in the anchorage).
- **Benchmark (November 2026):** two-scene evaluation on xView3-SAR, then a pre-registered 49-scene evaluation, see [`benchmark/`](benchmark/).
- **Two-stage detection (November 2026):** CFAR candidates + CNN classifier with scene-grouped cross-validation on the same 49 scenes, see [`cnn/`](cnn/).

## The `sarship` package

```bash
pip install -e .            # from the repository root
pytest -q tests             # package vs. notebook code on synthetic scenes
```

```python
import sarship
cfg = sarship.BENCHMARK_CONFIG
points = sarship.detect_points(vh_db, water_mask, cfg, detector="Hollow OS-CFAR")  # (row, col) per candidate
```

The notebooks are kept unchanged as the record of the published results. The package holds the same functions, so new work can import them instead of copying them, and the tests check that each function gives results identical to its notebook copy.

**Speed** (one CPU core, synthetic 6000 × 6000 window, i.e. a 60 km × 60 km area at 10 m; [`scripts/time_detection.py`](scripts/time_detection.py)): CA-CFAR takes about 7 s and Hollow OS-CFAR about 117 s. The OS background is a percentile filter and is the slow part. A full Sentinel-1 IW scene is roughly 11 times larger.

## Requirements and license

Python packages are listed in [`requirements.txt`](requirements.txt) (all notebooks run on Google Colab). The tests pass with Python 3.13, numpy 2.5.3, scipy 1.18.1, pandas 3.0.5 and rasterio 1.5.2, and run on every push with Python 3.11 (GitHub Actions). Code is released under the [MIT License](LICENSE).

## Data and credits

- Sentinel-1 RTC data: Copernicus Sentinel data, accessed through Microsoft Planetary Computer.
- Land polygons: Natural Earth 10 m.
- Benchmark labels and scenes: xView3-SAR (Paolo et al., NeurIPS 2022 Datasets and Benchmarks Track).
