# NYC Airbnb 價格預測 — 階段報告（2026-12-15）

> 狀態：完整版（2026-12-15 收尾）。內圈 12 小時 wall-clock 截止、62 次有效 trial（未跑滿 150），top 5 已以 train OOF 複核，**OOF 定案 trial 17**；定案後依使用者 11:52 指示重跑 test（top 5，第 7.5 節，取代先前五組 test 表）。除非另註，數字為 validation（n=3,111）。**test 已開封，僅供本階段報告、未用於選模或調參，定案在 test 之前已由 OOF 決定；此後 test 不能再當未碰過的最終評估，也不得依 test 回頭挑模型。**階段報告以本 md 為準，投影片不再維護；最終報告另行製作並由其他 agent review。

## 一句話結論

OOF 定案為內圈 **trial 17**（train OOF 整體 64.6193／高價 165.0626；validation 確認 50.7885／158.0209／RMSE 131.78／R² 0.5459）。validation 最佳 trial 38 為 50.5683／154.8572／131.35／0.5488，但 OOF 整體略差於 trial 17（64.6354 vs 64.6193，差 0.016，屬噪音量級），依預先定案規則以 OOF 為準、不以 validation 或 test 改挑。相對 detailed retained_combo 51.1315／157.3923，定案版 validation 整體改善 0.343、高價反而差 0.629，屬小幅增量、不是突破。定案後 test（第 7.5 節）：trial 17 test **52.0192／157.4091／130.59／0.5548**，比舊特徵 t22 test 55.4894 好 3.47；top 5 中 test 整體最低為 trial 21（51.9830），但 test 不得用於改挑定案。

## 1. 任務與評估

預測 NYC Airbnb 2024 每晚刊登價（USD）。資料 20,758 列，train 14,531／valid 3,111／test 3,111（排除 5）。主模型固定 CatBoost。雙目標：整體 MAE 與 P90–P99 高價 MAE（train 價格 P50 125、P90 306、P99 999）；次要指標 RMSE、R²，每次結果一併報告。硬線：price 與同一房源歷史價格永不作特徵、不換模型、不改 split；新特徵先 train OOF 篩選，成立才碰 validation；test 不作選模。

## 2. 起點與舊特徵最佳

B2 log1p baseline validation 58.74／180.15／RMSE 148.90／R² 0.4203。經特徵搜尋、H1 bath_privacy（OOF 整體 −0.53、Private room −1.31，小幅非突破）、Optuna 100×10 調參，舊特徵最佳 G20-06+H1 t22 為 **54.5529／168.1832／139.39／0.4919**（experiments 分支；歷史 paired／Optuna 為無沙箱重現，隔離未執行，數字精確重現但非 protocol 沙箱重現）。

### 2.5 舊特徵 Top 10 的 test 最終結果（2026-12-14）

十組最佳 trial 以已保存模型直接預測 test（n=3,111，高價 n=296），未重 fit，validation 重算精確重現。最佳仍 t22：test **55.4894／175.5761／137.18／0.5088**。十組 test 全差於 validation，平均落差整體 +1.30（+0.74～+1.65）、高價 +7.87，為約 1,000 次 trial 反覆挑 validation 的 adaptive overfitting 實測回吐。t52 落差最大（+1.65，孤立單點），t0 最小（+0.74）。此後 test 不得再用於挑模型；detailed／GA 模型的 test 評估經 2026-12-15 另行授權，見第 7.5 節。

## 3. 外部區域特徵：負結果

十族外部資料（ACS、地鐵、公園水岸、NYPD、餐廳 POI、就業密度、Zillow ZORI、公車渡輪、地標、DOF 交易價）以 id／座標連結，單族 train OOF（14 組×5 折）無一通過篩選，不進 validation。最佳地鐵族 −0.081，95% 區間 [−0.337, +0.187] 跨 0；Full Feature Baseline +0.145 變差。結論：區域訊號與既有 borough／座標高度重疊（餐廳–就業 r=0.84），不是資料沒找齊。

## 4. Detailed 擴充欄位：主結果

以 listing id 連結 2019＋2026 detailed（重複優先 2026、2019 補缺，price 不作特徵；train 配對率 63.4%／valid 62.8%／test 64.5%）。六組分組 train OOF：booking −1.058、amenities −0.926、physical −0.448、host −0.412、text −0.380 五組保留（區間皆不跨 0），review 分項 +0.159 淘汰。retained_combo OOF 65.4422／172.1321（base 67.9189／179.5922）；validation **51.1315／157.3923／132.37／0.5418**，為專題至今最大單次跳躍（−3.42）。增量主要來自 matched 房源（validation −5.26）；unmatched 在 OOF 被填補值拖累 +0.881。效度：2019＋2026 vintage 混雜、有存續偏誤（matched 中位數 125 vs unmatched 130），須揭露。

