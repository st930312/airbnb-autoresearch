> **P1 稽核修訂（2026-12-13）**：原文數據與表格不變，僅修正結論措辭
> 強度。原因：(1) Verdict 段「Proven effective」把單一父代、單一超參數
> 設定下配對區間不跨 0 寫成已證明有效，過強；(2) 同段「No P90–P99 CI
> excludes zero for any feature」與上方表格矛盾——G20-06+H1 父代拿掉
> `agent_stay_tier_v1` 的 P90–P99 Δ +1.825、95% CI [+0.103, +3.712]
> 不跨 0；(3) 「All five」實際只列 4 個特徵；(4) minimal core 結論
> 「unproven ballast / jointly worth」超出單次對照能支持的範圍。
> 分級修正與最小特徵集差異表見檔末「P1 修訂段」。歷史原文保留在
> 修訂段引文中可追溯。

# Paired leave-one-feature-out ablation of the top models

Date: 2026-12-11. Validation only, no test.
Code: `~/workspace/airbnb-autoresearch-copy` (experiments/merged a0fba2a;
only `core/t4.py` no-sandbox shim + H1/H2 operators in
`core/agent_exploration.py` differ from the original repo — original repo
untouched, no push). No-sandbox run (user-approved 2026-12-11): isolation
was NOT enforced; worker code only reads `/input/train.csv` and
`/input/valid_X.csv`; protocol/threshold/input hashes matched everywhere,
but this is not a protocol-compliant sandbox reproduction.
Driver: `~/workspace/airbnb-autoresearch-prepared/ablation-top/run_loo.py`;
per-fit outputs: `~/workspace/airbnb-autoresearch-prepared/ablation-top/<parent>/minus-<feature>/`
(`metrics.json`, `model.cbm`, `predictions.json`).

## Method

- Parents refit first to regenerate predictions (Optuna trial dirs saved
  no `predictions.json`). Both parents reproduced exactly:
  G19-09 trial 7: 55.9466 / 171.9660, pred_hash `a416c118…` (hash match);
  G20-06+H1: 56.7125 / 171.7705, pred_hash `b44413ba…` (hash match).
- Each parent's own hyperparams held fixed for all its LOO fits, so a
  delta is the feature, not the tuning:
  - G19-09 trial 7 (tuned): iterations 1100, depth 8, lr 0.05399,
    l2 5.966, random_strength 2.184, subsample 0.7649.
  - G20-06+H1 (fixed config): iterations 1000, depth 6, lr 0.03, l2 5,
    random_strength 1, seed 42, RMSE loss, log1p target, thread_count 2.
- 25 fits total (2 parents + 11 + 13 LOO), 0 failures, ~20 min.
  G19-09 fits ~60–67 s each; G20-06+H1 fits ~35–37 s each.
- Paired bootstrap: 2000 draws, seed 201, on per-row absolute-error
  difference (removed − parent); positive delta = removing the feature
  made MAE worse, i.e. the feature was helping. Same 3,111 validation
  rows for every comparison. Private-room cohort n=1,344;
  P90–P99 cohort n=286 (price 306–999 USD).

## Parent feature lists and set differences

Common core (8 features, in all of G19-09, G20-03, G20-06, G20-06+H1):
`numeric_bedrooms`, `rating_confidence`,
`agent_borough_stay_share_residual_v1`, `agent_density_20_v1`,
`agent_extra_beds_v1`, `agent_property_from_title_v1`,
`agent_review_age_cap_v1`, `agent_stay_tier_v1`.

| Model | Features (11–13) | Unique vs the others |
|---|---|---|
| G19-09 (Optuna t7, 55.9466 / 171.9660) | core 8 + `agent_recent_date_v1`, `agent_cell_license_mix_v1`, `agent_license_interaction_v1` | `recent_date`, `license_interaction` |
| G20-03 (Optuna t6, 55.9903 / 173.3581) | core 8 + `agent_recent_date_v1`, `agent_reviews_capacity_v1`, `agent_cell_license_mix_v1` | `reviews_capacity` in place of `license_interaction` |
| G20-06 (fixed, 56.8973 / 172.2006) | core 8 + `agent_recent_established_v1`, `agent_reviews_capacity_v1`, `agent_cell_license_mix_v1`, `drop_raw_minimum_nights` | `recent_established`, `drop_raw_minimum_nights`; lacks `recent_date`, `license_interaction` |
| G20-06+H1 (fixed, 56.7125 / 171.7705) | G20-06 + `agent_bath_privacy_v1` | `bath_privacy` (H1) |
| E2-G03-12 (56.6492 / 173.2636) | **identical to G20-06** (same 12 operations, incl. `drop_raw_minimum_nights`) | none — see note below |

