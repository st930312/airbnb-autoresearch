# 可重現產物盤點（ARTIFACT_INVENTORY）

盤點日期：2026-12-13。範圍：`~/workspace/airbnb-autoresearch-prepared/`（下稱 prepared/），
旁及 stage 分支設定與本地 venv。**未跑訓練、未讀 valid_y/test_y 內容、未下載新資料、
未重跑補齊任何遺失產物。** valid_y/test_y 的 hash 只引用既有 manifest，未重新計算。
prepared/ 總量約 8.68 GB；`model.cbm` 共 998 個、`metrics.json` 997 個、
`predictions.json` 30 個、`study.sqlite` 20 個（兩輪 Optuna 各十組）。

## 1. 資料與 manifest

| 產物 | 位置 | 大小 (bytes) | SHA-256 | 狀態 |
|---|---|---:|---|---|
| 原始 listings | `new_york_listings_2024.csv` | 4,442,976 | `f36152cb80f24e8ab321f7d66de56d3cee29c5879adeb340237aa0826963fafd` | 存在，與 manifest `input.raw` 一致 |
| split 定義 | `split_ids.csv` | 427,840 | `be7967f139b97bef8db2e021ea4ab36e8c6cc5299bf3eeecb5df8fafb39bf09e` | 存在，與 manifest `input.split` 一致 |
| manifest | `prepared/manifest.json` | 744 | `b704fd9263a23618a4dc7bf7e50c5a6646d735633a261e7d235da5ae356cd9d9` | 存在；counts train 14,531 / valid 3,111 / test 3,111 / excluded 5 |
| train | `prepared/train.csv` | 3,124,721 | `3146d11d4d09d330aa6f98457fee8b50820a393ba49e2b424fc0ea3445f3e1ca` | 存在，與 manifest 一致 |
| valid_X | `prepared/valid_X.csv` | 650,743 | `53f2cb3c6213ea4d54d31094b3da8759b76595c1cebcaf059a127da1fde48dbd` | 存在，與 manifest 一致 |
| test_X | `prepared/test_X.csv` | 652,559 | `f47ea90816dd16b8d5606059bb09a9e10283254f5e4d17ffe5da890e5153744e` | 存在，與 manifest 一致（只驗 hash，未用於評估） |
| valid_y / test_y | `prepared/valid_y.csv`（60,355）/ `prepared/test_y.csv`（60,695） | — | 只引用 manifest：valid_y `f2c804ed…b52ad`、test_y `6ac2411e…e427` | 檔案存在；本盤點未讀內容、未重算 hash |
| B1 / B2 基準紀錄 | `prepared/B1.json` / `prepared/B2.json` | 5,349 / 5,350 | `9127ca20…03e2f2` / `49f8feba…6e4d` | 存在 |
| baseline 模型 | `baseline/B1-run1/model.cbm`（13,722,656）、`baseline/B2-run1/model.cbm`（7,409,472） | — | 未算（大檔） | 存在；**B0-run1 只有 metrics.json，無 model.cbm** |

> ⚠️ 既成事實註記：GitHub `main` 已有使用者先前明確同意上傳的完整 CSV（含 test）。
> 此與 reviewer「CSV 不上公開 GitHub」的建議衝突，**待使用者決定**；本盤點不刪除、不更動。

## 2. Optuna study 與 trial metrics

### 2.1 Optuna 100×10（`runs-nosandbox/optuna-100/`，十組齊全）

每組皆有 `study.sqlite` + `summary.json` + 逐 trial 目錄（`model.cbm` + `metrics.json`）。

