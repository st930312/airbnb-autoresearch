# 高 AUC 組合特徵搜尋報告 — 2026-12-15

正式模型 Trial17 未覆蓋；test 未讀、未用於選組合；validation 僅一次確認 AUC，
未用於挑組合。設計與 extinction 條件於搜尋開始前定案於
`DESIGN_AND_EXTINCTION.md`，未事後改門檻。

## 0. 先校正前提：0.666 不是組合上限

先前「區辨 AUC 最高 0.666」是**單一特徵**（baths）、對照 P99+ vs P90–P99。
組合分類器早已更高（clf999 對全體 0.9397）。本研究主口徑定為對分群路由
真正有意義的難分對照：

- **主目標**：真豪華 `999 < price <= 2500`（n=120）vs `306 < price <= 999`（n=1308）；
  price>2500 共 21 筆排除於兩類外（疑似標籤噪音集中段），另報其分數。
- 次目標只報告：>999 vs 其餘、999–2500 vs <=999、>306 vs 其餘、>500 vs 306–500。
- 單特徵主口徑最高：availability_90 0.675、availability_60 0.674、
  bathrooms_num 0.660（pooled 描述性）。

## 1. GA 搜尋與 extinction 觸發

候選池 233 欄 = Trial17 194 欄（fold-safe）+ 39 工程交互（豪華設施組合、
容量/浴室交互、文字關鍵字組合、距離×豪華等；不用 price、不用同房源歷史價格）。
GA：族群 24、菁英 4、tournament 3、uniform crossover、mutation、每代 2 移民；
fitness = grouped 5 折 OOF AUC − 0.0002×特徵數；分類器參數亦為基因。

Extinction 條件（事前定案）與實際觸發：

| 條件 | 定案 | 實際 |
|---|---|---|
| 總預算 | ≤300 評估、≤2 chunk | 92 評估、1 chunk（21:08–21:20 CST，前景 1080s 上限內） |
| 停滯 | 連續 4 代最佳 fitness 改善 <0.005 停 | 未觸發（gen best fit 0.8100→0.8100→0.8324→0.8324） |
| 達標 | AUC>0.75 且 CI 下界>0.70 停並進驗證 | **觸發**：gen3 完成後停（精簡組合 AUC 0.8404，CI 下界 0.804） |
| 滅絕 | 多樣性<0.10 或連續 3 代無新 Pareto → 重啟一次，第二次終止 | 未觸發（多樣性 0.92→0.80，每代皆有新 Pareto） |
| 硬截止 | 2026-12-16 02:00 CST | 未觸發 |

## 2. 最佳組合 AUC（train grouped OOF）

| 組合 | 特徵數 | 主口徑 AUC | 95% CI | >999 vs 其餘 | 999–2500 vs <=999 |
|---|---:|---:|---|---:|---:|
| GA 最佳精簡（gen2 子代） | 40 | **0.8404** | [0.804, 0.873] | 0.9275 | 0.9258 |
| 全特徵 Trial17 schema | 194 | 0.8324 | [0.791, 0.871] | 0.9040 | 0.9119 |
| 單特徵最佳 availability_90 | 1 | 0.675 | — | — | — |
| 種子 uni_top40 / engineered_only | 40 / 39 | 0.7249 / 0.7310 | — | — | — |

GA 最佳 40 欄：neighbourhood, room_type, calculated_host_listings_count, license,
baths, agent_property_from_title_v1, agent_review_age_cap_v1,
agent_recent_established_v1, accommodates, detailed_bedrooms, guests_included,
amen_doorman, amen_pool, amen_lockbox, amen_keypad, amen_smoke_alarm,
amen_luggage_dropoff, amen_shampoo, amen_ethernet, amen_dining_table,
maximum_nights_capped, availability_30, number_of_reviews_l30d, name_len,
desc_kw_balcony, desc_kw_doorman, desc_kw_gym, desc_kw_pet, desc_kw_washer,
lon2, dist_times_sq, kmeans_dist, kmeans_margin, eng_luxury_amen_x_accomm,
eng_desc_len_x_kw, eng_superhost_x_listings, eng_inv_dist_williamsburg_x_luxury,
eng_private_bath_x_accomm, eng_amen_count_x_bath, eng_verif_x_super。
參數：CatBoost 300 iter / depth6 / lr0.03 / l2 10 / Balanced。
Pareto 前緣（AUC, 欄數）：(0.7305,13) (0.7619,20) (0.7907,24) (0.8383,31) (0.8404,40)。

