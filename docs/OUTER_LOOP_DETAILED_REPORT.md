# Outer Loop Detailed 交互特徵 OOF 報告

日期：2026-12-14（Asia/Taipei）。範圍：train 14,531 筆、grouped 5 折 OOF（fold manifest 與 external_oof 相同，hash 已驗證）；凍結 base 為 G20-06+H1、Optuna t22 參數（iterations 1600、depth 8、lr 0.025595、RMSE loss、log1p 目標）；每候選 = detailed retained_combo 五族（physical/amenities/host/booking/text）+ detailed_matched + 候選欄位；缺失以 fold-train 中位數填補（conditional_impute 除外）。不用 price 做特徵、未碰 validation/test、未改 split/main。保留規則：整體配對 ΔMAE < 0 且配對 bootstrap（2,000 次，seed 201）95% 區間上界 < 0。

## 結論先講

八組候選**全部淘汰、無一保留**（`_retained=[]`），因此未跑 outer_retained_combo，保留組合即原 retained_combo 基準：整體 MAE 65.4422、高價（P90–P99，307–999 美元，n=1,308）MAE 172.1321，差值 0。八組整體 ΔMAE 全為正（+0.048 至 +0.212），即加了交互欄位反而略差；其中 matched_source_missing 的區間完全在 0 以上（顯著變差），其餘區間跨 0。少數候選高價 MAE 微降（property_type −0.482、conditional_impute −0.243、text_physical −0.111、host_structure −0.044），但區間皆跨 0 且整體變差，不符合保留規則。解讀：CatBoost depth 8 已能自行切出這些交互，手作交互欄位多為冗餘、只增加變異。

## 殘差分析發現與假設（retained_combo OOF）

| 子群 | n | MAE | bias（預測−實際） | 中位絕對誤差 |
|---|---:|---:|---:|---:|
| room:Entire home/apt | 8092 | 69.50 | -23.59 | 35.12 |
| room:Hotel room | 82 | 254.06 | -177.56 | 34.79 |
| room:Private room | 6146 | 56.34 | -33.37 | 16.74 |
| room:Shared room | 211 | 101.59 | -76.97 | 17.80 |
| borough:Bronx | 654 | 45.40 | -20.34 | 18.57 |
| borough:Brooklyn | 5420 | 69.31 | -35.91 | 24.71 |
| borough:Manhattan | 5640 | 79.30 | -34.44 | 30.67 |
| borough:Queens | 2614 | 35.21 | -9.61 | 18.87 |
| borough:Staten Island | 203 | 31.06 | +2.36 | 20.54 |
| price:le125 | 7319 | 22.96 | +14.78 | 15.75 |
| price:126_306 | 5763 | 44.76 | -9.72 | 34.85 |
| price:307_999 | 1308 | 172.13 | -137.78 | 141.50 |
| price:gt999 | 141 | 2126.18 | -2118.82 | 752.67 |
| matched | 9206 | 55.22 | -21.17 | 22.94 |
| unmatched | 5325 | 83.11 | -43.54 | 28.28 |
| only2026 | 4991 | 51.87 | -18.44 | 23.44 |
| only2019 | 1668 | 65.85 | -31.31 | 22.55 |
| both_years | 2547 | 54.82 | -19.89 | 22.15 |
| neither | 5325 | 83.11 | -43.54 | 28.28 |