| 組 | summary trials | COMPLETE/PRUNED/FAIL | trial 目錄數 | study.sqlite bytes / SHA-256 前16 | summary.json bytes / 前16 | 全組大小 |
|---|---:|---|---:|---|---|---:|
| G10-09 | 100 | 86/14/0 | 100 | 409,600 / `2464fe6dbddf4267` | 218,303 / `409f52ae65d7df54` | ~941 MB |
| G19-02 | 101 | 87/13/1 | 101 | 417,792 / `9d87e89c91d94e46` | 227,100 / `6f5acded69303297` | ~856 MB |
| G19-09 | 128 | 93/24/11 | 128 | 483,328 / `b5f654f4919ec5e6` | 253,196 / `13e54799e095cdd8` | ~875 MB |
| G20-01 | 101 | 82/18/1 | 101 | 417,792 / `b9cf5acbd28c9659` | 222,792 / `c0d0b82fc1c9f2ce` | ~541 MB |
| G20-02 | 101 | 85/15/1 | 101 | 413,696 / `29ce19418198e61d` | 224,844 / `4e29e6e67e523458` | ~893 MB |
| G20-03 | 100 | 91/9/0 | 100 | 405,504 / `4da511ca42d98a91` | 224,421 / `d3faddefeb5117e7` | ~433 MB |
| G20-04 | 102 | 92/8/2 | 102 | 421,888 / `0bd30d0ef9fa3c4f` | 230,997 / `d26a8ef3dd23833c` | ~492 MB |
| G20-06 | 100 | 86/14/0 | 100 | 405,504 / `010f1a0f90d93725` | 221,748 / `f770e83fefc71e2d` | ~505 MB |
| G20-06+H1 | 100 | 93/7/0 | 100 | 417,792 / `23fc3c43ebbe8014` | 230,936 / `6e4c247009f985e1` | ~775 MB |
| G20-06+H1+H2 | 102 | 87/13/2 | 102 | 413,696 / `f446ce45ce8f3de9` | 228,147 / `24ba4e141535c42e` | ~637 MB |

註：summary trials >100 者含續跑種子（前 8 次）與 FAIL/PRUNED；有效 100 次的口徑見
`OPTUNA_100_REPORT.md`。兩個 trial 有 model 無 metrics：
`G10-09/trial-88`、`G20-06+H1+H2/trial-30`（疑中斷殘留，summary 內仍有紀錄）。

### 2.2 第一輪 Optuna（`runs-nosandbox/optuna/`）

十組（G01-02、G02-02、G10-04、G10-08、G10-09、G16-08、G19-08、G19-09、G20-03、G20-06）
各有 `study.sqlite`（皆 131,072 bytes）+ `summary.json` + 8 個 trial 目錄；
`frozen.json`（25,563 bytes，SHA-256 `5164d96b…eb04cd`）記錄 paired 凍結候選與 baseline。

### 2.3 Frozen genome / effective params

- **特徵 genome**：每組 `summary.json` 的 `candidate.features`（完整 operator 清單）+
  `candidate.branch/prev_best/resume_from`；第一輪另有 `optuna/frozen.json`。
- **超參數**：`summary.json` 每 trial `params`（含 loss_function；種子 trial 無此欄）；
  每 trial `metrics.json` 另有 `config`（實際傳入 CatBoost，含 random_seed=42、
  thread_count=2、boosting_type 等補齊欄）與 `effective_config`（CatBoost 回報的完整生效設定），
  以及 `prediction_hash`、`model_hash`、`input_hashes`、protocol/threshold hash。