主口徑 precision/recall（GA 組合，盛行率 8.4%）：門檻 0.5 → P 0.315 / R 0.517；
0.7 → P 0.486 / R 0.283；0.9 → P 0.889 / R 0.067。全特徵門檻 0.5 → P 0.568 / R 0.350。
>2500 筆 GA 分數中位 0.526（全特徵 0.067）：GA 組合把噪音段也判為豪華，
全特徵則多半不判——與「噪音不可區辨」一致，GA 在 OOF 上部分擬合了噪音段特徵。

## 3. Validation 一次確認（未用於挑組合）

全 train fit 後 validation 主口徑（pos 22 / neg 288）：
GA 精簡組合 AUC **0.7429** CI [0.627, 0.853]；全特徵 **0.7947** CI [0.694, 0.890]。
即 GA 在 92 次 OOF 評估中挑出的最佳組合有選擇過擬合（OOF 0.840 → validation 0.743，
且低於全特徵）；全特徵組合的區辨力較可信，仍 >0.75 門檻（點估計）。
n_pos=22 使 validation CI 很寬，不宜過度解讀差距，但方向明確：
**不要用 GA 精簡組合取代全特徵分類器**。

## 4. 分群/專家路由驗證（OOF，leave-fold-out 選參數）

p = 分類器 OOF 機率（推論不用真實價格）；expert 沿用既有 tail expert OOF；
Trial17 OOF 整體 64.619 / P0–P90 32.359 / P90–P99 166.701 / P99+ 2110.811。

| 路由 | 整體 MAE | P0–P90 | P90–P99 | P99+ | 整體 Δ vs Trial17 [95% CI] |
|---|---:|---:|---:|---:|---|
| 先前 MoE（P(y>306) 路由） | 64.582 | 32.596 | 164.474 | 2105.612 | −0.037 |
| GA p 校準 pred×(1+c·p) | 64.626 | 32.751 | 165.116 | 2089.881 | +0.007 [−0.089, +0.101] |
| 全特徵 p 校準 pred×(1+c·p), c=0.2 | 64.440 | 32.636 | 166.473 | 2068.728 | −0.179 [−0.382, +0.013] |
| GA p 門控校準（事後探索，見下） | 64.264 | 32.453 | 170.656 | 2028.751 | −0.355 [−0.758, +0.051] |
| 全特徵 p 門控校準（事後探索） | 64.399 | 32.443 | 169.034 | 2058.686 | −0.220 [−0.537, +0.105] |

- 事前設計的路由（expert soft blend 與乘法校準，LFO 選參）全部選中乘法校準，
  expert blend 未被選中。GA p 版整體無改善且 P0–P90 惡化 +0.392（超過事前
  +0.30 上限）；全特徵 p 版整體 −0.179（CI 跨 0）、P99+ −42.1（−2.0%，CI 不跨 0）、
  P0–P90 +0.278。
- 門控校準（僅 base pred>500 時放大，c≈0.4）為**看到上表後的事後探索**，
  非事前設計：整體 −0.355 / P99+ −82.1（−3.9%），但 P90–P99 惡化 +3.96，
  整體 CI 跨 0。只能列為待獨立資料驗證的候選，不能宣稱成立。
- 結論：高 AUC（0.83）分群**存在**，但兌現為 MAE 改善仍小。原因與先前一致：
  盛行率低使 precision 在可用 recall 下僅 0.3–0.6，誤判成本吃掉收益；
  P99+ 金額由 >2500 噪音段主導（MAE 9873），任何路由都修不了。
  P99+ 降 50% 仍不可達；本研究未改變此結論，但把「分不開」修正為
  「分得開真豪華（AUC 0.83），兌現率低」。

## 5. 交付與復現

- 程式碼：`scripts/ga_auc_search.py`、`scripts/analyze_and_route.py`
- 結果：`results/ga_state.json`（92 評估全紀錄）、`results/analysis_results.json`、
  `results/routing_oof_per_row.csv`、`results/oof_probs.npz`、`results/univariate_auc.json`
- 復現：`AIRBNB_DATA_ROOT=<prepared> AIRBNB_REPO_ROOT=<repo> python scripts/ga_auc_search.py --max-secs 1080`
  後跑 `analyze_and_route.py`。注意 ga_high_autonomy.py 已改為可攜路徑
  （環境變數），且其報告字串曾有一處引號損壞已修復。
- Chunk 紀錄已寫入 chunk_lifetime_log.md。
