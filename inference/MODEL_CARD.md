# 正式模型 Trial17 — 模型卡與推論交接

NYC Airbnb 每晚刊登價預測的正式模型：GA 外圈 genome `g8_i12` + 內圈
Optuna trial 17 超參數。Trial17 以 **train OOF** 選定（整體 MAE 64.6193 /
P90–P99 高價 MAE 165.0626），選定後才開 test 做階段報告
（52.0192 / 157.4091 / RMSE 130.59 / R² 0.5548）；test 未用於選模或調參。
Validation：50.7885 / 158.0209 / RMSE 131.78 / R² 0.5459。
不使用同一房源歷史價格作特徵。

## 模型組成（blend）

- 主模型 `model/main_model.cbm`：CatBoost，194 欄 = base 28 欄
  （原始 schema 16 欄，已 drop `minimum_nights` 原始欄 + 12 個 agent
  operator）+ detailed 五族（physical / amenities / host / booking / text，
  149 欄）+ `detailed_matched` + coord 16 欄。目標 log1p(price)，
  樣本權重 `1 + log1p(y)/log1p(999)`，seed 2024，depth 9、2600 iter。
- Base 模型 `model/base_model.cbm`：G20-06+H1 t22 參數，只用 base 28 欄，
  目標 log1p，seed 42，depth 8、1600 iter。
- Blend（genome 凍結）：`pred = 1.01 × ((1−a)×main + a×base)`，
  detailed matched 時 a = 0.10、unmatched 時 a = 0.30
  （`blend_base=0.3, blend_scope="unmatched", calib=1.01`）。
- 前處理狀態：`model/metadata.json`（genome/params、特徵清單與順序、
  類別欄索引與 train 觀察到的類別映射、缺失 token、detailed+coord 的
  全域與 room_type×borough 條件中位數填補、density/stay-share/
  reviews-capacity/cell-license 等 operator 的 train 凍結表、
  最新 last_review、已知指標與檔案 SHA-256）+
  `model/preprocessing_state.npz`（train 座標單位向量、room 代碼、
  stay flag、kmeans32 中心；供 kNN operator 使用）。

## 推論（房東定價助手入口）

相依：Python ≥3.10、numpy、catboost==1.2.10（訓練版本）。

```bash
python predict.py --input example_input.csv
python predict.py --input listings.csv --output predictions.csv
python predict.py --model-dir /path/to/model --input listings.csv
```

```python
from predict import Trial17Predictor
p = Trial17Predictor()                    # 或 Trial17Predictor(model_dir)
prices = p.predict_rows(list_of_dicts)     # list[float]，USD/晚
```

路徑可攜：模型目錄預設為 `predict.py` 同目錄下的 `model/`，可用
`--model-dir` / 建構子參數覆寫，不依賴原 VM 固定路徑。

### 輸入格式

每列一間房源，欄位分兩組（完整清單見 `metadata.json` 的
`base_schema_fields` / `detailed_columns`，範例見 `example_input.csv`）：

1. 原始房源欄（必填，缺值留空）：`id, name, neighbourhood_group,
   neighbourhood, latitude, longitude, room_type, minimum_nights,
   number_of_reviews, last_review, reviews_per_month,
   calculated_host_listings_count, availability_365,
   number_of_reviews_ltm, license, rating, bedrooms, beds, baths`。
2. Detailed 欄（149 族欄 + `detailed_matched`）：房源能在 detailed
   2019/2026 union 以 id 配對時填入（`detailed_matched=1`）；
   **新房源可整組省略**——自動視為 unmatched（`detailed_matched=0`，
   detailed 值以凍結條件中位數填補、blend 權重 a=0.30），這正是模型
   訓練/評估時 unmatched 房源走的路徑。`example_input.csv` 第三列
   即示範此情境。

注意：detailed 欄含 2019/2026 vintage 混雜與存續偏誤（matched 房源
系統性不同）；新房源走 unmatched 路徑的預期誤差高於 matched，
引用指標時須分開看（validation matched MAE 51.30 / unmatched 49.92，
但兩群價格分布不同，不可直接比）。高價房源系統性低估
（validation P90–P99 bias 約 −126 USD），定價助手應提示不確定性，
不要把點估計當建議價直接輸出給高價房源。

