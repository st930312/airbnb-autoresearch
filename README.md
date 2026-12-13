# 階段結論與復現入口（2026-12-13）

> 本章節是給接手復現的 agent／人類的入口。原始 README 全文保留在本章節之後。
> 完整報告在 Google Drive「Airbnb AutoResearch」資料夾（STAGE_CONCLUSION_2026-12-13.md 等）；
> 程式碼與最佳參數在分支 `experiments/stage-2026-12-13`（commit `8a0a8ef`）。
> **test 尚未開封，不要開。** 所有分數都是 validation（3,111 筆）。

## 簡易結論

- **重現**：原始實驗數字全部對上。B2（log1p baseline）整體 MAE 58.7430 / P90–P99 高價 MAE 180.1518；G20-06 56.8973 / 172.2006（prediction_hash 對上）；原 Optuna 最佳 G19-09 trial 7 為 55.9466 / 171.9660；E1–E3 最佳 E2-G03-12 56.6492 / 173.2636。
  - **無沙箱偏差（必讀）**：復現環境的 seccomp 擋住 `unshare -Urn bwrap --proc /proc`，沙箱步驟跑不了，經使用者同意改無沙箱執行（隔離未執行、valid_y/test 在硬碟上讀得到，worker 程式只讀 train/valid_X）。所以這是「無沙箱重現」，**不可稱為符合 protocol 的沙箱重現**。shim 只以 patch 保存於 stage 分支 `docs/no_sandbox_t4.patch`，repo 的 `core/t4.py` 未被覆蓋。
- **新特徵 H1/H2**（直接讀 train 提出的假設）：H1 `agent_bath_privacy_v1`（從 name 解析共用／私人浴室）成立但小幅——train 5 折 OOF 整體改善 0.53、Private room 改善 1.31（區間不跨 0）；validation 整體 56.8973 → 56.7125。不是突破。H2 大型長租業者 OOF 改善 0.09、區間跨 0，**已殺掉**。H3/H4/H5 未測。
- **消融**：Top 組逐一移除特徵，真正證明有效的只有 4 個，各最多值約 0.5 MAE：`agent_stay_tier_v1`、`numeric_bedrooms`、`agent_recent_date_v1`、`agent_bath_privacy_v1`（只對 Private room）。`agent_recent_established_v1` 移除反而變好。最小核心 8 特徵測過（固定參數 57.2637、調參 56.2520），比原整組差，**不要精簡**。G19-09 贏 G20-06 主要靠調參，不是特徵。
- **Optuna 100×10 擴大調參**（Top 10 每組 100 次有效 trial，10 維搜尋）：最佳 **G20-06+H1 trial 22：整體 MAE 54.5529 / 高價 MAE 168.1832 / RMSE 139.39 / R² 0.4919**。MAE-loss 每組都比 RMSE-loss 差（高價差 4–8），不適合此雙目標，之後不用再試，MAE-loss 必須另排不可混比。調參前最佳 55.9466 → 54.5529 進步 1.39；Q16 目標（B2×0.70 ≈ 41.12）仍差 13.43，未達標。
- **效度提醒**：1000 次 trial 在同一份 validation 上挑選，adaptive overfitting 未除；最佳 trial 是 validation 挑出的，**不可宣稱已證明的改善**，須配對 bootstrap 與凍結後 test 才能證明。後六組用了 warm-start 種子參數（種子亦看 validation 選），與前四組純 TPE 不完全可比。

## 參數

### 最佳組 G20-06+H1 trial 22（warm seed `best_G19-09_t124`）

特徵（13 個）：`numeric_bedrooms`、`rating_confidence`、`agent_borough_stay_share_residual_v1`、`agent_density_20_v1`、`agent_extra_beds_v1`、`agent_property_from_title_v1`、`agent_review_age_cap_v1`、`agent_stay_tier_v1`、`agent_recent_established_v1`、`agent_reviews_capacity_v1`、`agent_cell_license_mix_v1`、`drop_raw_minimum_nights`、`agent_bath_privacy_v1`（H1）。

