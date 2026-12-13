> **P1 稽核修訂（2026-12-13）**：數字核對結果——OOF 整體 H1 −0.53
> （70.8287→70.2961）、Private room −1.31（61.1887→59.8816）、
> validation H1-only −0.18（56.8973→56.7125）與本檔表格一致。
> 呈現缺口：本檔未記載 OOF 配對區間與逐折結果，「95% 區間
> [0.36, 0.71] 不跨 0、5 折皆改善」出現在 STAGE_CONCLUSION，
> 無法由本檔產物驗證，引用時須註明來源不在本報告；validation
> −0.18 在本檔是未配對點比較（配對區間跨 0 的證據來自
> ABLATION_TOP.md 拿掉 H1 的 LOO：+0.185 [−0.169, +0.509]）。
> H2 結論修正見檔末修訂段。

# H1 / H2 OOF test + single validation trial — G20-06 parent

Date: 2026-12-11. Code: `~/workspace/airbnb-autoresearch-copy` (experiments/merged
a0fba2a; only `core/t4.py` no-sandbox shim + `core/agent_exploration.py` H1/H2
operators differ from the original repo — original repo untouched, no push).
Method: train-only 5-fold grouped OOF (`core.exploration_worker.partition`),
CatBoost fixed config, log1p target. Script:
`~/workspace/airbnb-autoresearch-copy/h1_h2_oof.py`. No validation/test was
used for OOF; validation was used once, for one config only (see below).
All scores are MAE in USD unless stated.

## OOF results (train, n=14,531)

| Config | Overall | Private room (n=6,146) | mn30 Entire (n=7,110) | large_long_mega (n=1,967) | Entire (n=8,092) | Bias (all) | Seconds |
|---|---|---|---|---|---|---|---|
| G20-06 | 70.8287 | 61.1887 | 74.3448 | 46.6382 | 75.2840 | -31.59 | 298.5 |
| G20-06+H1 | 70.2961 (-0.5326) | 59.8816 (-1.3071) | 74.3532 (+0.0084) | 46.7129 (+0.0747) | 75.3206 (+0.0366) | -31.38 | 302.8 |
| G20-06+H2 | 70.7379 (-0.0908) | 61.0858 (-0.1029) | 74.3410 (-0.0038) | 46.2081 (-0.4301) | 75.2183 (-0.0657) | -31.47 | 324.9 |
| G20-06+H1+H2 | 70.2095 (-0.6192) | 59.7999 (-1.3888) | 74.3058 (-0.0390) | 46.1897 (-0.4485) | 75.2166 (-0.0674) | -31.31 | 234.2 |

Decision rule (pre-set): keep a config if it cuts OOF MAE by >0.5 USD overall
or >2 USD in its target cohort, without hurting overall.
- H1: passes overall (-0.53), target cohort Private room -1.31 (below the
  >2 bar, but the largest cohort gain seen). No cohort hurt materially.
- H2 alone: fails — overall -0.09, target cohort large_long_mega -0.43.
- H1+H2: best overall (-0.62) and best Private room (-1.39) and best
  large_long_mega (-0.45); no cohort hurt. Winner by OOF.

## Validation — ONE trial only: G20-06+H1+H2 (branch B2)

Run via `core.inner_loop.fit` in the no-sandbox copy.
Output: `~/workspace/airbnb-autoresearch-prepared/h1_h2_oof/validation_G20-06_H1_H2/`
(`metrics.json`, `model.cbm`, `predictions.json`).

| | Overall MAE | P90–P99 MAE | RMSE | R² | Bias (overall / P90–P99) | pred_hash |
|---|---|---|---|---|---|---|
| G20-06 (reproduced earlier) | 56.8973 | 172.2006 | 143.5483 | 0.4612 | -20.05 / -145.74 | 9d4e6919… |
| G20-06+H1+H2 | 56.8083 | 171.2978 | 143.7637 | 0.4596 | -19.44 / -142.09 | 6fea3ea1… |
| Delta (new − old) | **-0.0890** | **-0.9029** | +0.2154 | -0.0016 | +0.61 / +3.65 | — |

Paired bootstrap on validation: NOT possible from saved artifacts —
`core.inner_loop.fit` does not save the G20-06 prediction set (only its
hash), and re-running G20-06 for a second validation trial was out of
scope ("one validation trial, and only that config"). The -0.09 overall
delta is far smaller than the paired-ablation noise seen earlier
(G19-02 vs G20-06: delta -0.2406, 95% CI [-0.538, +0.046]), so it
should be treated as a small, directionally consistent gain, not a
proven improvement. The -0.90 high-price gain is likewise modest
against the P90–P99 paired CI width (~±2–3 USD).

## Verdict

- **H1 (bath privacy) — KEEP, modest.** OOF: overall -0.53, Private room
  -1.31. Validation (combined with H2): overall -0.09, P90–P99 -0.90.
  Real, small, and in the predicted direction/cohort. Not a breakthrough.