## 5. 手工交互外圈：負結果

八組交互候選逐組 OOF 全淘汰（增量 +0.048～+0.212），八組全加 65.4934 對 65.4422（+0.051、區間跨 0）亦不保留。判讀：深度 8 的樹已自行切出多數交互，手工乘法／比率無新資訊——樹的切分搜尋本身就是有監督的維度選擇，不需要 PCA 類無監督降維。

## 6. 高自主 GA 外圈（已結束）

Agent 自由提案完整 pipeline、交配突變，validation 雙目標 Pareto 選代；硬線同第 1 節。2026-12-14 23:39 因 12 小時 wall-clock 上限停止，累計 176 個體、Pareto 13 點。整體最佳 g8_i12 **50.7303／152.7834／131.44／0.5482**；高價最佳 g10_i15 **58.146／132.5801／138.30／0.4999**（整體代價大）；平衡點 g2_i11 51.1828／153.2554、g4_i3 51.1040／156.2592。判讀：外圈在 detailed 之上再擠出約 0.40 整體，sample weight／log target／座標與 unmatched blend 為主要方向；micro_price 77.50 災難性失敗已淘汰，屬監督式價格面編碼，不與一般特徵混報。

## 7. 內圈 TPE（11:39 wall-clock 截止）

在 g8_i12 pipeline 上以 validation 為目標調參（搜尋看 validation、定案看 OOF）。原訂 150 次有效 trial，因執行風險檢查被擋段、逾時段與慢 trial（depth 9＋Ordered boosting 單次 fit 約 26 分鐘，超過每段 18 分鐘而反覆重跑）**未跑滿，截止原因是 wall clock、不是跑滿次數**，報告須明講。共 62 次有效 trial，最佳 trial 38 **50.5683／154.8572／131.35／0.5488**，僅比種子 trial 0 好 0.162、高價反而差 2.07；top 5 validation 全落在 50.57–51.38 窄帶，調參已近飽和，提早截止損失不大。Top 5 train OOF 複核（5 折，n=14,531；OOF RMSE 受 train 極端高價列主導、量級與 validation 不可直接比，僅作同表排序）與定案：

| 參數組 | validation 整體／高價 | RMSE／R² | OOF 整體／高價 | OOF RMSE／R² | 是否定案 |
|---|---|---|---|---|---|
| trial 38 | 50.5683／154.8572 | 131.35／0.5488 | 64.6354／165.6569 | 866.38／0.0277 | |
| trial 0（種子 g8_i12） | 50.7303／152.7834 | 131.44／0.5482 | 64.9763／166.6711 | 866.57／0.0273 | |
| trial 21 | 51.3783／154.6371 | 131.56／0.5474 | 64.9065／165.8504 | 866.26／0.0280 | |
| **trial 17** | 50.7885／158.0209 | 131.78／0.5459 | **64.6193／165.0626** | 866.61／0.0272 | **OOF 定案** |
| trial 22 | 50.8291／157.4448 | 131.05／0.5509 | 64.7053／164.8129 | 866.64／0.0271 | |

判讀：top 5 OOF 整體僅差 0.36（64.62–64.98），trial 17 與 trial 38 差 0.016 為噪音量級；定案依預先規則取 OOF 整體最低的 trial 17，參數 iterations 2600、depth 9、learning_rate 0.02338、l2_leaf_reg 1.924、random_strength 1.721、subsample 0.887、Bernoulli／Depthwise／Plain，genome 為 g8_i12。

## 7.5 OOF top 5 test 結果（2026-12-15 定案後重跑，取代先前五組）

使用者 2026-12-15 11:52 指示 OOF 後一樣跑測試集、取代上次結果。定案已先由 train OOF 決定（trial 17），test 只報告、不挑模型。五組以凍結 g8_i12 genome／各自參數在完整 train 重 fit（確定性 seed；base blend 成分 t22 test 精確重現已知 55.4894，差 0.0），test 只預測一次。test n=3,111，高價（306<price<999）n=295，detailed matched 2,008。

| 模型 | validation 整體／高價 | OOF 整體／高價 | test 整體／高價 | test RMSE／R² | 回吐（test−validation）整體／高價 |
|---|---|---|---|---|---|
| **trial 17（OOF 定案）** | 50.7885／158.0209 | **64.6193／165.0626** | **52.0192／157.4091** | 130.59／0.5548 | +1.23／−0.61 |
| trial 38 | 50.5683／154.8572 | 64.6354／165.6569 | 52.1705／158.3493 | 129.56／0.5618 | +1.60／+3.49 |
| trial 0（g8_i12） | 50.7303／152.7834 | 64.9763／166.6711 | 52.4090／158.9769 | 129.56／0.5618 | +1.68／+6.19 |
| trial 21 | 51.3783／154.6371 | 64.9065／165.8504 | 51.9830／155.4688 | 128.38／0.5698 | +0.60／+0.83 |
| trial 22 | 50.8291／157.4448 | 64.7053／164.8129 | 52.1577／157.9992 | 129.77／0.5604 | +1.33／+0.55 |