```json
{
  "iterations": 1600,
  "depth": 8,
  "learning_rate": 0.025595482283338317,
  "l2_leaf_reg": 5.238904685362265,
  "random_strength": 0.25529189149723,
  "subsample": 0.9083945832507992,
  "loss_function": "RMSE",
  "bootstrap_type": "Bernoulli",
  "grow_policy": "Depthwise",
  "boosting_type": "Plain (effective; Depthwise 不抽此維)"
}
```

分數：整體 MAE 54.5529、高價（P90–P99, n=286）MAE 168.1832、RMSE 139.39、R² 0.4919、bias -18.36。價格門檻（train）：P50 125 / P90 306 / P99 999 USD。

### 十組最佳（RMSE-loss；整體 / 高價 / RMSE / R²）

| 組 | trial | 整體 MAE | 高價 MAE | RMSE | R² |
|---|---|---:|---:|---:|---:|
| G20-06+H1 | 22 | 54.5529 | 168.1832 | 139.39 | 0.4919 |
| G20-06+H1+H2 | 61 | 54.6158 | 167.8300 | 139.51 | 0.4911 |
| G20-02 | 52 | 54.7354 | 166.2293 | 140.36 | 0.4848 |
| G19-09 | 124 | 54.7749 | 168.5561 | 139.70 | 0.4897 |
| G20-01 | 3 | 54.8674 | 168.9917 | 139.28 | 0.4927 |
| G19-02 | 70 | 54.9164 | 171.1741 | 138.30 | 0.4999 |
| G20-06 | 64 | 55.1391 | 166.3241 | 139.10 | 0.4940 |
| G20-03 | 35 | 55.2668 | 170.5897 | 141.14 | 0.4791 |
| G20-04 | 0 | 55.3888 | 170.7443 | 139.63 | 0.4902 |
| G10-09 | 34 | 55.5793 | 168.3054 | 140.64 | 0.4828 |

注意：G20-02 t52 是孤立單點（同組近鄰為零），t22 同組近鄰 7 個、較穩定。Pareto 前緣與穩定度分析見 Drive 的 BASE_STABILITY_CHECK.md。十組完整最佳參數（含 MAE-loss 另排）在 stage 分支 `configs/optuna100_best.json`，driver 在 `scripts/run_optuna100.py`、`scripts/h1_h2_oof.py`。

### 原始固定 CatBoost 參數（protocol）

iterations 1000、depth 6、learning_rate 0.03、l2_leaf_reg 5、loss RMSE、random_strength 1、seed 42、無 early stopping、target log1p（B2）。

## 用到的 CSV 清單

> **CSV 本身不上傳到這個公開 repo**（授權與 test 封存考量）。原始資料從使用者 Drive 取得，用下方 SHA-256 指紋驗證；外部資料在 Drive「Airbnb AutoResearch/external-data」，MANIFEST.md 有完整 hash。

### (a) 原始資料（Drive「Colab Notebooks」資料夾）

| 檔名 | 列數 | 說明 | SHA-256 |
|---|---:|---|---|
| `new_york_listings_2024.csv` | 20,758（22 欄） | NYC Airbnb 2024 listings，id 以字串讀 | `f36152cb80f24e8ab321f7d66de56d3cee29c5879adeb340237aa0826963fafd` |
| `split_ids.csv` | 20,758 | train 14,531 / valid 3,111 / test 3,111 / excluded 5（價格異常） | `be7967f139b97bef8db2e021ea4ab36e8c6cc5299bf3eeecb5df8fafb39bf09e` |

22 欄：id, name, host_id, host_name, neighbourhood_group, neighbourhood, latitude, longitude, room_type, price, minimum_nights, number_of_reviews, last_review, reviews_per_month, calculated_host_listings_count, availability_365, number_of_reviews_ltm, license, rating, bedrooms, beds, baths。baseline 排除 id/name/host_id/host_name/price；`split`、`note` 永不可作特徵。

### (b) prepare 產出（`core/data.py prepare` 由 (a) 產生）