Note on E2-G03-12: its `operations` list in
`runs-nosandbox/exploration/G3.json` is byte-for-byte the G20-06 list,
and the exploration worker uses the same fixed CatBoost config, yet its
reported validation MAE (56.6492) differs from the G20-06 reproduction
(56.8973) by 0.25. That gap cannot be attributed to any feature — it
must come from a pipeline-path difference (exploration worker vs
`t4_worker` matrices/schema handling). Do not cite E2-G03-12 as evidence
that any feature helps; its LOO was not run, per the task.

## LOO results — G19-09 trial 7 (parent 55.9466 / 171.9660, Private-room MAE 38.76)

Ranked by paired overall delta (removed − parent; + = feature was helping).

| Removed feature | MAE after removal | Overall Δ [95% CI] | P90–P99 Δ [95% CI] | Private-room Δ [95% CI] |
|---|---|---|---|---|
| `numeric_bedrooms` | 56.4108 | **+0.464 [+0.050, +0.898]** | +2.016 [−1.318, +5.176] | −0.030 [−0.489, +0.402] |
| `agent_recent_date_v1` | 56.4017 | **+0.455 [+0.043, +0.869]** | +1.007 [−2.146, +4.242] | +0.129 [−0.251, +0.507] |
| `agent_review_age_cap_v1` | 56.3847 | +0.438 [−0.018, +0.912] | +1.636 [−1.608, +4.855] | −0.182 [−0.644, +0.281] |
| `agent_stay_tier_v1` | 56.3535 | +0.407 [−0.010, +0.834] | +1.911 [−1.106, +4.904] | −0.273 [−0.713, +0.151] |
| `agent_property_from_title_v1` | 56.3417 | +0.395 [−0.190, +0.999] | +2.013 [−2.207, +6.187] | −0.313 [−0.941, +0.320] |
| `rating_confidence` | 56.3147 | +0.368 [−0.112, +0.826] | +0.679 [−2.879, +4.011] | +0.213 [−0.255, +0.700] |
| `agent_density_20_v1` | 56.3133 | +0.367 [−0.060, +0.793] | +1.150 [−1.740, +4.166] | +0.013 [−0.406, +0.442] |
| `agent_borough_stay_share_residual_v1` | 56.0799 | +0.133 [−0.287, +0.595] | +1.110 [−2.342, +4.438] | −0.016 [−0.443, +0.409] |
| `agent_license_interaction_v1` | 56.0707 | +0.124 [−0.311, +0.553] | +2.223 [−1.012, +5.653] | −0.081 [−0.465, +0.305] |
| `agent_cell_license_mix_v1` | 56.0689 | +0.122 [−0.270, +0.524] | +0.825 [−2.259, +4.206] | −0.316 [−0.718, +0.084] |
| `agent_extra_beds_v1` | 56.0309 | +0.084 [−0.318, +0.485] | +0.907 [−1.926, +3.891] | −0.234 [−0.666, +0.178] |

## LOO results — G20-06+H1 (parent 56.7125 / 171.7705, Private-room MAE 38.97)

