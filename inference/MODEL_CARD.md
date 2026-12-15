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
~/workspace/airbnb-autoresearch-venv/bin/python train_final_model.py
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