- **十組最佳彙總** `configs/optuna100_best.json`：**不在 prepared/**；存在於
  GitHub `experiments/stage-2026-12-13` 分支 `configs/`，本地副本
  `~/workspace/stage-2026-12-13-push/configs/optuna100_best.json`
  （13,393 bytes，SHA-256 `8dab523e609e4b1979dfb93d8ec6f67f0ce18f63edec8181256b1df0aca2106e`）。
  其中 `user_attrs` 為空物件——條件式搜尋空間的 effective_params 未寫入此彙總檔，
  須回 trial `metrics.json` 的 `config/effective_config` 查（資訊未遺失，只是分散）。

## 3. Pareto / 最佳候選模型（model.cbm 存在性）

以下皆存在（`runs-nosandbox/optuna-100/<組>/trial-<NN>/model.cbm`，附 metrics.json）：

| 候選 | trial | model.cbm bytes | 備註 |
|---|---|---:|---|
| G20-06+H1（主 base） | 22 | 13,914,808 | 全域最佳 54.5529/168.1832 |
| G20-06+H1 | 82 | 16,267,104 | Pareto 高價端 55.3723/164.8119（t82 屬此組，非 G20-02） |
| G20-02 | 52 | 14,350,672 | 平衡點 54.7354/166.2293 |
| G19-02 | 70 / 80 | 24,722,232 / 23,579,344 | t70 整體最佳組內；t80 為外部實驗第三 base |
| G19-09 | 124 | 13,963,776 | 續跑編號 |
| G20-01 | 3 | 19,525,256 | 種子 |
| G20-06 | 64 | 3,900,088 | |
| G20-03 | 35 | 7,579,288 | |
| G20-04 | 0 | 13,779,040 | 種子 |
| G10-09 | 34 | 19,544,028 | 5 特徵組 |
| G20-06+H1+H2 | 61 | 11,582,204 | |

配對消融模型亦在：`runs-nosandbox/paired/{G19-02,G20-06}/model.cbm`
（5,907,724 / 5,979,972）+ `paired.json`（12,836，SHA-256 `66e0fa75…41bb`）；
`ablation-top/` 28 個 LOO/parent/minimal-core 模型皆有 model+metrics+predictions。

## 4. Validation 逐筆預測

- **有**：`ablation-top/` 28 份 + `h1_h2_oof/validation_G20-06_H1{,_H2}/predictions.json` 2 份，
  合計 30 份 `predictions.json`（皆為固定參數/消融跑，非 Optuna 調參跑）。
- **沒有（遺失/未產出）**：Optuna 兩輪（optuna/、optuna-100/）與 paired 皆**無逐筆預測檔**，
  只有 `metrics.json` 內的彙總 metrics 與 `prediction_hash`。逐筆預測理論上可由保存的
  model.cbm 對 valid_X 推論重建並以 prediction_hash 驗證，但本盤點未執行、亦不宣稱已重建。

## 5. OOF 預測與 fold manifest

- **OOF 預測存在**：`h1_h2_oof/{G20-06,G20-06_H1,G20-06_H2,G20-06_H1_H2}.json`
  （各 ~570 KB，SHA-256 前16 依序 `54a91120c59784fe`、`c877d15137df1447`、
  `dc7c4a4ab196e907`、`b5af5e9882b7efe3`），含 `oof_pred`（14,531 筆）、`ids`、
  `oof_mae/oof_n/oof_bias`、ops 清單。
- **fold manifest 不存在**：OOF json 無 fold 欄、無逐 fold 模型/metrics；
  fold 定義只存在程式碼：`~/workspace/airbnb-autoresearch-copy/core/exploration_worker.py`
  的 `partition()`（`fold_group` = lat/lon 四捨五入 4 位 + GROUP_FIELDS 其餘欄的 digest，
  前 15 hex 位 mod 5，grouped 設計使近同房源同 fold），驅動腳本
  `~/workspace/airbnb-autoresearch-copy/h1_h2_oof.py`（copy 工作區未追蹤檔，
  prepared/h1_h2_oof/ 內只有 validation 腳本）。fold 可由程式確定性重算，
  但「id→fold」對照表本身未保存——屬可重建但未凍結的產物。
- 探索期 OOF 診斷：`runs-nosandbox/exploration/oof-diagnostics.json` 存在；
  E1–E3 共 112 個 `worker.json` + `archive.sqlite`（413,696 bytes）及逐 run snapshot 在，
  但**探索期無任何 model.cbm**（0 個），只有 metrics/worker 紀錄。

## 6. 外部資料與特徵表

- `external/` 十族 + airbnb_alt 原始檔與各族 `SOURCE.md` 齊全，`external/MANIFEST.md`
  （7,139 bytes，SHA-256 `516c0e61…e9`）含逐檔大小與 hash 前12；總量約 149 MB。
- `external_features/` 三份特徵表（train 3.1 MB、valid/test 各 667 KB）、
  `columns.json`（1,086，SHA-256 `5a13f336…6ac6ce0`）、
  `build_external_features.py`（15,196，SHA-256 `f0393a44…f95056e7`）、
  `FEATURE_LINKAGE_REPORT.md`（含三表 SHA-256）皆存在。DOF 兩欄全缺值佔位（見 protocol 文件）。
- 已知未保留（刻意或缺口）：ACS 全國 .dat 原始檔未留（只留篩選 CSV）、
  AB_US_2023 全檔抽 NYC 後刪除、HF 同快照副本刪除（洩漏）、PLUTO 與 ZCTA 邊界檔未下載。

## 7. 環境版本

| 項目 | 版本/狀態 |
|---|---|
| Python | 3.12.3（venv `~/workspace/airbnb-autoresearch-venv`） |
| catboost / optuna | 1.2.10 / 4.6.0（pyproject 有 pin：`catboost==1.2.10`、`optuna[benchmark]==4.6.0`） |
| numpy / scipy / pandas | 2.5.5 / 1.18.1 / 3.1.2（**pyproject 未 pin**，dependencies 為空；只靠 venv 現況） |
| lock 檔 | `uv.lock` 存在於 repo 與 copy 工作區，prepared/ 內無 |
| 執行條件 | metrics.json 記 thread_count=2、random_seed=42、CPU；OS/CPU 型號無紀錄檔 |
| 程式版本 | repo 本地在 experiments/merged（a0fba2a）；copy 工作區有未提交修改（t4 shim、agent_exploration、h1_h2_oof.py 未追蹤）——無沙箱跑的實際程式狀態未凍結成 commit，靠 stage 分支的 patch/腳本間接保存 |

## 8. 遺失 / 缺口清單（如實列，未補齊）

1. Optuna 兩輪 + paired 的 validation 逐筆預測（只有 hash 與彙總 metrics）。
2. OOF fold manifest（id→fold 對照、逐 fold 模型與 metrics）；fold 定義僅在 copy 程式碼。
3. 探索期 E1–E3 與 B0 的 model.cbm（只有 worker/metrics 紀錄）。
4. `configs/optuna100_best.json` 不在 prepared/（在 stage 分支與本地 stage-push 副本）。
5. `user_attrs.effective_params` 未寫入最佳彙總（分散在各 trial metrics.json）。
6. 兩個 trial 有 model 無 metrics（G10-09/trial-88、G20-06+H1+H2/trial-30）。
7. 環境未完整凍結：numpy/scipy/pandas 未 pin、prepared/ 無 lock/requirements、
   無 OS/CPU 紀錄；copy 工作區修改未 commit。
8. 外部 join 缺口：PLUTO（DOF 無法連結）、ZCTA 邊界（Zillow 以最近 block 近似）、
   ACS 全國原始 .dat、AB_US 全檔（刻意刪除，hash 有紀錄）。

## 9. 建議保存位置

| 類別 | 建議 | 理由 |
|---|---|---|
| 程式碼、設定、frozen genome、optuna100_best.json、fold 定義、特徵定義 | GitHub experiments 分支 | 小、可 diff、可重現核心 |
| 報告（本文件、protocol、design、stage conclusion） | Drive + experiments 分支各一份 | 查核與版本並存 |
| study.sqlite（20 個，各 ~0.4 MB）、summary.json、OOF json、manifest、external SOURCE/MANIFEST | Drive（必要產物）；summary/manifest 小檔亦可進 experiments 分支 | 重現搜尋軌跡所需，體積小 |
| Pareto/最佳候選 model.cbm（§3 約 12 個，合計 ~190 MB） | Drive | 二進位大檔，不進 git |
| 全部 trial model.cbm（998 個、prepared 總量 8.68 GB 主因） | 本地保留或 Drive 冷存；不建議全上傳 | 可由 study+參數重跑，保存成本高於價值；至少保留 §3 候選 |
| 原始/切分 CSV、valid_y/test_y、外部原始大檔 | **不上公開 GitHub**（reviewer 建議）；Drive 私人保存。main 上既有 CSV 為使用者先前同意之既成事實，是否移除待使用者決定，本盤點不動 | 標籤隔離與授權 |
| test 相關任何產物 | 只由保管角色持有（見 EXTERNAL_EXPERIMENT_DESIGN.md §6） | test 隔離 |

## 10. 原始 Airbnb 資料採集時間推斷（只用 train）

證據（train.csv 14,531 筆，`last_review` 無缺值）：

- `last_review` 最大值 **2024-01-05**，且 2024 年僅 425 筆全落在 1/1–1/5
  （153、125、74、49、24，逐日遞減如截斷尾巴）；2023-12 有 2,717 筆（約 88/日），
  2024-01-01–05 約 85/日，與 12 月日均一致後驟停——典型的快照截斷形狀。
- 分布逐月爬升（2023-08: 1,063 → 09: 1,685 → 10: 1,601 → 11: 1,995 → 12: 2,717），
  與 Local Law 18 執法（2023-09）後存續房源近期評論集中一致；中位數 2023-09-19、
  P90 2023-12-18、P99 2024-01-03。
- `license` 欄已含 OSE-STRREG 註冊號與 Exempt/No License 分類（train: No License 12,313、
  Exempt 1,489），此欄位體系為 LL18（2023-09 執法）之後的 Inside Airbnb 格式。
- 既有報告旁證：`AIRBNB_ALT_SOURCES.md` 判定 HF 副本與本資料同快照「約 2024-01」，
  AB_US_2023（last_review 最大 2023-03-06）為其前約 10 個月。
- 檔案 metadata 無幫助：本地檔案時間皆為 2026-12-11 下載/prepare 時間，非採集時間。

**推斷：實際快照約在 2024-01-05 至 2024-01-06 前後**（last_review 截斷於 1/5，
採集通常在最後評論日當日或次日）。不確定性：±數日到約兩週——評論發表有延遲、
房源上下架與價格更新時間不一，快照也可能分批抓取；但「2024 年 1 月上旬」以外
（如 2024 年中）與 last_review 截斷形狀不相容，可排除。後續 protocol 以
**2024-01-05** 為 point-in-time 基準日，凡發布日在其後者一律歸回溯敏感度。