| 檔名 | SHA-256 |
|---|---|
| `train.csv` | `3146d11d4d09d330aa6f98457fee8b50820a393ba49e2b424fc0ea3445f3e1ca` |
| `valid_X.csv` | `53f2cb3c6213ea4d54d31094b3da8759b76595c1cebcaf059a127da1fde48dbd` |
| `valid_y.csv` | `f2c804edfdb16e217ff39602fcb225a7247d1c96a3f67771ad2137eab62b52ad` |
| `test_X.csv` | `f47ea90816dd16b8d5606059bb09a9e10283254f5e4d17ffe5da890e5153744e` |
| `test_y.csv` | `6ac2411e346464b05ed3412d5e515a0d07cb6dcfd4194e21a7d37ba5be50e427` |

另有 `manifest.json` 記錄上述指紋與列數。**test_X/test_y 封存，不要開、不要用來挑選。** prepare 會自己建輸出目錄，事先 mkdir 會報 FileExistsError。

### (c) 外部資料十族（已下載、尚未跑特徵工程）

位置：Drive「Airbnb AutoResearch/external-data」（10 個分族子資料夾，每族資料檔 + SOURCE.md，另有 MANIFEST.md 共 43 檔）。座標可能偏移約 150m，只做距離／半徑聚合／tract 層級，不做單棟 lot join。

| 族 | 主要檔案 | 列數 | 年份類別 | 來源 |
|---|---|---:|---|---|
| ACS | `acs_2018_2022_5yr.csv`、`acs_2019_2023_5yr.csv`、`tl_2023_36_tract.zip` | 各 2,327 tract | 其他年份 | Census ACS 五年期 + TIGER/Line 2023 邊界 |
| 地鐵 | `mta_subway_entrances_exits_2024.csv`、`mta_subway_stations.csv` | 2,120 / 496 | 2024 同年 | MTA 出入口 2024 版 + 車站清單 |
| 公園水岸 | `nyc_parks_properties.geojson`、`nyc_planimetric_shoreline.geojson` | 2,061 / 413 | 現行版 | NYC Parks + Planimetric shoreline |
| NYPD 治安 | `nypd_2023.csv` | 553,468 | 其他年份 | NYPD 2023 投訴（只抓日期/類別/座標） |
| 餐廳 POI | `dohmh_restaurant_inspections_le2023.csv` | 43,418（13,581 家） | 其他年份 | NYC DOHMH 餐廳檢查 |
| 就業密度 | `ny_wac_S000_JT00_2021.csv.gz`（+2022 版、`ny_xwalk.csv.gz`） | 104,520 | 其他年份 | Census LODES WAC |
| Zillow ZORI | `zori_zip_nyc_counties.csv` | 155 ZIP | 其他年份（≤2023-12） | Zillow 租金指數（須標示來源） |
| 公車渡輪 | `mta_bus_stops_2023-12-31_slice.csv`、`nyc_ferry_gtfs.zip` | 24,980 | 其他年份 | MTA 公車站 2023 年底切片 + Ferry GTFS |
| 地標 | `lpc_designated_calendared_buildings_sites.csv` | 39,395 | 其他年份（≤2023 指定） | NYC LPC |
| DOF 交易價 | `dof_sales/{2021,2022,2023}_{borough}.xlsx`（15 檔） | 268,928 | 其他年份 | NYC DOF 年化交易（join 需 PLUTO 座標） |

Airbnb 原生來源：Inside Airbnb NYC 歷史快照是唯一能做 id 配對的原生來源，但公開版只剩近 12 個月，2023 與 2024 快照都要申請（可能付費），尚未取得。配對原則：以 id／座標配對後照原 split 切 train/valid/test；同房源同期價格本身當特徵＝洩漏禁用；聚合統計只用 train 算（或用其他年份資料算）；其他欄位與其他年份快照為事前資訊可合法使用。

## 復現步驟