| Removed feature | MAE after removal | Overall Δ [95% CI] | P90–P99 Δ [95% CI] | Private-room Δ [95% CI] |
|---|---|---|---|---|
| `agent_property_from_title_v1` | 57.0508 | +0.338 [−0.139, +0.829] | +1.012 [−1.985, +4.273] | −0.203 [−0.792, +0.367] |
| `agent_stay_tier_v1` | 57.0432 | **+0.331 [+0.066, +0.610]** | **+1.825 [+0.103, +3.712]** | +0.241 [−0.059, +0.608] |
| `rating_confidence` | 57.0344 | +0.322 [−0.028, +0.670] | +1.004 [−1.051, +3.061] | +0.380 [−0.056, +0.900] |
| `agent_review_age_cap_v1` | 56.9700 | +0.258 [−0.065, +0.579] | +1.127 [−1.433, +3.714] | −0.029 [−0.361, +0.294] |
| `agent_cell_license_mix_v1` | 56.9355 | +0.223 [−0.102, +0.551] | +1.433 [−0.732, +3.549] | +0.332 [−0.061, +0.762] |
| `agent_density_20_v1` | 56.9329 | +0.220 [−0.074, +0.548] | +1.591 [−0.677, +3.871] | +0.306 [−0.035, +0.686] |
| `agent_bath_privacy_v1` (H1) | 56.8973 | +0.185 [−0.169, +0.509] | +0.430 [−1.642, +2.532] | **+0.605 [+0.052, +1.152]** |
| `agent_borough_stay_share_residual_v1` | 56.8728 | +0.160 [−0.140, +0.481] | +1.484 [−0.525, +3.467] | +0.369 [−0.047, +0.856] |
| `drop_raw_minimum_nights` | 56.8046 | +0.092 [−0.180, +0.355] | +0.843 [−1.193, +2.930] | +0.111 [−0.173, +0.393] |
| `agent_reviews_capacity_v1` | 56.7691 | +0.057 [−0.196, +0.327] | +0.395 [−1.537, +2.438] | +0.129 [−0.153, +0.430] |
| `numeric_bedrooms` | 56.7600 | +0.048 [−0.257, +0.322] | +1.226 [−1.127, +3.548] | +0.113 [−0.143, +0.392] |
| `agent_extra_beds_v1` | 56.7337 | +0.021 [−0.235, +0.273] | +0.442 [−1.436, +2.323] | +0.081 [−0.164, +0.331] |
| `agent_recent_established_v1` | 56.6380 | −0.075 [−0.324, +0.156] | +0.276 [−1.387, +1.985] | +0.077 [−0.201, +0.334] |

Consistency check: removing H1 from G20-06+H1 reproduces G20-06
exactly — 56.8973 / 172.2006, pred_hash `9d4e6919…`. The pipeline is
deterministic and the H1 effect is isolated cleanly.

## Verdict

**較強證據 (paired 95% CI does not cross zero in one parent/config — see P1 修訂段 for grading; 原標題 Proven effective):**
1. `agent_stay_tier_v1` — proven in the fixed-config parent
   (+0.331 overall, +1.825 P90–P99, both CIs above zero) and borderline
   in the tuned parent (+0.407, CI [−0.010, +0.834]). The single most
   consistent feature across both parents.
2. `numeric_bedrooms` — proven in the tuned parent (+0.464, CI above
   zero); near-zero in the fixed parent (+0.048) — its value is
   hyperparam-dependent, not universal.
3. `agent_recent_date_v1` — proven in the tuned parent (+0.455, CI above
   zero). It is also the feature that distinguishes G19-09 from G20-06;
   G20-06's `recent_established` is not a substitute (see below).
4. `agent_bath_privacy_v1` (H1) — proven for its target cohort only:
   Private-room Δ +0.605, CI [+0.052, +1.152]; overall Δ +0.185 with a
   CI crossing zero. Keep it as a Private-room feature, not as an
   overall driver.

**Likely helping, not proven (large point delta, CI just crosses zero):**
`agent_review_age_cap_v1` (+0.44 / +0.26 in the two parents),
`agent_property_from_title_v1` (+0.40 / +0.34 — largest point delta in
the fixed parent), `rating_confidence` (+0.37 / +0.32),
`agent_density_20_v1` (+0.37 / +0.22). All four point the same way in
both parents; none is proven alone. Except stay_tier in the fixed-config
parent (+1.825, CI [+0.103, +3.712]), no P90–P99 CI excludes zero —
the other high-price deltas (+1 to +2) are inside noise (n=286).
（P1 修正：原文誤寫 All five 且宣稱所有高價區間跨 0。）

**Noise / droppable:**
- `agent_extra_beds_v1` (+0.084 / +0.021) — smallest positive delta in
  both parents; droppable.
- `agent_cell_license_mix_v1` (+0.122 / +0.223), `agent_license_interaction_v1`
  (+0.124), `agent_borough_stay_share_residual_v1` (+0.133 / +0.160) —
  small, CIs wide and crossing zero.
- `agent_reviews_capacity_v1` (+0.057) and `drop_raw_minimum_nights`
  (+0.092) — small; the drop's earlier paired gain (−0.24, CI
  [−0.538, +0.046]) is not reproduced as a clean LOO effect here.
- `agent_recent_established_v1` — removing it *improves* overall MAE
  (−0.075, CI [−0.324, +0.156]). It is the only feature whose removal
  helps; candidate to drop first. It is also the G20-06-only feature
  that replaced `recent_date` — that swap looks like a mistake in
  hindsight.

