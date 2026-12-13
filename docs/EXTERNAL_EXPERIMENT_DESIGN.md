# 外部特徵實驗設計（EXTERNAL_EXPERIMENT_DESIGN）

日期：2026-12-13（23:19 使用者方向調整後重寫）。**只寫設計，不啟動實驗**
（OOF 尚未獲批准開跑）。
前置文件：EXTERNAL_DATA_PROTOCOL.md（逐族類別 A/B/C 與歷史價格分離原則）、
ARTIFACT_INVENTORY.md（產物與缺口）、REVIEW_RESPONSE_2026-12-13.md（E2 稽核結論）。

## 0. 核心定位：Feature Expansion，不改變預測任務

- 本研究是**特徵擴充**：維持原始 Airbnb dataset 的資料筆數（20,758）、
  共同 split（train 14,531 / valid 3,111 / test 3,111，excluded 5）、
  target（每晚刊登價 USD）與雙目標評估規則（overall MAE、P90–P99 高價 MAE，
  並列 RMSE、R²、bias，門檻由 train 分位數定）。
- 符合時間與洩漏限制的外部資料，透過 listing ID、經緯度或其他合法 join key
  連結至原始資料，**只增加特徵欄位**；不新增/刪除房源列，不改變任務定義。
- 2023/2019 歷史房價在概念上先作為一般輸入特徵（lag 特徵），
  **不建立獨立價格變動預測模型**；但因其可能過於強勢、掩蓋其他特徵工程的
  增量效益，**主要研究階段先不使用同一房源歷史價格**（§2 分離原則），
  保留為獨立延伸研究。Relative Target、Residual Prediction、Ensemble 列為
  選擇性方向，待一般 Feature Expansion 成果出來後再決定是否探索。
- 所有歷史成果保留；**禁止使用 test 進行模型選擇**；test 隔離見 §8。

## 1. 研究流程八步

| 步 | 內容 | 產出/門檻 |
|---|---|---|
| 1 | 驗證外部資料連結正確性、時間效度、缺失值及座標偏移 | 連結查核報告：逐族 match/missing、示例列手算複核、point-in-time 判定（protocol A/B/C）、150 m 偏移敏感度；不合格族不進步 3 |
| 2 | 全部新增特徵完整 EDA（只用 train）：Pearson、Spearman、Mutual Information、分組統計、與原始特徵的關係 | EDA 報告：逐欄分布、與 log price 關係、與 base 特徵共線性、子群（房型/價格區間）差異；EDA 不得用來事後改定義而不揭露 |
| 3 | 凍結 base 與超參數，各外部家族單獨 OOF | 主 base 先行、逐族 base vs base+該族配對比較（§4 矩陣、§6 報告清單） |
| 4 | 加入全部符合資格的外部特徵，建立 Full Feature Baseline | 合格族全加的單一配置 OOF，與步 3 單族結果並列 |
| 5 | 比較單一家族及多家族的增量效益 | 增量歸因表：單族增量、Full 增量、族間重疊/互補判斷；組合順序事先宣告 |
| 6 | 依 EDA、殘差分析及實驗結果，規劃新一輪 Outer Loop AutoResearch | Outer Loop 搜尋空間與預算提案（特徵族開關、交互候選、E2 區塊） |
| 7 | Agent 自行設計原始×外部交互特徵、數學公式、前處理及特徵選擇方法 | Outer Loop 執行；一切由 listing 資料估計的量 fold-safe（只用訓練折估計） |
| 8 | 找到新的 Pareto Top Pipelines 後，再執行 Inner Loop 超參數最佳化 | Inner Loop 調參只對新 Pareto 前緣候選，不回頭對舊名單重跑 |