環境：Python 3.12、catboost 1.2.10、optuna 4.6.0、numpy 2.5.5、scipy 1.18.1。注意 `pip install .[benchmark,tuning]` 會因 setuptools flat-layout 同時發現 core 與 configs 而失敗，直接裝 catboost 與 optuna 即可。

```bash
git clone https://github.com/st930312/airbnb-autoresearch.git
cd airbnb-autoresearch
git checkout experiments/stage-2026-12-13
python -m venv ../venv && ../venv/bin/pip install catboost==1.2.10 "optuna[benchmark]==4.6.0" numpy scipy
../venv/bin/python -m unittest discover -s tests -v   # 應 31/31 通過
```

1. 從 Drive 取得 (a) 兩檔，驗 SHA-256 後 prepare（輸出目錄不要事先建立）：

   ```bash
   ../venv/bin/python -m core.data new_york_listings_2024.csv split_ids.csv prepared
   ```

   核對 `prepared/manifest.json` 指紋與上表 (b) 一致。
2. 跑 B2 驗證數字：整體 MAE 應為 58.7430、高價 180.1518、RMSE 148.90、R² 0.4203（指令見下方原始 README 的 T3 Benchmark）。
3. 跑 Optuna driver（stage 分支 `scripts/run_optuna100.py`）：串行 fit（平行會 timeout 且輸出路徑打架）；長任務用前景分段跑（本專案實測每 20 分鐘跑 18 分鐘前景段落較穩，背景程序在 VM 被換掉時分鐘級死亡）；被中斷的 trial 必須用原參數重跑、不可跳過；不合法參數組合（Bayesian+subsample、Ordered+Depthwise/Lossguide）不計次、補跑到目標有效次數；條件式搜尋空間細節見 stage 分支 `REPRODUCE_STAGE_2026-12-13.md`。
4. 外部特徵下一步（尚未跑）：十族做特徵工程，每族對三組 base（G20-06+H1 t22、G20-02 t52、G19-02 t80）跑 train 5 折 OOF + 配對 bootstrap（共約 150 次 fit，DOF 等 PLUTO 座標），通過才跑一次 validation；結果另開 external-data protocol，與純內部特徵分開報告、不混比。原始 protocol 第二輪禁止外部資料，須明說是新 protocol。

## 給接手 agent 的注意事項

- **不要開 test**，不要用 test 挑選任何東西；凍結後才評估一次。
- 不要用 validation 挑完又宣稱已證明改善；新特徵先 train OOF、成立才碰 validation，並報整體與高價 MAE 加 RMSE、R²。
- MAE-loss 與 RMSE-loss 另排，不可混比；MAE loss 是改 protocol。
- 無沙箱結果不可稱為 protocol 合規的沙箱重現。
- 外部資料聚合只用 train 算（或用其他年份資料算），不可混入 valid/test 價格；同房源同期價格不可當特徵。
- 實驗性程式碼先放 `experiments/` 分支；GitHub 只放程式碼與設定，報告上 Drive，model／預測集／study.sqlite 留本地不進 git。

---

# Airbnb AutoResearch T0–T2

Python 3.12，Linux。Core 僅使用標準函式庫。從此目錄執行：

```bash
uv run --offline --locked python -m unittest discover -s tests -v
uv run --offline --locked python -m core.smoke /tmp/airbnb-synthetic-run
```

合成執行會寫 metrics、SQLite checkpoint、指紋 manifest，並以還原副本驗證成功結果可從快取重用。輸出目錄必須是新目錄。

資料保管者可在獨立可信環境執行 `python -m core.data RAW.csv SPLIT.csv PRIVATE_OUTPUT`。它驗證既有切割，輸出 train、valid_X、valid_y、test_X、test_y 和 SHA-256 manifest。只將 train/valid_X 授權給候選工作環境。valid_y 由 evaluator 保管，test 另行封存。核心函式介面與本機檔案分目錄本身無法限制同一身分的 Drive 權限。詳見 reports/status.md。

## T3 Benchmark