- **H2 (operator regime) — KEEP only as an additive, kill standalone.**
  Alone it fails the OOF bar (overall -0.09). In combination it adds
  -0.09 overall and -0.45 in its target cohort over H1 alone, with no
  harm. Do not run H2 on its own.
- **Combined G20-06+H1+H2 — new validation best so far, by a small
  margin:** 56.8083 / 171.2978 vs G20-06 56.8973 / 172.2006, and vs
  Optuna best G19-09 trial 7 (55.9466 / 171.9660) it is still worse on
  overall MAE but better on P90–P99 MAE. Q16 target 41.12 is still
  15.69 away. Do NOT claim this closes the gap.

## Caveats

- No-sandbox run (user-approved): isolation was NOT enforced; worker code
  only reads `/input/train.csv` and `/input/valid_X.csv`, fingerprints and
  hashes matched, but this is not a protocol-compliant sandbox reproduction.
- OOF MAE (~70.8) is much larger than validation MAE (~56.9) because the
  grouped 5-fold partition puts near-identical listings in one fold and
  each fold model trains on ~11.6k rows, not 14.5k — OOF is for
  *comparing* configs, not for estimating validation MAE.
- H3–H5 were NOT tested, per the recommendation to stop if H1/H2 did not
  cut OOF MAE for their target cohorts. H1 did (modestly); H3–H5 remain
  untested hypotheses.

## H1-only validation (single trial, user-approved 2026-12-11 23:43 CST)

Run: `~/workspace/airbnb-autoresearch-prepared/h1_h2_oof/validate_h1_only.py`
(`core.inner_loop.fit`, branch B2, fixed CatBoost config, log1p), in the
no-sandbox copy. Output:
`~/workspace/airbnb-autoresearch-prepared/h1_h2_oof/validation_G20-06_H1/`
(metrics.json, model.cbm, predictions.json). Protocol/threshold/input
hashes match the G20-06 reproduction.

| Config | Overall MAE | P90–P99 MAE | RMSE | R² | Bias | pred_hash |
|---|---|---|---|---|---|---|
| G20-06 (reproduced) | 56.8973 | 172.2006 | 143.5483 | 0.4612 | -20.05 | 9d4e6919… |
| G20-06+H1 ONLY | **56.7125** | **171.7705** | 143.6269 | 0.4606 | -19.68 | b44413ba… |
| G20-06+H1+H2 (joint, earlier) | 56.8083 | 171.2978 | 143.7637 | 0.4596 | -19.44 | 6fea3ea1… |

H1-only vs G20-06 (unpaired — see note): overall −0.1848, P90–P99 −0.4301.
Private-room cohort, H1-only: MAE 38.9707 (n=1,344), bias −15.28.
Other cohorts, H1-only: Entire 70.0339 (n=1,699), Shared 73.4315 (n=49),
Hotel 77.3863 (n=19).

Paired bootstrap (2000 draws, per-row |error| difference) H1-only vs
joint H1+H2, same 3,111 validation rows: overall +0.0958 favouring
H1-only, 95% CI [−0.181, +0.372] — crosses zero; Private room −0.0505,
CI [−0.303, +0.209] — crosses zero. H1-only and the joint run are
statistically indistinguishable on validation; the joint run's slightly
better P90–P99 (171.30 vs 171.77) is within noise.

Note on pairing vs G20-06: no per-row G20-06 validation predictions were
saved (only metrics.json/model.cbm in runs-nosandbox/paired/G20-06/), so
no paired bootstrap vs G20-06 is possible without re-running G20-06,
which was explicitly not done. The −0.18 overall delta vs G20-06 is
therefore an unpaired point comparison, not a paired result.

Verdict: H1 is a real but small win. OOF said Private-room −1.31; on
validation the overall gain is −0.18 and the H1-only vs joint difference
is noise. H2 adds nothing measurable on validation either (joint ≈
H1-only). Keep H1 as a candidate feature (G20-06+H1: 56.71 / 171.77),
drop H2. This does not close the Q16 gap (target 41.12; best remains
Optuna G19-09 trial 7 at 55.95 / 171.97).

## P1 修訂段（2026-12-13）：H2 結論限定

原文有兩種強度：Verdict 段「KEEP only as an additive, kill
standalone」與文末「drop H2」，後者過強，修正如下：

- H2 standalone（G20-06+H2）OOF 整體 −0.09、目標子群 −0.43，
  未達預設門檻，**standalone 暫停**，不再單獨投入。
- 但 **H1+H2 保留為 Pareto 候選**：OOF 整體 −0.62、Private
  −1.39、large_long_mega −0.45 皆為四組最佳；validation
  56.8083 / 171.2978 高價優於 H1-only 的 171.7705；Optuna
  100×10 中 G20-06+H1+H2 t61（54.6158 / 167.8300）與 t64
  （54.6501 / 167.7107）都在 Pareto 前緣上，整體僅比主 base
  t22 差 0.06、高價較好。
- 不宣稱 H2 在所有組合下無效：現有證據只測了 G20-06 父代、
  固定參數 OOF 與 validation 單點；H2 與其他特徵組／調參參數
  的交互作用尚未實測。