- **E2 Market 與 Encoding 特徵補入候選研究範圍**：E2-G03-12 的市場近鄰價格
  區塊與 E2-G02-10 的階層監督編碼區塊（REVIEW_RESPONSE P0 稽核確認為
  operations 之外的實際輸入，先前被錯誤去重），在步 3 以單獨「族」形式
  （E2-market、E2-encoding）做 OOF 配對測試，步 6/7 可作 Outer Loop 候選；
  建構方式保留 **fold-safe OOF**（監督量只用訓練折計算，禁止全 train 預算後
  切折）。移植 derive 的最小補實驗即此步 3 的 E2 族測試，不直接跑 100 trials。
- 步 3/4 的 base 與超參數凍結（§3），加外部族時不重新調參；
  調參留到步 8，避免特徵效果與搜尋噪音混雜。

## 2. 一般外部特徵與同一房源歷史價格的分離

考量歷史價格可能成為過於強勢的預測特徵、掩蓋其他特徵工程增量：

1. **主要研究階段不使用同一房源歷史價格。** 已連結特徵表
   （external_features/ 三表，38 欄）入模時，主要階段**排除**：
   - `alt2023_hist_price_log`
   - `alt2019_hist_price_log`
2. 主要階段優先研究外部環境特徵，順序：**ACS、交通（地鐵/公車）、就業、
   地標**，及其他環境族（公園水岸、NYPD、餐廳、Zillow、渡輪敏感度、
   DOF 待補 PLUTO）。此為研究優先序，非有效性排名。
3. 先完成主要階段的 EDA（步 2）、單族/Full OOF（步 3–5）、
   Outer Loop（步 6–7）與 Inner Loop（步 8）。
4. 已取得的 2023/2019 Airbnb 歷史資料保留，作為**獨立延伸研究**，不刪除、
   不混入主要階段宣稱。
5. 延伸階段分別比較兩步增量：
   - (a) 加入**非價格歷史資訊**：`alt2023_matched`、`alt2023_hist_reviews`、
     `alt2023_hist_min_nights`、`alt2023_hist_reviews_per_month` 及
     `alt2019_*` 對應四欄（matched 旗標、評價數、最低晚數、reviews_per_month）。
     註明存續偏誤：只有存續至 2024 的房源可能配對成功，
     matched 本身含選擇資訊，須報告 matched/unmatched 子群。
   - (b) 再加入**歷史價格**：`alt2023_hist_price_log`、`alt2019_hist_price_log`。
6. 歷史價格實驗額外報告 matched/unmatched 子群表現及 feature importance
   （含歷史價格欄的相對重要性與移除後增量變化）。
7. **不得將歷史價格帶來的改善全部歸因於一般特徵工程或 AutoResearch**；
   歷史價格增量須與主要階段增量分開列帳、分別宣稱。

主要階段納入欄位（環境族，36 可用欄中扣除歷史價格 2 欄與 DOF 佔位 2 欄、
非價格歷史 8 欄移至延伸階段後，為 24 欄）：
acs 5 欄（`acs_median_rent`、`acs_median_income`、`acs_median_home_value`、
`acs_renter_share`、`acs_rent_dw500`）、subway 6 欄
（`subway_nearest_entrance_log_m`、`subway_nearest_entrance_m`、
`subway_complex_500m`、`subway_routes_500m`、`subway_complex_1000m`、
`cbd_distance_m`）、parks 4 欄（`park_nearest_ge1acre_m`、
`park_nearest_ge10acre_m`、`park_area_500m_log_acres`、`shoreline_nearest_m`）、
nypd 2 欄（`nypd_felony_500m_log1p`、`nypd_misdemeanor_500m_log1p`）、
`restaurants_500m_log1p`、`employment_500m_log1p`、zillow 2 欄
（`zori_2023_12`、`zori_yoy`）、bus/ferry 3 欄（`bus_nearest_stop_m`、
`bus_stops_500m`、`ferry_nearest_m_vintage2026`，渡輪只作敏感度）、
landmarks 2 欄（`landmark_nearest_m`、`landmarks_500m_log1p`）。
DOF 2 欄（`dof_median_sale_500m_log`、`dof_sales_500m_log1p`）現況全缺值，
補 PLUTO 前不進任何階段。