**What this means for the top models:** G19-09's edge over G20-06
(55.95 vs 56.90) is mostly the tuned hyperparams, not the feature list —
the two feature sets differ by only 3 features, and of those only
`recent_date` is proven. A minimal proven core would be
`numeric_bedrooms`, `rating_confidence`, `stay_tier`,
`review_age_cap`, `property_from_title`, `density_20`, `recent_date`,
plus H1 for Private rooms. Everything else in the 11–13 feature lists
is unproven ballast. Q16 target 41.12 is still 14.8 away from the best
model; no single feature in this ablation is worth more than ~0.5 MAE,
so no LOO result here closes the gap.

## Minimal proven-core test (2026-12-12, appended)

Question: does dropping the "ballast" help? Minimal core = the 8 features
from the verdict above: `numeric_bedrooms`, `rating_confidence`,
`agent_stay_tier_v1`, `agent_review_age_cap_v1`,
`agent_property_from_title_v1`, `agent_density_20_v1`,
`agent_recent_date_v1`, `agent_bath_privacy_v1` (H1). Dropped vs the
parents: `agent_borough_stay_share_residual_v1`, `agent_extra_beds_v1`,
`agent_cell_license_mix_v1`, `agent_license_interaction_v1`,
`agent_recent_established_v1`, `agent_reviews_capacity_v1`,
`drop_raw_minimum_nights`.
Method: one validation fit per hyperparameter setting, same no-sandbox
copy, same fixed evaluator (B2/log1p, thresholds 125/306/999, hashes
matched). Driver:
`ablation-top/minimal-core/run_minimal_core.py`; comparison script
`ablation-top/minimal-core/compare_minimal_core.py` (paired bootstrap,
2000 draws, seed 201). Outputs:
`ablation-top/minimal-core/minimal-core-fixed/` and
`ablation-top/minimal-core/minimal-core-tuned/` (`metrics.json`,
`model.cbm`, `predictions.json`). Validation only, no test.

| Config | Overall MAE | P90–P99 MAE | RMSE | R² | Bias | Private-room MAE (n=1,344) | pred_hash |
|---|---|---|---|---|---|---|---|
| G19-09 trial 7 (tuned, 11 feats) | 55.9466 | 171.9660 | — | — | — | 38.7634 | a416c118… |
| G20-06+H1 (fixed, 13 feats) | 56.7125 | 171.7705 | 143.6269 | 0.4606 | −19.68 | 38.9707 | b44413ba… |
| G20-06 (fixed, 12 feats) | 56.8973 | 172.2006 | 143.5483 | 0.4612 | −20.05 | — | 9d4e6919… |
| **Minimal core, fixed** | **57.2637** | **174.5151** | 145.9038 | 0.4434 | −20.02 | 39.8506 | 45724a44… |
| **Minimal core, tuned** | **56.2520** | **173.9983** | 143.4044 | 0.4623 | −19.51 | 38.9067 | e6d1129d… |

Paired bootstrap (delta = other-parent MAE − minimal-core MAE;
positive = minimal core better):
- Fixed core vs G20-06+H1: overall −0.5512, 95% CI [−1.0824, −0.1241]
  (significantly worse); Private-room −0.8799, CI [−1.8122, −0.1750].
- Fixed core vs G19-09-t7: overall −1.3171, CI [−2.0339, −0.6520].
- Tuned core vs G19-09-t7: overall −0.3053, CI [−0.9295, +0.2557]
  (point worse, CI crosses zero); Private-room −0.1432, CI [−1.2559, +0.7318].
- Tuned core vs G20-06+H1: overall +0.4606, CI [−0.2821, +1.1520]
  (point better, CI crosses zero) — but its P90–P99 is worse
  (173.9983 vs 171.7705), so no clean win on either objective.

Verdict（P1 修訂措辭，原：dropping the ballast does NOT help）: **目前測試的最小核心配置未優於完整配置，暫保留完整組；互補貢獻需更嚴格對照。**
The fixed core is significantly worse than its own parent
(G20-06+H1, −0.55, CI excludes zero); the tuned core is worse than
its parent (G19-09, −0.31) and only ties G20-06+H1 on overall while
losing on high-price MAE. The individually "unproven" features are
jointly worth ~0.3–0.55 MAE: single-feature LOO understates their
contribution because the remaining features compensate for one removal,
but removing all of them at once removes that compensation. Do NOT
adopt the minimal core; keep the full G19-09 / G20-06+H1 feature sets.
Q16 target 41.12 is still 14.8 away from the best model (55.9466).

## P1 修訂段（2026-12-13）：證據分級與最小特徵集差異