發現：
- 系統性低估隨價格帶放大：≤125 美元 bias +14.78（高估），126–306 為 −9.72，307–999 為 −137.78，>999（n=141）MAE 2,126.18、bias −2,118.82。整體 RMSE/R² 被 >999 尾端主導（基準整體 RMSE 866.89、R² 0.027），不可與 validation 的 RMSE/R² 直接比；高價指標只看 307–999。
- Hotel room（n=82）MAE 254.06、Shared room（n=211）101.59，中位絕對誤差卻只有 34.79/17.80，誤差集中在少數極端高價房源。
- 曼哈頓 MAE 79.30、Brooklyn 69.31 遠高於 Queens 35.21、Staten Island 31.06（bias 唯一為正 +2.36）。
- matched（n=9,206）MAE 55.22 vs unmatched（n=5,325）83.11；只在 2026 者 51.87 最好，只在 2019 者 65.85、兩年都在 54.82。detailed 欄位對 unmatched 只能填補，是主要誤差來源之一。
由此提出八組假設：物理容量×房型、設施×整套/曼哈頓、房東結構、預訂行為交互、文案×物理、來源/缺失指標、property_type 細分類、條件填補。逐項結果如下，皆未成立。

## 候選清單：假設與公式

### physical_interactions
- 假設：容量/浴室的價格效應隨房型不同，樹模型未必充分切出比例型訊號。
- 公式：acc_x_entire=accommodates×Entire；acc_x_private=accommodates×Private；bath_shared_x_private=bath_shared×Private；bathrooms_per_acc=bathrooms_num/max(accommodates,1)；acc_log=log1p(accommodates)；guests_included_ratio=guests_included/max(accommodates,1)；beds_minus_bedrooms=detailed_beds−detailed_bedrooms；acc_minus_beds=accommodates−detailed_beds

### amenities_interactions
- 假設：設施價值隨整套/曼哈頓而放大，大樓型設施需合成指標。
- 公式：amen_count_x_entire=amenities_count×Entire；luxury_x_manh=amenities_luxury_count×Manhattan；building_score=doorman+elevator+gym+building_staff（NaN 以 nansum 處理）；building_x_entire=building_score×Entire；amen_per_acc=amenities_count/max(accommodates,1)；washer_dryer_both=washer×dryer；amen_count_log=log1p(amenities_count)

### host_structure
- 假設：房東房源組合結構（整套/私人/共用占比）與回覆/接受率反映專業化定價。
- 公式：calc_entire/private/shared_count=calculated_host_listings_count_* 原值；calc_private_share=private/max(entire+private+shared,1)；calc_entire_share 同理；host_response_rate、host_acceptance_rate 原值；superhost_x_entire=host_is_superhost×Entire；host_listings_log=log1p(host_listings_count)

### booking_interactions
- 假設：即時預訂與可訂天數/入住率的交互反映需求與定價策略，長租門檻 30 晚分段。
- 公式：instant_x_short=instant_bookable×(minimum_nights<30)；instant_x_long=instant_bookable×(minimum_nights≥30)；avail30_ratio=availability_30/30；avail90_ratio=availability_90/90；occupancy_x_avail90=estimated_occupancy_l365d×availability_90/90；min_nights_avg_diff=minimum_nights_avg_ntm−minimum_nights；reviews_l30d_x_instant=number_of_reviews_l30d×instant_bookable

### text_physical
- 假設：文案關鍵字總量與奢華/景觀/家具詞在整套、曼哈頓、長租情境下溢價不同。
- 公式：kw_sum=Σ desc_kw_*；kw_luxury_x_entire=desc_kw_luxury×Entire；desc_len_log=log1p(description_len)；kw_furnished_x_long=desc_kw_furnished×(minimum_nights≥30)；kw_view_x_manh=desc_kw_view×Manhattan；kw_sum_x_entire=kw_sum×Entire

### matched_source_missing
- 假設：detailed 來源年份與各族缺失比例本身可能帶存續/品質訊號。
- 公式：in_2026=detailed_in_2026；in_2019=detailed_in_2019；both_years=in_2026×in_2019；miss_<族>=該保留族欄位缺失比例（physical/amenities/host/booking/text）

### property_type
- 假設：property_type 細分類（condo/loft/townhouse/serviced apartment 等）超出 room_type 的定價差異。
- 公式：前 12 類 one-hot ptype_0…ptype_11（Entire rental unit、Private room in rental unit、Entire condo、Private room in home、Entire home、Entire loft、Private room in condo、Entire townhouse、Entire serviced apartment、Private room in townhouse、Entire apartment、Entire guest suite）；ptype_other=非前 12 類且非空