A/B/C 資格仍適用：A 類進主要階段主實驗；B 類（NYPD、Restaurants、Bus、
Zillow、Parks as-built、Ferry）只作敏感度、與 A 類分開報告；
C 類（DOF 現況）不進。優先序與 A/B/C 衝突時，資格決定能否作主證據，
優先序決定先跑哪個。

## 3. Base 與凍結設定

- **主 base**：G20-06+H1 trial 22（validation 54.5529 / 高價 168.1832，
  RMSE loss；genome 與參數見 optuna-100/G20-06+H1/summary.json 與
  trial-22/metrics.json）。
- 通過篩選的族再套另外三 base 驗證跨模型適用性：G20-02 t52
  （54.7354/166.2293）、G19-02 t80（55.0190/166.0922）、
  G20-06+H1 t82（55.3723/164.8119，Pareto 高價端備用，
  不必參與所有先導實驗）。
- **同 split / 同 evaluator / frozen hyperparams**：split 不重切；
  evaluator 同既有 protocol；每 base 超參數凍結為其 trial 參數。
- **OOF 定義**：train 5 折 grouped OOF，fold 沿用既有 `partition()`
  （lat/lon 4 位 + layout 欄 digest mod 5）。開跑前產出並凍結
  **fold manifest（id→fold）**，hash 記入報告。每折一切由 listing 資料
  估計的量只用其餘 4 折估計；外部特徵值為外部列的確定性函數，
  可預先算好（現有 external_features_train.csv，入模欄位依 §2 過濾）；
  E2 監督區塊不是確定性函數，必須 fold 內重算。

## 4. 實驗矩陣（步 3–5，主要階段）

| 階段 | 跑法 | 目的 |
|---|---|---|
| 0 | 主 base t22 參數 train grouped OOF（無外部族） | OOF 基準線（t22 參數為 validation 選出，基準帶選擇偏誤須註明；族間配對差值仍可比） |
| 1 | 主 base + 單一 A 類環境族，逐族：ACS、Subway、Employment、Landmarks | 主篩選（依 §2 優先序） |
| 1E | 主 base + E2-market 區塊；主 base + E2-encoding 區塊（fold-safe 建構） | 補回被錯誤排除的候選，單獨解讀 |
| 1S | 主 base + 單一 B 類族，逐族：Zillow、Parks、NYPD、Restaurants、Bus、Ferry（敏感度） | 敏感度對照，不作主證據 |
| 2 | Full Feature Baseline：主 base + 全部合格環境族（A 類；B 類版另跑作敏感度） | 步 4/5 多家族增量與單族比較 |
| 3 | 通過 §7 的族/配置套 t52 / t80 / t82 同法 OOF | 跨 base 穩健性 |
| 4 | 通過 §7 全部條件的最終配置，凍結後跑**一次** validation | 確認，不再回頭挑選 |
| 5 | test：只在最終凍結、使用者批准後由保管角色執行一次（§8） | 最終評估 |
| 延伸 a | 最終配置 + 非價格歷史資訊（§2.5a 八欄）OOF | 延伸增量一，報 matched/unmatched 子群 |
| 延伸 b | 延伸 a + 歷史價格（§2.5b 兩欄）OOF | 延伸增量二，另報子群與 feature importance，分開列帳 |

每跑保存：OOF 逐筆預測（id、fold、y、pred）、逐 fold metrics、config 與
effective_config、特徵欄清單與 external snapshot hash、prediction_hash。

## 5. EDA 規格（步 2，只用 train）

對全部新增特徵（主要階段 24 欄 + 延伸 10 欄，DOF 佔位只記缺口）：

1. **分布與缺失**：逐欄缺值率、分布摘要、異常值/top-code（如
   `acs_median_home_value` 2,000,001）；缺值是否與房型/價格區間相關。
2. **與 target 關係**：Pearson（對 price 與 log price）、Spearman、
   Mutual Information（連續欄分箱或 kNN 估計，方法事先寫定）；
   分組統計（特徵分箱後 price 中位數/MAE 基準、房型與價格區間子群）。
