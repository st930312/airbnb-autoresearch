# Detailed 特徵分組 OOF 報告（DETAILED_OOF_REPORT）

日期：2026-12-14。執行環境：本地 `airbnb-autoresearch-copy`（experiments/merged 工作副本）+ `external_features/scripts/detailed_oof.py`，前景分段（每 20 分鐘跑 18 分鐘）串行續跑；本報告歸檔於 GitHub `experiments/review-response-2026-12-13` 分支 `docs/` 與 Drive「Airbnb AutoResearch」，未改 main。**只用 train（14,531 筆）做 grouped 5 折 OOF，未用 price 做特徵，未碰 valid_y/test_y，未跑 validation，test 未開封。**

## 結論先行

- 六組中 **五組保留：physical、amenities、host、booking、text**；**review_scores 淘汰**（整體配對差值 +0.159，95% 區間 [-0.115, +0.452] 跨 0 且點估計變差）。保留判定為腳本既定規則：整體配對差值 < 0 且 95% 區間上界 < 0。
- 單組增量最強是 **booking -1.058**（區間 [-1.428, -0.708]），其次 amenities -0.926（[-1.286, -0.595]）、physical -0.448（[-0.765, -0.140]）、host -0.412（[-0.669, -0.165]）、text -0.380（[-0.643, -0.115]）。高價段（P90–P99，n=1,308）只有 booking（-2.888，[-5.232, -0.668]）與 amenities（-4.028，[-6.216, -1.664]）區間不跨 0。
- **保留五組疊加（retained_combo）整體 MAE 67.9189 → 65.4422，配對差值 -2.477（[-2.935, -2.031]）；高價 MAE 179.5922 → 172.1321，差值 -7.460（[-10.335, -4.597]）。** 這是 train OOF 增量，不可與 validation 54.5529 直接比，也尚未經 validation 證明。
- **full_six（六組全加）比 retained_combo 差**：整體 65.6605（差值 -2.258，[-2.718, -1.803]）、高價 172.5091（-7.083，[-10.069, -4.222]）；即多加 review_scores 使整體多 +0.218、高價多 +0.377，與單組淘汰判定一致。
- **增量幾乎全來自 matched 子群，且 unmatched 在疊加後顯著變差**：retained_combo matched（n=9,206）差值 -4.419（[-5.122, -3.762]），unmatched（n=5,325）差值 **+0.881（[+0.389, +1.377]）**。對配不到 detailed 的房源（36.6%），目前的中位數填補 + `detailed_matched` 旗標不但沒幫助、疊加後還傷害；這是下一步設計必須先處理的點，不能只看整體平均就宣稱全面有效。
- 解讀邊界：detailed 為 2019 + 2026 兩版合併（2026 優先、2019 補缺，使用者 2026-12-14 決定不管時間）；2026 欄位含相對 2024 目標的未來狀態（superhost、review 分項、availability、booking 等），2019 欄位為五年前狀態。增量證明的是「在此 vintage 混雜與存續偏誤條件下、對凍結 base 的 OOF 增量」，不是事前可得資訊下的泛化證明。base 參數/genome 經 validation 適應性挑選，OOF 差值亦為「在此 base 條件下」的增量。

## 方法

- 配置：base + 六組單獨加入 + retained_combo + full_six，共 8 個新配置 × 5 折 = 40 fits（base OOF 預測沿用 `external_features/oof/base_fold*.npz`，未重跑）。Grouped 5 折沿用既有 `partition()`，fold hash `e7a840ce60dd3d50…`，與 external OOF 相同切分（腳本以 hash 驗證）。
- Base 凍結：G20-06+H1 t22 genome（13 ops，含 `agent_bath_privacy_v1`）與 t22 超參數（iterations 1600、depth 8、lr 0.02560、l2 5.2389、subsample 0.9084、random_strength 0.2553、Bernoulli/Depthwise/Plain、RMSE loss、seed 42、CatBoost 1.2.10；以 log1p(price) 訓練、expm1 還原）；加組時不重新調參。
- 家族欄數：physical 9 欄, amenities 69 欄, review_scores 9 欄, host 9 欄, booking 11 欄, text 51 欄。每配置另加 `detailed_matched` 旗標；缺值以該折訓練部分中位數填補（fold-safe）。特徵表不含任何價格欄（price/weekly/monthly/security_deposit/cleaning_fee/extra_people/estimated_revenue 等皆排除），歷史價格未入模。
- 配對差值：同一批 OOF 逐筆絕對誤差差值（配置 − base），2,000 次 bootstrap 95% 區間（逐列重抽、seed 201；區間可能比 fold-group 重抽偏窄，解讀時留意）。高價段定義 306 < price ≤ 999（train P90–P99，n=1,308）。
- 整體 RMSE（約 867）與 R²（約 0.025）被 train 中 P99+ 極端價格離群值主導（base P99+ MAE 約 2,140），各配置間差異極小，不宜用來判讀增量；主要判讀看整體/高價 MAE 配對差值與區間。bias 為預測 − 實際平均，高價段系統性低估（base -144.05）只被 retained_combo 改善到 -137.78，未消除。