原文矛盾位置（修訂前行號）：「Proven effective」標題在 Verdict 段首
（原第 102 行）；「No P90–P99 CI excludes zero for any feature」在
「Likely helping」段（原第 122–124 行），與 G20-06+H1 表格中
stay_tier P90–P99 +1.825 [+0.103, +3.712] 矛盾，已就地修正。
「All five」應為 four，已修正。

分級（區分父代／超參數／子群；所有 Δ 皆 validation 配對 bootstrap，
父代僅兩個：G19-09 t7 調參版、G20-06+H1 固定參數版）：

- **較強證據**（至少一父代配對區間不跨 0，但未跨父代一致）：
  `agent_stay_tier_v1`（固定版整體 +0.331 [+0.066, +0.610]、高價
  +1.825 [+0.103, +3.712]；調參版 +0.407 [−0.010, +0.834] 邊界）；
  `numeric_bedrooms`（僅調參版 +0.464 [+0.050, +0.898]，固定版
  +0.048 跨 0，屬超參數相依）；`agent_recent_date_v1`（僅調參版
  +0.455 [+0.043, +0.869]，固定版父代根本沒有此特徵）；
  `agent_bath_privacy_v1` H1（僅 Private room 子群 +0.605
  [+0.052, +1.152]，整體 +0.185 跨 0）。
- **方向一致、證據不足**（兩父代點估計同向、區間皆跨 0）：
  `agent_review_age_cap_v1`、`agent_property_from_title_v1`、
  `rating_confidence`、`agent_density_20_v1`，以及點估計較小的
  `agent_borough_stay_share_residual_v1`、`agent_cell_license_mix_v1`、
  `agent_extra_beds_v1`。
- **無明確改善**：`agent_license_interaction_v1`（僅調參版 +0.124
  跨 0）、`agent_reviews_capacity_v1`（+0.057 跨 0）、
  `drop_raw_minimum_nights`（+0.092 跨 0）、
  `agent_recent_established_v1`（拿掉反而 −0.075，區間跨 0；
  只能說在此父代/參數下無明確改善，不能宣稱普遍有害）。
- **尚未實測**：上述特徵在調參後參數（如 t22）下的 LOO、在 train
  OOF 下的 LOO、兩兩交互作用、minimal core 自行調參後的表現、
  B2 同條件對照。現有 LOO 只測兩個父代各一組超參數。

### 最小核心 8 與完整組差異表

注意兩個「8」不同：common core 8 是四個父代的交集；minimal core 8
是 Verdict 挑的組合，含 `recent_date` 與 H1、不含
`borough_stay_share_residual` 與 `extra_beds`。

| 特徵 | minimal core 8 | G19-09（11） | G20-06+H1（13） |
|---|---|---|---|
| numeric_bedrooms | ✓ | ✓ | ✓ |
| rating_confidence | ✓ | ✓ | ✓ |
| agent_stay_tier_v1 | ✓ | ✓ | ✓ |
| agent_review_age_cap_v1 | ✓ | ✓ | ✓ |
| agent_property_from_title_v1 | ✓ | ✓ | ✓ |
| agent_density_20_v1 | ✓ | ✓ | ✓ |
| agent_recent_date_v1 | ✓ | ✓ | ✗（改用 recent_established） |
| agent_bath_privacy_v1 (H1) | ✓ | ✗ | ✓ |
| agent_borough_stay_share_residual_v1 | ✗ | ✓ | ✓ |
| agent_extra_beds_v1 | ✗ | ✓ | ✓ |
| agent_cell_license_mix_v1 | ✗ | ✓ | ✓ |
| agent_license_interaction_v1 | ✗ | ✓ | ✗ |
| agent_recent_established_v1 | ✗ | ✗ | ✓ |
| agent_reviews_capacity_v1 | ✗ | ✗ | ✓ |
| drop_raw_minimum_nights | ✗ | ✗ | ✓ |

修正後結論：目前測試的最小核心配置（固定參數 57.2637、借用調參
參數 56.2520）未優於完整配置（G19-09 55.9466、G20-06+H1
56.7125），暫保留完整組。原文「individually unproven features are
jointly worth ~0.3–0.55 MAE」是把整組差異歸因於互補貢獻的推論；
minimal core 並未自行調參、也未做逐步移除對照，互補貢獻需更
嚴格對照（如 core 自行調參、或分批移除）才能成立，現階段只能
說「整組移除變差」，不能量化每個被移除特徵的聯合價值。