3. **與原始特徵關係**：與 base 特徵的相關/共線性提示、與座標/街區的
   空間結構（避免把既有位置訊號誤認為新增量）。
4. **座標偏移敏感度**：最近距離中位數 <300 m 的欄（bus、landmark、
   park、subway）註明訊噪比；tract/ZIP 邊界欄的錯判尺度。
5. EDA 結果只用於步 6 規劃與假設登記；不得用 EDA 事後改特徵定義
   而不揭露，定義變更產生新 snapshot hash 並計入多重比較。

## 6. 每族報告項目清單（缺一不可）

1. **定義與假設**：族類別（A/B）、source snapshot hash、特徵欄定義、
   事前假設（預期方向、預期受益子群）、已知誤差尺度。
2. **Coverage**：train 缺值率逐欄、配對率（延伸族）、缺值相關性；
   填補方式事先宣告（CatBoost 原生 NaN 或 train 估計填補）。
3. **EDA 摘要**：引用步 2 對應章節，不重算。
4. **OOF 主結果**：overall MAE、P90–P99 高價 MAE、RMSE、R²、bias，
   base 與 base+族並列，逐 fold 值一併給。
5. **配對差值不確定性**：同一批 OOF 逐筆絕對誤差差值配對 bootstrap
   95% 區間（overall 與高價段各一），重抽單位為 fold group。
6. **子群**：房型（Entire / Private / Shared）、價格區間（below P50、
   P50–P90、P90–P99、P99+）；延伸族另報 matched/unmatched 子群；
   歷史價格實驗另報 feature importance。
7. **互補性**：與已通過族的訊號重疊、加入順序敏感度；組合順序事先宣告。
8. **保留/淘汰理由**：對照 §7 逐條判定；B 類即使數字好也只記敏感度。
9. **成本**：fit 時間、特徵產製時間（VM 1.5 CPU、串行、前景分段規則不變）。

## 7. OOF 篩選後進 validation 的預設規則（事先定死）

一族（或事先宣告的組合/Full 配置）須**同時**滿足以下條件，才進 §4 階段 3/4：

1. **主效應**：主 base OOF overall MAE 配對差值 < 0，且 group bootstrap
   95% 區間不跨 0；或 overall 區間跨 0 但高價差值 < 0 且區間不跨 0、
   且 overall 點估計不惡化超過 +0.05（高價專長型保留，須標明）。
2. **量級**：overall 改善點估計至少 0.10 MAE（參照 H1 validation
   -0.18 為「真實但小」先例）。
3. **折間穩定**：5 折中至少 4 折 overall 差值 ≤ 0。
4. **子群不崩**：任一房型子群 MAE 惡化不超過 +0.30，P99+ bias
   點估計惡化 > 5% 須說明。
5. **類別資格**：A 類；B 類永遠不單獨進 validation 主宣稱，只能附在
   A 類通過配置後作敏感度附錄。延伸族（非價格歷史/歷史價格）不進
   主要階段 validation 宣稱，其增量在延伸階段單獨判定與報告。
6. **跨 base 穩健（進 validation 前）**：t52/t80/t82 至少兩個 base 上
   OOF overall 差值點估計 < 0，無一 base 惡化超過 +0.10。

通過後進 validation：配置凍結並記錄 hash 後**只跑一次**，結果無論好壞
都報告，不因 validation 結果回頭換族/換參數再跑。validation 配對
bootstrap 須先以保存 model 對 valid_X 推論重建 base 逐筆預測並以
prediction_hash 驗證（推論非訓練，執行前記錄）。test 不參與篩選（§8）。

多重比較註記：步 3 逐族測試屬多重比較，報告列全部族結果含陰性；
base 參數與 genome 經 validation 適應性挑選，OOF 差值是「在此 base
條件下的增量」而非無偏泛化估計；高價段 train n 約 1,300、
validation n=286，區間寬，高價改善宣稱須同時看 overall 不惡化。