### conditional_impute
- 假設：全域中位數填補把 unmatched 拉向整體典型值；依房型×行政區條件填補應更貼近子群。
- 公式：無新欄位；缺失值改以 fold-train 內 (room_type, neighbourhood_group) 分組中位數填補（分組無有限值時退回全域 fold-train 中位數）

## 逐項 OOF 結果

基準 retained_combo：整體 MAE 65.4422／RMSE 866.89／R² 0.0266／bias -29.37；高價 MAE 172.1321／RMSE 218.35／R² -0.8020／bias -137.78；matched MAE 55.2210（n=9,206）；unmatched MAE 83.1130（n=5,325）。

| 候選 | 整體 MAE | 整體 RMSE | 整體 R² | 整體 bias | 高價 MAE | 高價 RMSE | 高價 R² | 高價 bias | Δ整體 [95% CI] | Δ高價 [95% CI] | matched MAE（Δ [CI]） | unmatched MAE（Δ [CI]） | 判定 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|---|
| physical_interactions | 65.5718 | 866.92 | 0.0265 | -29.47 | 172.5733 | 218.16 | -0.7988 | -138.54 | +0.1296 [-0.067, +0.336] | +0.4412 [-1.123, +1.985] | 55.3756（+0.1546 [-0.120, +0.446]） | 83.1993（+0.0863 [-0.208, +0.379]） | 淘汰 |
| amenities_interactions | 65.6438 | 866.80 | 0.0268 | -29.39 | 172.8269 | 218.79 | -0.8093 | -138.76 | +0.2016 [-0.021, +0.416] | +0.6948 [-0.824, +2.218] | 55.4438（+0.2228 [-0.063, +0.518]） | 83.2778（+0.1648 [-0.136, +0.457]） | 淘汰 |
| host_structure | 65.5287 | 866.94 | 0.0264 | -29.42 | 172.0884 | 216.82 | -0.7769 | -138.84 | +0.0865 [-0.112, +0.285] | -0.0437 [-1.500, +1.473] | 55.3068（+0.0859 [-0.173, +0.358]） | 83.2005（+0.0875 [-0.226, +0.377]） | 淘汰 |
| booking_interactions | 65.4902 | 866.93 | 0.0265 | -29.63 | 172.3198 | 218.70 | -0.8078 | -139.19 | +0.0480 [-0.152, +0.244] | +0.1877 [-1.308, +1.741] | 55.2818（+0.0608 [-0.207, +0.327]） | 83.1387（+0.0257 [-0.269, +0.308]） | 淘汰 |
| text_physical | 65.5613 | 866.95 | 0.0264 | -29.45 | 172.0211 | 217.51 | -0.7882 | -139.22 | +0.1190 [-0.076, +0.325] | -0.1110 [-1.532, +1.333] | 55.3989（+0.1779 [-0.104, +0.456]） | 83.1302（+0.0172 [-0.292, +0.301]） | 淘汰 |
| matched_source_missing | 65.6543 | 866.99 | 0.0263 | -29.52 | 172.1818 | 218.69 | -0.8077 | -138.38 | +0.2121 [+0.024, +0.409] | +0.0497 [-1.377, +1.557] | 55.4763（+0.2554 [-0.008, +0.524]） | 83.2504（+0.1373 [-0.143, +0.401]） | 淘汰 |
| property_type | 65.5462 | 866.95 | 0.0264 | -29.54 | 171.6503 | 217.70 | -0.7913 | -138.61 | +0.1040 [-0.090, +0.287] | -0.4818 [-1.799, +0.781] | 55.2965（+0.0755 [-0.177, +0.331]） | 83.2663（+0.1533 [-0.106, +0.414]） | 淘汰 |
| conditional_impute | 65.5918 | 866.86 | 0.0266 | -29.23 | 171.8894 | 218.07 | -0.7974 | -138.19 | +0.1495 [-0.084, +0.378] | -0.2428 [-1.949, +1.372] | 55.5282（+0.3073 [-0.003, +0.598]） | 82.9899（-0.1231 [-0.530, +0.241]） | 淘汰 |