## 主結果（train grouped 5 折 OOF）

### 整體（n=14,531）

| 配置 | 整體 MAE | RMSE | R² | bias | 配對差值 | 95% 區間 | 判定 |
|---|---:|---:|---:|---:|---:|---|---|
| base（G20-06+H1 t22） | 67.9189 | 867.49 | 0.0252 | -29.91 | +0.0000 | [+0.000, +0.000] | 基準 |
| physical | 67.4711 | 867.16 | 0.0259 | -29.82 | -0.4478 | [-0.765, -0.140] | 保留 |
| amenities | 66.9933 | 867.30 | 0.0256 | -29.82 | -0.9256 | [-1.286, -0.595] | 保留 |
| review_scores | 68.0776 | 867.51 | 0.0252 | -29.95 | +0.1587 | [-0.115, +0.452] | 淘汰 |
| host | 67.5066 | 867.40 | 0.0254 | -29.93 | -0.4123 | [-0.669, -0.165] | 保留 |
| booking | 66.8613 | 867.19 | 0.0259 | -29.65 | -1.0577 | [-1.428, -0.708] | 保留 |
| text | 67.5386 | 867.49 | 0.0252 | -30.03 | -0.3803 | [-0.643, -0.115] | 保留 |
| retained_combo（保留五組疊加） | 65.4422 | 866.89 | 0.0266 | -29.37 | -2.4767 | [-2.935, -2.031] | 對照組合 |
| full_six（六組全加） | 65.6605 | 866.96 | 0.0264 | -29.39 | -2.2584 | [-2.718, -1.803] | 對照組合 |

### 高價段 P90–P99（n=1,308）

| 配置 | 高價 MAE | RMSE | R² | bias | 配對差值 | 95% 區間 |
|---|---:|---:|---:|---:|---:|---|
| base（G20-06+H1 t22） | 179.5922 | 226.66 | -0.9418 | -144.05 | +0.0000 | [+0.000, +0.000] |
| physical | 178.1071 | 223.89 | -0.8946 | -142.66 | -1.4851 | [-3.463, +0.539] |
| amenities | 175.5646 | 221.98 | -0.8625 | -143.11 | -4.0276 | [-6.216, -1.664] |
| review_scores | 180.0991 | 226.82 | -0.9446 | -145.23 | +0.5069 | [-1.280, +2.380] |
| host | 178.5181 | 225.14 | -0.9159 | -144.63 | -1.0741 | [-2.659, +0.528] |
| booking | 176.7044 | 222.92 | -0.8782 | -143.50 | -2.8879 | [-5.232, -0.668] |
| text | 179.0262 | 225.42 | -0.9205 | -145.06 | -0.5660 | [-2.351, +1.122] |
| retained_combo（保留五組疊加） | 172.1321 | 218.35 | -0.8020 | -137.78 | -7.4601 | [-10.335, -4.597] |
| full_six（六組全加） | 172.5091 | 218.78 | -0.8091 | -138.12 | -7.0832 | [-10.069, -4.222] |

逐 fold 整體 MAE（fold 0–4）：
- physical：88.43 / 58.87 / 66.25 / 63.25 / 60.94
- amenities：88.46 / 58.35 / 66.11 / 61.81 / 60.61
- review_scores：88.83 / 59.73 / 66.83 / 63.35 / 62.01
- host：88.45 / 58.59 / 66.32 / 63.22 / 61.33
- booking：87.73 / 58.40 / 65.89 / 62.23 / 60.43
- text：88.57 / 59.05 / 66.20 / 63.25 / 61.00
- retained_combo（保留五組疊加）：86.63 / 56.83 / 64.03 / 60.67 / 59.41
- full_six（六組全加）：86.67 / 57.37 / 64.13 / 61.00 / 59.50

## matched / unmatched 子群