## 8. Test 隔離方案（不依賴 OS sandbox）

背景：本 VM 的 user-namespace sandbox 已驗證不可用，且 main 上已有
使用者同意上傳的 CSV（含 test）——隔離靠**角色與流程**，不靠 OS 機制：

1. **獨立可信保管角色**：test 標籤（test_y）與完整原始資料由保管角色
   持有（使用者本人或指定獨立 agent/帳號），搜尋與實驗環境不存放 test_y；
   現況 prepared/prepared/test_y.csv 與 main 上 CSV 的處置由使用者決定，
   方案要求至少實驗工作副本移除 test_y、實驗腳本不開啟該路徑。
2. **搜尋環境內容**：只含 train.csv、valid_X/valid_y（validation 階段才用）、
   external_features（train/valid）、程式碼與設定；test_X 特徵表不進
   搜尋環境，最終推論由保管角色提供或在保管環境執行。
3. **保留既有 split**：split_ids.csv 為唯一切分依據，hash 凍結
   （`be7967f1…bf09e`）；不重切、不把 test 列移入 train/valid。
4. **凍結與一次性執行**：最終配置凍結並記錄 hash 後，保管角色執行一次
   test 評估，輸出彙總 metrics 與 prediction_hash；逐筆 test 預測不回流。
   結果不如預期也不重跑改配置。
5. **稽核軌跡**：每次 validation/test 執行記錄日期、執行者、config hash、
   input hash、prediction_hash；日誌明示 test 開封狀態（目前：未開封）。
6. **誠實邊界**：此方案防流程性誤用與適應性挑選，防不了持有完整資料者
   刻意查看；報告如實說明，不宣稱 sandbox 等級技術隔離。

## 9. Outer / Inner Loop 規劃要點（步 6–8，待步 3–5 結果）

- Outer Loop 候選空間：環境族開關與組合、原始×外部交互特徵
  （如 ACS 租金 × 房型、地鐵距離 × 街區、就業密度 × CBD 距離）、
  數學公式（比值、距離衰減、log/截尾）、前處理（填補、top-code 處理）、
  特徵選擇方法、E2 market/encoding 區塊參數。Agent 可自行設計，
  但每候選須登記假設與 fold-safe 建構方式，預算事先宣告。
- 歷史價格欄在 Outer/Inner Loop 主要階段同樣排除（§2），
  延伸階段才以獨立增量形式評估，不進 Outer Loop 搜尋空間，
  避免搜尋被單一強特徵主導而掩蓋特徵工程增量。
- Inner Loop 只對新 Pareto Top Pipelines 調參；調參條件（搜尋空間、
  warm start、loss）事先宣告並與舊 Optuna 100×10 條件差異分開報告。
- Relative Target / Residual / Ensemble 為選擇性方向，
  Feature Expansion 成果出來後另行提案，不預設啟動。

## 10. 開跑前檢查清單（待使用者批准 OOF 後執行）

- [ ] fold manifest 產出並凍結 hash
- [ ] Parks 是否以 ≤2024-01-05 重篩重建（protocol §1）；DOF 是否補 PLUTO 解除 C
- [ ] 步 1 連結查核與步 2 EDA 報告完成並登記假設
- [ ] 每族假設與填補方式事先寫定（§6.1/6.2）；入模欄位清單依 §2 過濾並凍結
- [ ] E2 market/encoding fold-safe 移植方式與單元檢查（折內重算、無全集洩漏）
- [ ] 排程：串行、前景分段（維持每 20 分鐘跑 18 分鐘，未經同意不改）；
      主 base 階段 fit 次數約 5 折 ×（1 base + A 4 族 + E2 2 區塊 +
      B 6 族 + Full 2 版）≈ 75 次，通過族再 × 3 base × 5 折；
      中斷 trial 原參數重跑規則適用
- [ ] 產物保存路徑依 ARTIFACT_INVENTORY §9；逐筆 OOF 預測必存