## 重現訓練

```bash
python train_final_model.py
```

以凍結 genome/params 在全 train 重 fit 主+base 模型、重建前處理狀態，
並以 validation 驗證重現已知數字（結果寫入 `metadata.json` 的
`refit_validation_metrics` 與 `refit_validation_pred.npz`）。
原始實驗程式：`external_features/scripts/ga_high_autonomy.py`
（`fit_predict` / `build_matrix`），genome/params 來源
`external_features/ga/ga_results.json`（`final_trial=17`）。

## 驗證紀錄

見 `validation_verification.json`：refit 後以可攜 `predict.py` 在乾淨
目錄/新 process 對 validation 全集（3,111 列）推論的指標與已知值對照，
以及 `example_input.csv` 範例輸出。

## 模型下載與檔名配置（組員接手步驟）

二進位模型檔不進 git，在 Google Drive「Airbnb AutoResearch」資料夾
（https://drive.google.com/drive/folders/194Zf0az5YiEWX0vK6aBZ43zSH6yWQZJF）。
下載後**改名**放入 `inference/model/`（`predict.py` 同目錄的 `model/`，
或以 `--model-dir` / 環境變數 `TRIAL17_MODEL_DIR` 指定其他位置）：

| Drive 檔名 | 放入位置（改名後） | 用途 |
|---|---|---|
| `trial17_main_model.cbm` | `inference/model/main_model.cbm` | 主模型 |
| `trial17_base_model.cbm` | `inference/model/base_model.cbm` | Base 模型（blend） |
| `trial17_preprocessing_state.npz` | `inference/model/preprocessing_state.npz` | 前處理/kNN 狀態 |
| `trial17_metadata.json` | `inference/model/metadata.json` | 特徵清單/填補/blend 參數（git 內已有同版，可覆寫確認一致） |

缺檔時 `predict.py` 會直接報錯並列出上述對應，不會默默用錯模型。
SHA-256 見 `BACKUP_MANIFEST_2026-12-15.md`，下載後建議核對。

## 新房源輸入規格

必填（缺了直接報錯）：`latitude`（-90–90）、`longitude`（-180–180）、
`room_type`（`Entire home/apt` / `Hotel room` / `Private room` /
`Shared room` 之一）。

其餘原始欄可留空（缺值處理與訓練一致），填了須符合型別/範圍，
`predict.py` 會逐列驗證並一次列出所有問題（exit code 2）：
`id`（任意字串，僅回填輸出）、`name`（標題，含房型/bath 資訊者佳）、
`neighbourhood_group`（Bronx/Brooklyn/Manhattan/Queens/Staten Island）、
`neighbourhood`（自由文字）、`minimum_nights`（≥1 整數）、
`number_of_reviews` / `number_of_reviews_ltm`（≥0）、
`last_review`（YYYY-MM-DD 或空）、`reviews_per_month`（≥0）、
`calculated_host_listings_count`（≥0）、`availability_365`（0–365）、
`license`（自由文字，如 `No License`/`Exempt`）、
`rating`（0–5，或 `No rating`/`New`）、
`bedrooms`（≥0，或 `Studio`/`Not specified`）、`beds`（≥0）、
`baths`（自由文字/數字）。Detailed 欄整組可省略（新房源 unmatched
路徑）；若提供須為數字或空。未知多餘欄位忽略。
最小新房源範例（僅原始欄、無 detailed）：

```csv
id,name,neighbourhood_group,neighbourhood,latitude,longitude,room_type,minimum_nights,number_of_reviews,last_review,reviews_per_month,calculated_host_listings_count,availability_365,number_of_reviews_ltm,license,rating,bedrooms,beds,baths
new1,Loft in Brooklyn,Brooklyn,Williamsburg,40.7081,-73.9571,Entire home/apt,2,0,,0,1,300,0,No License,New,1,1,1
```