註：Δ 為候選 − 基準的配對 MAE 差，正值代表變差。conditional_impute 對 unmatched 是唯一改善者（Δ −0.123 [−0.530, +0.241]），但 matched 變差 +0.307 [−0.003, +0.598]、整體 +0.150，淨效果為負；若未來只對 unmatched 路由使用條件填補，屬新假設，需另行 OOF 驗證，本輪不成立。

## 保留組合

無保留組，不跑 outer_retained_combo。保留組合 OOF = retained_combo 基準：整體 65.4422、高價 172.1321，與基準 65.4422/172.1321 差值 0.0000/0.0000。本輪未跑 validation（依協議先 OOF、成立才進 validation；無一成立）。

## Vintage／存續偏誤提醒
- detailed 欄位混 2019 與 2026 兩 vintage（重複優先 2026、2019 補缺），與 2024 目標年份不一致；matched 者是能存續/被兩次快照收錄的房源，本身可能較穩定，matched 的低誤差不能直接外推到新房源。
- unmatched（36.6%）detailed 欄位全靠填補，MAE 83.11 明顯較差；任何以 matched 為主的改善都須分開報 matched/unmatched，本報告已照做。
- property_type、host 回覆/接受率等欄位在不同 vintage 的定義與覆蓋可能不同；本輪雖淘汰，未來若重用須先核對欄位定義一致性。
- >999 美元尾端（n=141）主導整體 RMSE/R² 與 bias；雙目標評估仍以整體 MAE 與 P90–P99 MAE 為準。

## 復現指令
```sh
cd ~/workspace/airbnb-autoresearch-copy
OUTER_LOOP_CHUNK_SECS=1080 ~/workspace/airbnb-autoresearch-venv/bin/python \
  ~/workspace/airbnb-autoresearch-prepared/external_features/scripts/outer_loop_detailed.py
```
腳本 resumable、每 fit 落盤（outer_loop/*_fold{k}.npz/.json），刪除該目錄即全重跑（8 組 × 5 折）；產出 outer_loop_results.json、residual_analysis.json、manifest.json。分支：GitHub experiments/review-response-2026-12-13（docs/ 本報告、scripts/outer_loop_detailed.py）；main 未改。

## 補跑：八組全加（outer_all_eight，2026-12-14 使用者批准）

設定：retained 五組 detailed + 八組交互候選全加（含 conditional_impute 條件填補前處理），train grouped 5 折 OOF，fold 與參數同上，未用 price、未碰 validation/test。執行中程序被 SIGTERM 中斷一次（fold 0–2 已落盤），續跑 fold 3–4 補滿，未跳過。

| 設定 | 整體 MAE | 整體 RMSE | 整體 R² | 整體 bias | 高價 MAE | 高價 RMSE | 高價 R² | 高價 bias | Δ整體 [95% CI] | Δ高價 [95% CI] | matched MAE（Δ [CI]） | unmatched MAE（Δ [CI]） | 判定 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|---|
| outer_all_eight | 65.4934 | 866.91 | 0.0265 | -29.48 | 171.8802 | 218.02 | -0.7965 | -138.93 | +0.0512 [-0.208, +0.303] | -0.2519 [-2.183, +1.495] | 55.3577（+0.1368 [-0.192, +0.449]） | 83.0163（-0.0967 [-0.506, +0.263]） | 不保留 |

判定：八組全加整體仍差於 retained_combo 基準 65.4422（Δ +0.0512，區間跨 0），高價略好 -0.2519 但區間跨 0，未證明互補增益。逐組淘汰與全加淘汰結論一致，保留組合維持 retained_combo，不進 validation。
