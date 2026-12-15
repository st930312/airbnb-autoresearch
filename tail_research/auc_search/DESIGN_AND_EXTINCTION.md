# 高 AUC 組合特徵搜尋 — 設計與 extinction 截止條件（搜尋開始前定案）

定案時間：2026-12-15 21:07 Asia/Taipei（GA 搜尋開始前；全特徵基準探測已完成，見下）。
不得事後改門檻。

## 背景校正（重要）

先前「區辨 AUC 最高 0.666」是**單一特徵**、且對照為 P99+ vs P90–P99 的難分口徑。
組合分類器在其他口徑早已更高：既有 clf999（price>999 vs 其餘）OOF AUC 0.9397、
clf306 0.9296。本研究主口徑定為最難、且對分群/專家路由真正有意義的對照：

- **主目標（fitness）**：真豪華 `999 < price <= 2500`（n=120）vs `306 < price <= 999`（n=1308）。
  排除 price>2500 共 21 筆（疑似標籤噪音集中段）於兩類之外，另行報告其分數分布。
- 次目標（只報告、不選組合）：price>999 vs 其餘；999–2500 vs <=999（排除 >2500）；
  price>306 vs 其餘；price>500 vs 306–500。
- 全特徵（Trial17 194 欄）CatBoost 分類器主口徑 OOF AUC 基準探測 = 0.8324
  （500 iter / depth6 / Balanced）。即組合特徵在主口徑**已超過 0.75**；
  本搜尋要回答的是：(1) 精簡組合能否維持/推高 AUC；(2) 高 AUC 分群路由
  能否兌現為 MAE 改善（先前 MoE 用 P(y>306) 路由只降 validation 0.44）。

## 搜尋設計

- 候選池：Trial17 194 欄（fold-safe build_matrix，沿用既有 5 fold manifest）
  + 約 40 個列內工程交互（豪華設施組合、容量/浴室/臥室交互、文字關鍵字組合、
  距離×豪華、host 交互等；皆為推論時可得欄位，不用 price、不用同房源歷史價格）。
- GA genome：特徵子集 mask（目標 8–60 欄）+ 分類器參數基因
  （depth 4/5/6、iterations 300/500、lr 0.03/0.05、l2 3/10、class weight Balanced/None）。
- Fitness：train grouped 5 折 OOF AUC（主口徑）− 0.0002 × 特徵數（精簡懲罰）。
  不用 validation/test 挑組合；validation 僅在達標後一次確認。
- 族群 24、菁英保留 4、tournament 3、uniform crossover、mask mutation、
  每代注入 2 個隨機移民維持多樣性。種子含：全特徵、單特徵 top 組、
  豪華設施組、容量組、文字組、隨機組。
- Pareto 紀錄：(AUC, −特徵數) 非支配組合。

## Extinction 截止條件（事前定案）

1. **總預算上限**：GA 評估 ≤ 300 個個體（每個體 = 5 折 OOF 分類器）；
   GA 牆鐘 ≤ 2 個 chunk（每 chunk 前景 18 分鐘 / 1080 秒，20/18 執行）；
   全研究（含分群驗證與報告）硬截止 2026-12-16 02:00 Asia/Taipei。
2. **停滯條件**：連續 4 代最佳 fitness 改善 < 0.005 即停。
3. **達標條件**：OOF AUC > 0.75 且 bootstrap 95% 區間下界 > 0.70 即停搜尋、
   進分群/專家驗證。（全特徵基準已達標，故 GA 目的為精簡/推高；
   GA 至少跑 3 代找特徵數 <= 60 的精簡組合，其 AUC > 0.75 時觸發停搜，
   CI 下界在分析步驗證；若 CI 下界 <= 0.70 則不算達標、依停滯/預算條件處理。）
4. **滅絕條件**：族群多樣性崩潰（平均 pairwise Jaccard 距離 < 0.10）
   或連續 3 代無新組合進 Pareto → 重啟一次（保留菁英、其餘重新隨機）；
   第二次仍觸發停滯/滅絕即終止搜尋。
5. **硬截止**：2026-12-16 02:00 Asia/Taipei，未完成部分以陰性/未完成如實報告。

## 分群/專家驗證（僅達標後）

用最佳組合分類器 OOF 機率 p_lux（主口徑訓練；推論不用真實價格）做
soft routing：pred = (1−w(p))·Trial17_OOF + w(p)·expert_OOF，
expert 沿用既有 tail expert 逐筆 OOF，w 形式與參數 leave-fold-out 選擇。
報告整體 / P0–P90 / P90–P99 / P99+ MAE、bias、配對 bootstrap，
與 Trial17 OOF 及先前 MoE 對照；不傷一般房源（P0–P90 惡化 <= 0.30）才算成立。
Validation 一次確認（分類器以全 train fit、expert 沿用既有 validation 產物若可得，
否則只確認 AUC 不確認 MAE 並說明）。

## 執行紀律

20/18 前景 chunk（1080 秒），不假設背景存活；chunk 記錄到
~/workspace/goals/airbnb-autoresearch-iteration-and-tuning/hidden_files/chunk_lifetime_log.md。
中斷評估原參數重跑不跳過（GA 狀態每代落盤、個體結果逐筆 append）。
