> **P1 稽核修訂（2026-12-13）**：trial 分項統計見
> OPTUNA_TRIAL_COUNTS.md（1035 總列 = 882 COMPLETE + 118 timeout
> PRUNED 計費 + 17 不合法 + 18 zombie 不計費；cache hit 無紀錄）。
> MAE-loss 結論限定：本報告與 STAGE_CONCLUSION 中「MAE loss
> 不適合此雙目標、之後不用再試」僅適用於本次搜尋條件——TPE 在
> 擴大空間中自行抽 loss，每組 MAE-loss 完成僅 17–23 次 vs
> RMSE-loss 59–72 次（best-of-N 不對等），且 MAE-loss trial 的
> timeout 率較高（38/228）。未做同預算、同參數的 loss 對照，
> 不能推論 MAE loss 在其他條件（如專門調參、不同 iterations
> 上限）下也不適合。54.5529 是 validation 上挑出的最佳值，
> 不是已確認的泛化分數。

# Optuna 100 — expanded tuning, Top 10 (validation only)

**WARNING — adaptive overfitting:** 1000 counted valid trials on the same 3,111-row validation set WILL adaptively overfit it. A 100-trial best is NOT a proven improvement over its parent without a paired bootstrap vs that parent, and it must not be cited as a generalisation gain. Q16 target 41.12; best before this run 55.9466 (G19-09 t7).

**Method:** no-sandbox run (user-approved 2026-12-11), copy repo only, serial fits (1.5 shared CPUs, /output symlink race). Resumed 8-trial studies for G19-09/G20-03/G20-06/G10-09; fresh for the rest. TPE seed 410, n_startup 4, no pruner, 180 s fit timeout (timeout -> TrialPruned, recorded, and counts toward the 100). Expanded space: iterations 300-3000, depth 4-10, lr 0.008-0.12 log, l2 1-35 log, random_strength 0-5, subsample 0.65-1.0, loss_function [RMSE, MAE], bootstrap_type [Bayesian, Bernoulli, MVS], grow_policy [SymmetricTree, Depthwise, Lossguide], boosting_type [Ordered, Plain].
**Counting (user-approved 2026-12-12):** each candidate runs to 100 counted valid trials. Trials killed mid-fit (zombie RUNNING, e.g. VM replaced) are re-enqueued with their exact original params and marked FAIL; FAIL zombies do not count. PRUNED trials whose failure was a CatBoost invalid-combo error (17 in G19-09 before the fix) do not count and are topped up. The trials column below is counted valid / total rows, so total can exceed 100.
**Warm start (user-approved 2026-12-13):** after the first four candidates completed, their top-10 RMSE-loss trials had converged (depth 8-10, iterations ~2400 median, lr ~0.029, subsample ~0.85, Bernoulli dominant, grow_policy only Depthwise/Lossguide). The remaining six candidates (G20-06+H1 onward) each get 5 seed trials enqueued first — the four completed candidates' best params plus the pooled-median config — counted toward their 100, search space unchanged. They are therefore NOT pure-TPE comparable to the first four, and the seeds were selected on validation, adding to adaptive overfitting.
**MAE loss is a protocol change** vs fixed RMSE CatBoost: MAE-loss trials are flagged and ranked separately below; do not mix them into the RMSE ranking.
**Dimension history:** trials 0-7 = 6 dims (original inner loop); G19-09 trial 8 = 9 dims (loss/bootstrap/grow_policy added, no boosting_type); later trials = 10 dims (boosting_type [Ordered, Plain] added 2026-12-12, existing trials NOT restarted) until the conditional-space fix later on 2026-12-12 (user-approved, to stop wasting trials on invalid combos: Bayesian bootstrap rejects subsample, Ordered boosting rejects Depthwise/Lossguide). After the fix, Bayesian trials have no subsample param and Depthwise/Lossguide trials have no boosting_type param (effective boosting_type=Plain, recorded in user_attrs.effective_params), so len(params) is 8-10 depending on the branch taken.

Replacements (recorded): G20-06 counted once (draft listed it twice); E2-G03-12/E2-G02-10 dropped as separate candidates — feature-identical to G20-06, tuning them would duplicate that study; B1 G19-08/G16-08 (77/76 MAE) dropped, replaced by distinct B2 G19-02/G20-04/G20-01/G20-02 and G20-06+H1+H2.

Secondary metrics (RMSE, R2) are recorded for every trial in summary.json (metrics.overall.rmse / .r2) and in each trial-*/metrics.json; the best-trial table below lists them for the best overall trial of each candidate. User request 2026-12-12: always report RMSE and R2 alongside MAE.

| candidate | trials (counted valid / total) | best overall (RMSE-loss) | best overall (MAE-loss) | best P90-P99 | RMSE / R2 of best RMSE-loss trial | prev 8-trial best |
|---|---|---|---|---|---|---|
| G19-09 | 100 / 128 | [54.774937181851804, 168.55608995654978] | [55.411721925833156, 175.09692740300832] | [55.108857876168045, 167.6429057792217] | 139.70 / 0.4897 | 55.9466 |
| G20-03 | 100 / 100 | [55.266792446461444, 170.58972557622144] | [55.66429461896666, 178.92136628375016] | [55.532559501509255, 166.45171159825867] | 141.14 / 0.4791 | 55.9903 |
| G20-06 | 100 / 100 | [55.13907288570718, 166.32413797568216] | [55.64793915224727, 172.37997141991943] | [55.13907288570718, 166.32413797568216] | 139.10 / 0.4940 | 56.0244 |
| G10-09 | 100 / 100 | [55.579344032075156, 168.30542747577175] | [56.31903141101493, 175.35149156602878] | [55.6465849832493, 167.5492225798194] | 140.64 / 0.4828 | 56.4544 |
| G20-06+H1 | 100 / 100 | [54.552939308995605, 168.1831519892616] | [54.86911145840342, 173.84472981130858] | [55.37231521813817, 164.81192446668487] | 139.39 / 0.4919 | 56.7125 |
| G20-06+H1+H2 | 100 / 102 | [54.61584144214722, 167.82998981192347] | [55.14124537158737, 172.14715168288782] | [55.59553130062557, 166.23317605976484] | 139.51 / 0.4911 | 56.8083 |
| G19-02 | 100 / 101 | [54.916413013016566, 171.1740925258577] | [55.75327829120999, 172.3747273363194] | [55.01898681559705, 166.09222364195622] | 138.30 / 0.4999 | 57.1379 |
| G20-04 | 100 / 102 | [55.38877571734356, 170.74434095804227] | [56.205053521601116, 175.59234019945316] | [55.71951916320557, 166.36579353788323] | 139.63 / 0.4902 | 57.3324 |
| G20-01 | 100 / 101 | [54.867411575602794, 168.99173893893604] | [55.69795105251239, 172.43727653857832] | [55.11090203798369, 166.4331819735699] | 139.28 / 0.4927 | 57.2639 |
| G20-02 | 100 / 101 | [54.73540387405903, 166.22928903733256] | [55.78291455138394, 174.60533458879297] | [55.69963532530527, 165.51818449179922] | 140.36 / 0.4848 | 57.2939 |

Updated: 2026-12-13 09:26 UTC. Output: runs-nosandbox/optuna-100/.