train 配對率 63.4%（matched 9,206 / unmatched 5,325）。matched 價格中位數 125、unmatched 130（存續偏誤，見 DETAILED_EDA_REPORT）；base MAE matched 59.6396、unmatched 82.2324，兩群難度本就不同。

| 配置 | matched MAE | matched 差值 | 95% 區間 | unmatched MAE | unmatched 差值 | 95% 區間 |
|---|---:|---:|---|---:|---:|---|
| base（G20-06+H1 t22） | 59.6396 | +0.0000 | [+0.000, +0.000] | 82.2324 | +0.0000 | [+0.000, +0.000] |
| physical | 58.7136 | -0.9260 | [-1.365, -0.498] | 82.6112 | +0.3787 | [-0.028, +0.786] |
| amenities | 58.0485 | -1.5911 | [-2.077, -1.103] | 82.4573 | +0.2248 | [-0.191, +0.666] |
| review_scores | 59.8634 | +0.2238 | [-0.162, +0.638] | 82.2785 | +0.0461 | [-0.313, +0.407] |
| host | 58.9611 | -0.6785 | [-1.013, -0.327] | 82.2804 | +0.0480 | [-0.331, +0.396] |
| booking | 57.8769 | -1.7627 | [-2.289, -1.264] | 82.3936 | +0.1612 | [-0.246, +0.570] |
| text | 58.9998 | -0.6398 | [-1.025, -0.263] | 82.3007 | +0.0683 | [-0.319, +0.427] |
| retained_combo（保留五組疊加） | 55.2210 | -4.4186 | [-5.122, -3.762] | 83.1130 | +0.8806 | [+0.389, +1.377] |
| full_six（六組全加） | 55.3898 | -4.2498 | [-4.885, -3.609] | 83.4167 | +1.1843 | [+0.669, +1.748] |

單組時 unmatched 差值皆為小幅正值且區間跨 0（physical +0.379、amenities +0.225、host +0.048、booking +0.161、text +0.068；review_scores +0.046）；疊加後 retained_combo +0.881、full_six +1.184，區間皆不跨 0。也就是說 detailed 欄位對 matched 是真增量，對 unmatched 的中位數填補值在多組疊加時累積成系統性傷害。後續設計選項（待拍板，未在本報告執行）：unmatched 專屬模型/分支、缺值改為模型原生 NaN 處理、或只對 matched 啟用 detailed 區塊並對 unmatched 回退 base。

## 依房型效果（MAE，括號為對 base 差值）

子群 n：Entire home/apt 8,092、Private room 6,146、Shared room 211、Hotel room 82。Shared/Hotel 樣本小、未算配對區間，僅作方向參考。

| 配置 | Entire | Private | Shared | Hotel |
|---|---:|---:|---:|---:|
| base（G20-06+H1 t22） | 72.53 | 58.02 | 103.93 | 262.26 |
| physical | 72.31 (-0.22) | 57.41 (-0.61) | 101.99 (-1.93) | 255.71 (-6.55) |
| amenities | 71.33 (-1.20) | 57.52 (-0.50) | 103.46 (-0.47) | 255.79 (-6.47) |
| review_scores | 72.89 (+0.36) | 57.96 (-0.06) | 103.92 (-0.01) | 259.15 (-3.11) |
| host | 72.12 (-0.41) | 57.68 (-0.34) | 103.64 (-0.29) | 255.91 (-6.35) |
| booking | 71.30 (-1.23) | 57.26 (-0.76) | 102.97 (-0.96) | 255.83 (-6.43) |
| text | 72.13 (-0.40) | 57.68 (-0.34) | 103.58 (-0.35) | 260.45 (-1.81) |
| retained_combo（保留五組疊加） | 69.50 (-3.03) | 56.34 (-1.67) | 101.59 (-2.34) | 254.06 (-8.20) |
| full_six（六組全加） | 69.78 (-2.75) | 56.50 (-1.52) | 101.67 (-2.25) | 252.79 (-9.47) |

retained_combo 對 Entire -3.03、Private -1.67、Shared -2.34、Hotel -8.20，四種房型方向一致改善；單組中 booking 與 amenities 對 Entire 改善最大（約 -1.23 / -1.20），physical 對 Private（-0.61）與 Shared（-1.93）相對突出，與 bath_shared/accommodates 的 EDA 強度一致。review_scores 唯一變差主要在 Entire（+0.36）。

## 疊加組合 vs 單組加總、full_six 對照