從持有 `train.csv`、`valid_X.csv`、`valid_y.csv` 與原始拆分 manifest 的可信環境執行。Benchmark 不載入 test 檔。命令需要一個全新的輸出目錄。

```bash
uv sync --locked --extra benchmark
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
timeout -k 5 600 .venv/bin/python -m core.benchmark PRIVATE_OUTPUT B0 RUNS/B0
timeout -k 5 600 .venv/bin/python -m core.benchmark PRIVATE_OUTPUT B1 RUNS/B1-run1
timeout -k 5 600 .venv/bin/python -m core.benchmark PRIVATE_OUTPUT B2 RUNS/B2-run1
```

重現性檢查分別用新目錄各重跑 B1 和 B2 一次。使用單 worker，外層排程限制總時間 45 分鐘。輸出包括指標、版本、input/schema/config/prediction fingerprints、量測及 CatBoost 模型。個別驗證列的標籤與預測不寫入檔案。

## G1/T4 固定單因子批次

Linux 執行環境需具備 `unshare`、`bwrap`、`prlimit` 與可用的 user/network namespaces。沿用 T3 鎖定的依賴。從可信評估環境先執行隔離探針，再使用新的輸出目錄執行預先登記的六次候選訓練：

```bash
uv sync --locked --extra benchmark
.venv/bin/python -m core.t4 PRIVATE_OUTPUT
.venv/bin/python -m core.t4 PRIVATE_OUTPUT --baseline T3_RUNS --output T4_RUNS
```

每次派發前保留單 worker 與固定原料，候選 worker 只收到唯讀 train、valid_X、程式與依賴；可信父程序持有評估標籤。候選程式使用封閉的三個已定義方法，輸出模型與對齊的預測。評估及紀錄由父程序執行。此入口限可信、固定程式的 T4 批次，不啟動任意候選程式、自主搜尋代理或 test 評估。

## T5 bounded feature search

```bash
.venv/bin/python -m core.t5 PREPARED T3_RUNS T5_RUNS --previous T4_RUNS --previous PILOT_R1 --previous PILOT_R2
```

The fixed search archives both MAEs, evaluates at most two generations of six
fits, and stops if a generation improves neither global best MAE by at least
USD 0.10. It ranks non-dominated fronts with crowding distance, then fills up
to two within-branch diversity wild cards. The shortlist is a validation-stage
selection for subsequent ablation and tuning. Candidate training uses the same
isolated worker and trusted evaluator as T4.

## Formal Beam search

```bash
.venv/bin/python -m core.formal_search PREPARED T3_RUNS FORMAL_RUN \
  --previous T4_RUNS --previous PILOT_R1 --previous PILOT_R2 \
  --previous T5_RUNS/generation-1
```

The controller runs 8–12 generations of 20 candidates (10 per branch).
Four isolated workers each train with the locked two-thread configuration.
Every generation keeps its proposed candidates, source fingerprints and
checkpoints. Restart with the same inputs and output directory to reuse
completed worker summaries. A partial worker batch is preserved under an
interrupted-directory suffix before retry.

The archive retains both objectives. The beam keeps overall and high-price
anchors per branch, with remaining positions filled by Pareto front rank and
crowding distance. Candidates use add/drop/swap, same-branch crossover, and
exploration. The controller tracks hypervolume using a fixed USD reference of
(100, 400). A gain below 1 USD² counts toward a three-generation stall, with
an exploratory generation before an early stop. Holdout inputs remain outside
the candidate worker.

## Agent-proposed feature iterations

```bash
.venv/bin/python -m core.agent_cycle PREPARED T3_RUNS AGENT_CYCLE_1 --round 1
.venv/bin/python -m core.agent_cycle PREPARED T3_RUNS AGENT_CYCLE_2 --round 2
```

Each reviewed operator declares its allowed raw columns in
`core/agent_features.py`. The operator receives only those columns, fits on
training data and is transformed with leave-one-out statistics for the training
rows. Validation features use the frozen train state. Round 2 incorporates
agent proposals produced after receiving the actual round 1 aggregate results.
The trusted evaluator stays responsible for labels and scoring.