## Drive 產物 ↔ GitHub 對應

| Drive（Airbnb AutoResearch） | GitHub（experiments/review-response-2026-12-13） | 用途 |
|---|---|---|
| `trial17_main_model.cbm` 等 4 檔 | `inference/model/`（改名，見上表；metadata.json 已在 git） | 正式模型推論 |
| `trial17_predict.py` / `trial17_train_final_model.py` / `trial17_verify_portable.py` | `inference/predict.py` 等 | 推論/重訓/驗證程式（git 版為準） |
| `trial17_MODEL_CARD.md` / `trial17_example_input.csv` / `trial17_validation_verification.json` | `inference/MODEL_CARD.md` 等 | 文件/範例/驗證紀錄 |
| `BACKUP_MANIFEST_2026-12-15.md` | `inference/BACKUP_MANIFEST_2026-12-15.md` | 備份清單與 SHA-256 |
| `detailed_features_{train,valid,test}.csv`、`external_features_{train,valid,test}.csv`、`external_columns.json` | （不進 git） | 特徵表，重訓/復現用 |
| `ga_inner_study.sqlite`、`ga_inner_trial17.json`、`ga_state.json`、`fold_manifest.json` | `docs/ga_results.json`（摘要） | 搜尋紀錄/OOF fold |
| `ga_oof_trial{0,17,21,22,38}_pred.npz`、`base_oof_pred.npz`、`validation_routing_preds.npz` | （不進 git） | OOF/validation 逐筆預測；重訓前以 `inference/restore_backup_artifacts.py` 還原逐折佈局 |
| `STAGE_REPORT_2026-12-15.md`、`GA_HIGH_AUTONOMY_REPORT.md`、`test_stage_2026-12-15_results.json` | `docs/` 同名檔 | 階段報告 |
| `REVIEW_REQUEST_FINAL.md` | `docs/REVIEW_REQUEST_FINAL.md` | 交接驗收請求 |

## 重訓資料配置（不依賴原 VM）

`train_final_model.py` / `verify_portable.py` 路徑皆可攜：
`--prepared-root` / `--copy-root` 參數，或 `AIRBNB_DATA_ROOT` /
`AIRBNB_REPO_ROOT` 環境變數；預設資料根為 repo 旁的 `airbnb-data/`、
repo 根為 `inference/` 的上層（含 `core/`、`scripts/`）。資料根佈局：

```
airbnb-data/
  prepared/train.csv, valid_X.csv, valid_y.csv   # Drive/公開復現包取得
  external_features/detailed_features_{train,valid}.csv
  external_features/external_features_{train,valid}.csv
  external_features/ga/ga_results.json           # 或 git docs/ga_results.json 複製至此
  external_features/detailed_oof/, oof/          # OOF 預測（復現 GA 矩陣用）
```

```bash
# 先從 Drive 合併備份還原逐折檔（base_oof_pred.npz -> oof/base_fold{0..4}.npz、
# validation_routing_preds.npz -> detailed_oof/）；ga_high_autonomy.Data()
# 也可直接讀合併格式 base_oof_pred.npz，routing 檔則必須還原放置。
python inference/restore_backup_artifacts.py --backup-dir <Drive下載目錄> \
    --prepared-root airbnb-data
python inference/train_final_model.py --prepared-root airbnb-data --copy-root .
python inference/verify_portable.py
```

路徑優先序統一：`--prepared-root`/`--copy-root` 參數 >
`AIRBNB_DATA_ROOT`/`AIRBNB_REPO_ROOT` 環境變數 > 相對預設；
`train_final_model.py` 會把解析後的路徑以環境變數傳給
`ga_high_autonomy.py`（其本身也認同名參數），兩邊保證一致，
不一致時直接 assert 報錯。

輸入缺值：`rating` 為數字但 `number_of_reviews` 缺失時，
`rating_confidence` 視為缺值（NaN，與 `No rating`/`New` 相同），
不會失敗；其餘缺值處理同上表。