- 保留五組單組差值加總 -3.2237，retained_combo 實際 -2.4767：疊加保留約 77% 的單組加總，約 0.747 為組間重疊（amenities/booking/text/host 訊號部分共線），屬預期內的次可加性，不是失效。
- 六組單組加總 -3.0651，full_six 實際 -2.2584。full_six 整體與高價皆差於 retained_combo（+0.218 / +0.377），且 unmatched 傷害更大（+1.184 vs +0.881）；review_scores 不應因「全加比較完整」而保留。
- 高價段同理：retained_combo -7.460 優於 full_six -7.083；單組高價增量主要來自 amenities 與 booking，其餘三組高價區間跨 0，疊加後區間不跨 0。

## 未入家族的強欄位註記

以下欄位在 detailed 特徵表中、EDA 與 log price 關係強，但未被分入本次六家族，因此**本次未測試、不得宣稱有效**；列出供下一輪事先宣告候選：

| 欄位 | Spearman（train, log price） | train 缺值率 | 備註 |
|---|---:|---:|---|
| calculated_host_listings_count_private_rooms | -0.468 | 48.1% | 全欄位第 3 強，僅次於 bath_shared、accommodates；host 旗下 private room 數，疑為房型/host 規模代理，覆蓋僅 matched 的 81.9% |
| calculated_host_listings_count_entire_homes | +0.259 | 48.1% | 與上欄成對，host 旗下 entire home 數 |
| detailed_minimum_nights | -0.074 | 36.7% | 原始資料已有 minimum_nights 及其衍生 ops，增量預期小 |
| detailed_availability_365 | +0.061 | 36.6% | booking 家族只用了 availability_30/60/90/eoy，未含 365 |
| detailed_number_of_reviews / detailed_reviews_per_month | -0.013 / -0.021 | 36.6% / 37.5% | 單變量弱，且與 base review 相關 ops 重疊 |

另：categorical 欄（property_type、bed_type、neighbourhood_cleansed、zipcode、host_response_time 等）保留在特徵表但未入本次數值家族，未測試。下一輪若要試 calculated_host_listings_count_*，應事先宣告為 host 家族擴充或獨立小組，對凍結 base（或 retained_combo）做同 protocol OOF，並同樣分 matched/unmatched 報告，避免事後挑欄。

## vintage 與存續偏誤提醒

- **Vintage**：2026 detailed（29,918 列）優先、2019 detailed（48,377 列）補缺，使用者已決定不管時間、重點在特徵求價格與未來應用。但 booking（availability、estimated_occupancy、number_of_reviews_l30d/ly）、host（superhost、listings count）、review 分項等 2026 狀態相對 2024 刊登價屬未來資訊；若未來應用場景是「上架當下估價」，這些欄位的可得性與分布會不同，增量可能縮水。physical/amenities/text 相對穩定，vintage 風險較低。
- **存續偏誤**：能配到 2019/2026 的房源是存續到該年份或較早存在的子集（train 63.4%）；matched 中位數 125 vs unmatched 130、base MAE 59.64 vs 82.23。增量結論主要適用於 matched 型房源；unmatched 疊加變差已如上節量化。valid/test 配對率相近（62.8% / 64.5%），但本報告未碰其標籤。
- **不使用歷史價格**：依使用者 2026-12-14 決定，price 及價格衍生欄全程未入模；本增量來自其他特徵，不是同房源歷史價記憶。
- 下一步（待使用者決定，本 watchdog 未執行）：(a) 先處理 unmatched 傷害再談 validation；(b) 以 retained_combo 為新候選跑一次 validation（注意 adaptive overfitting 累積、test 仍封存）；(c) 事先宣告 calculated_host_listings_count_* 小組 OOF；(d) 重新調參（特徵集合已變，t22 參數未必最適）。

## 產物與復現

- 結果：`external_features/detailed_oof/detailed_oof_results.json`（含 `_retained` 清單）、`manifest.json`（fold hash、參數、ops、家族欄位）、逐 fold JSON+npz（8 配置 × 5 折），本地保存；報告與 results JSON 上傳 Drive「Airbnb AutoResearch」，報告與腳本上 GitHub `experiments/review-response-2026-12-13` 分支。
- 腳本：`external_features/scripts/detailed_oof.py`（resumable、每 fit 落盤、被中斷 fit 下段以原配置重跑不跳過）。

```
cd ~/workspace/airbnb-autoresearch-copy && DETAILED_OOF_CHUNK_SECS=1080 ~/workspace/airbnb-autoresearch-venv/bin/python ~/workspace/airbnb-autoresearch-prepared/external_features/scripts/detailed_oof.py
```