### Adaptive agent trial manifests

The manifests in `configs/agent_generations/` record the proposed feature
sets, parents, prior observations and hypotheses for eight generations.
Replay an individual generation with:

```bash
.venv/bin/python -m core.agent_generation PREPARED T3_RUNS NEW_OUTPUT configs/agent_generations/01.json
```

The controller executes the reviewed manifest and records the original
proposal and the trusted evaluator's output. The next manifest was drafted
after the proposing agents received the measured prior results. Four
candidates per generation were used for this tranche.

## Branch 指路（每個結論去哪跑）

| 分支 | 內容 | 用途 |
|---|---|---|
| `main` | 本 README（階段結論、參數、CSV 清單）、`data/` 全部資料檔、`docs/EXTERNAL_RAW_ROW_MAPPING.md`、`docs/AIRBNB_ALT_SOURCES.md`、原始 T0–T5 程式碼 | 看結論、拿資料、復現入口 |
| `experiments/stage-2026-12-13`（8a0a8ef） | H1+H2 operator、`scripts/run_optuna100.py`、`scripts/h1_h2_oof.py`、`configs/optuna100_best.json`、`REPRODUCE_STAGE_2026-12-13.md`、`docs/no_sandbox_t4.patch` | **跑 Optuna 100×10、H1/H2 OOF、查最佳參數都切這個分支** |
| `experiments/h1-bath-privacy`（abd4910） | 只加 H1 operator | 只驗 H1 時用 |
| `experiments/merged`（080f287） | high-autonomy + exploration-first 合併版 | 跑原始配對消融、原 Optuna 80 次、E1–E3 |
| `experiments/high-autonomy` / `experiments/exploration-first` | 合併前兩支 | 查原始出處，不要在此開發 |

## data/ 資料與還原說明

- `data/raw/`：`new_york_listings_2024.csv`（20,758 列）、`split_ids.csv`（train 14,531 / valid 3,111 / test 3,111 / excluded 5）。
- `data/prepared/`：prepare 產出 train/valid_X/valid_y/test_X/test_y + manifest.json（SHA-256 指紋）。使用者已同意 test CSV 一併放上（homework），但**不要跑 test 評估**，等最終組凍結後一次開封。
- `data/external/`：外部十族 + airbnb_alt，每族 SOURCE.md 記來源、vintage、hash；MANIFEST.md 為總清單。
- 大檔因 connector 單批 16MiB 上限切成 `_partN`：每份重複表頭（geojson 為 features 切分），還原方式：CSV 用 `cat part1 part2 ...` 後刪重複表頭，或 pandas `pd.concat([pd.read_csv(p) for p in sorted(parts)])`；geojson 合併 features 陣列。切分原檔 hash 見各族 SOURCE.md，還原後應核對列數與 hash。
- binary 原檔（DOF xlsx、employment csv.gz、ACS tract zip、ferry GTFS zip）connector 推不了：DOF 已轉 CSV、employment WAC 已解壓切分、ferry GTFS 已解開為 txt；ACS tract zip 與 employment ny_xwalk.csv.gz 只留 SOURCE.md + hash + 下載方式，原始檔在 Drive external-data。

## Airbnb 替代來源結論

- Inside Airbnb archived（2023/2024）要申請可能付費，依使用者指示**放棄**；公開版只剩近 12 個月（2025–2026），晚於目標資料屬未來資訊，不用。
- 免費替代已下載放 `data/external/airbnb_alt/`：AB_US_2023 NYC 子集（約 2023-03，42,931 列，train id 配對率 78.2%）為首選歷史來源；AB_NYC_2019（48,895 列，配對率 27.5%）次選。詳見 `docs/AIRBNB_ALT_SOURCES.md`。
- 警告：HF 上有與目標同快照的副本（含 valid/test 同期價格），已排除勿用，見該文件。
- 外部資料 raw row 對應、切分與年份理由、聚合只用 train 的理由：見 `docs/EXTERNAL_RAW_ROW_MAPPING.md`。