判讀：五組 test 整體 51.98–52.41，回吐 +0.60～+1.68，與舊特徵 Top 10 平均 +1.30 同量級。定案 trial 17 test 整體第二低、高價第二低，比 t22 test 好 3.47／18.17，detailed＋GA 增益在 test 上成立。trial 21 test 最低但 validation 最差、OOF 非最佳，依規則不改挑——若依 test 改挑即把 test 變成第二個 validation。matched test MAE 48.01–48.60，unmatched 58.86–59.35，unmatched 仍是主要弱點。

**效度標示：test 已開封，僅供階段報告；之後不能再當未碰過的最終評估，也不得依此表回頭挑模型或調參。定案為 OOF trial 17，不因 test 結果改變。**

## 8. 最終對照

| 版本 | 整體 MAE | 高價 MAE | RMSE | R² | 備註 |
|---|---|---|---|---|---|
| B2 baseline | 58.74 | 180.15 | 148.90 | 0.4203 | validation |
| 舊特徵最佳 t22 | 54.5529 | 168.1832 | 139.39 | 0.4919 | validation |
| 舊特徵最佳 t22 | 55.4894 | 175.5761 | 137.18 | 0.5088 | test（最終評估） |
| detailed retained_combo | 51.1315 | 157.3923 | 132.37 | 0.5418 | validation |
| GA 外圈 g8_i12 | 50.7303 | 152.7834 | 131.44 | 0.5482 | validation 挑選 |
| 內圈 trial 38 | 50.5683 | 154.8572 | 131.35 | 0.5488 | validation 最佳，OOF 未定案 |
| 內圈 trial 38 | 52.1705 | 158.3493 | 129.56 | 0.5618 | test（top 5 重跑） |
| **OOF 定案 trial 17** | 64.6193 | 165.0626 | 866.61 | 0.0272 | train OOF（定案依據） |
| **OOF 定案 trial 17** | 50.7885 | 158.0209 | 131.78 | 0.5459 | validation 確認 |
| **OOF 定案 trial 17** | **52.0192** | **157.4091** | **130.59** | **0.5548** | **test（定案後）** |

## 9. 離 Q16 目標的距離與下一步

Q16 挑戰目標 41.12（B2×0.70），定案版 validation 50.79 尚差約 9.67（validation 最佳 50.57 差 9.45）。誤差由高價尾端主導，尾端價格取決於裝潢、景觀、品牌與定價策略，不在現有欄位中；最大一步 detailed 值 3.42，其餘手段期望值多在 1 以內。到 40 需再約三個 detailed 等級的資訊跳躍，現有合法來源已大致用完；同一房源歷史價格已明確否決，不走捷徑。

下一步：pipeline 已凍結為 OOF 定案 trial 17；test 已開封（第 7.5 節），最終報告若需未碰過的評估，須用新資料或新 split，不能再用本 test；unmatched 房源（train 約 36.6%）與高價尾端仍是主要弱點；detailed 全集 64,595 列帶 price 的擴大訓練涉及 vintage 校準與任務定義改變，需另行決策。

## 效度提醒

- Validation 被反覆用於搜尋與選模，adaptive overfitting 已實測（舊特徵 validation→test 平均 +1.30／+7.87；OOF top 5 整體回吐 +0.60～+1.68）；GA／內圈數字同樣是 validation 挑選，定案已以 OOF 決定（trial 17），test 未參與挑選。test 已開封，不得再作未碰過的最終評估或回頭選模。
- Detailed vintage 混雜與存續偏誤如第 4 節；price 從未作特徵，歷史價格明確不用。
- 實驗性程式碼與報告在 experiments/review-response-2026-12-13 分支（docs/GA_HIGH_AUTONOMY_REPORT.md、docs/STAGE_REPORT_2026-12-15.md、docs/ga_results.json、docs/test_stage_2026-12-15_results.json、scripts/ga_high_autonomy.py、scripts/test_eval_stage_2026-12-15.py），main 為凍結基準未改；歷史無沙箱重現須標明。
- 小幅改善不包裝成突破：突破需配對 bootstrap 區間不跨 0、OOF 與 validation 一致、量級約 1–2 MAE。
