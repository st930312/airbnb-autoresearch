# 外部特徵 EDA 報告（步 1 連結驗證複核 + 步 2 完整 EDA）

日期：2026-12-13。範圍：主要階段 24 欄環境特徵為主；延伸欄位（非價格歷史 8 欄、歷史價格 2 欄）只記覆蓋與分布，不入主要分析；DOF 2 欄全缺值佔位。只用 train 做 target 關係，valid/test 只查覆蓋率，未讀 valid_y/test_y，未跑模型。

## 復現資訊

- 環境：Python 3.12.3、numpy 2.5.5、pandas 3.1.2、scipy 1.18.1、seed 42
- sklearn：not available; MI = quantile-binned plug-in, 20 bins, nats
- 輸入 train SHA-256：`dbe883aea9010b452bfdc74b8a35e618a4bbccf6b0b9f96a0af085a177eb416e`
- 輸入 valid SHA-256：`1d62b56ffe969c6e947d009342e11a2bc576f56af038186d4fbbb1f532ff56dd`
- 輸入 test SHA-256：`1d3bb912096ca6e9a0b656cda4ac6ef237653bf87e536a1cf3d092db9a161e80`
- 輸入 train_csv SHA-256：`3146d11d4d09d330aa6f98457fee8b50820a393ba49e2b424fc0ea3445f3e1ca`
- 執行：`~/workspace/airbnb-autoresearch-venv/bin/python scripts/external_eda.py --features-dir <external_features> --train <prepared/train.csv> --out-dir <external_features>`
- 輸出：本報告與 `external_eda_stats.json`（全部數值的機器可讀版）；程式決定性、無隨機成分，重跑應得相同 hash。

## 步 1 連結驗證複核

- 列數：train 14531、valid 3111、test 3111，與共同 split 一致；id 皆唯一（{'train': 14531, 'valid': 3111, 'test': 3111}）。
- id 跨 split 重疊：train∩valid 0、train∩test 0、valid∩test 0（應皆為 0）。
- train 與特徵表以 id one-to-one merge 全數對齊。
- 座標偏移約 150m：距離/半徑聚合穩健，tract/ZIP 邊界誤配為平滑噪音；500m 計數在門檻附近敏感。

### 缺值率（分 split）

| 欄位 | train | valid | test |
|---|---|---|---|
| acs_median_rent | 0.013 | 0.009 | 0.013 |
| acs_median_income | 0.013 | 0.012 | 0.015 |
| acs_median_home_value | 0.094 | 0.086 | 0.089 |
| acs_renter_share | 0.007 | 0.004 | 0.007 |
| acs_rent_dw500 | 0.010 | 0.010 | 0.009 |
| subway_nearest_entrance_log_m | 0.000 | 0.000 | 0.000 |
| subway_nearest_entrance_m | 0.000 | 0.000 | 0.000 |
| subway_complex_500m | 0.000 | 0.000 | 0.000 |
| subway_routes_500m | 0.000 | 0.000 | 0.000 |
| subway_complex_1000m | 0.000 | 0.000 | 0.000 |
| cbd_distance_m | 0.000 | 0.000 | 0.000 |
| park_nearest_ge1acre_m | 0.000 | 0.000 | 0.000 |
| park_nearest_ge10acre_m | 0.000 | 0.000 | 0.000 |
| park_area_500m_log_acres | 0.000 | 0.000 | 0.000 |
| shoreline_nearest_m | 0.000 | 0.000 | 0.000 |
| nypd_felony_500m_log1p | 0.000 | 0.000 | 0.000 |
| nypd_misdemeanor_500m_log1p | 0.000 | 0.000 | 0.000 |
| restaurants_500m_log1p | 0.000 | 0.000 | 0.000 |
| employment_500m_log1p | 0.000 | 0.000 | 0.000 |
| zori_2023_12 | 0.117 | 0.121 | 0.126 |
| zori_yoy | 0.125 | 0.130 | 0.133 |
| bus_nearest_stop_m | 0.000 | 0.000 | 0.000 |
| bus_stops_500m | 0.000 | 0.000 | 0.000 |
| ferry_nearest_m_vintage2026 | 0.000 | 0.000 | 0.000 |
| landmark_nearest_m | 0.000 | 0.000 | 0.000 |
| landmarks_500m_log1p | 0.000 | 0.000 | 0.000 |
| dof_median_sale_500m_log | 1.000 | 1.000 | 1.000 |
| dof_sales_500m_log1p | 1.000 | 1.000 | 1.000 |
| alt2023_matched | 0.000 | 0.000 | 0.000 |
| alt2023_hist_reviews | 0.217 | 0.217 | 0.221 |
| alt2023_hist_min_nights | 0.217 | 0.217 | 0.221 |
| alt2023_hist_reviews_per_month | 0.268 | 0.272 | 0.275 |
| alt2019_matched | 0.000 | 0.000 | 0.000 |
| alt2019_hist_reviews | 0.725 | 0.733 | 0.724 |
| alt2019_hist_min_nights | 0.725 | 0.733 | 0.724 |
| alt2019_hist_reviews_per_month | 0.745 | 0.752 | 0.741 |
| alt2023_hist_price_log | 0.217 | 0.217 | 0.221 |
| alt2019_hist_price_log | 0.725 | 0.733 | 0.724 |

## 步 2 EDA（train only）

### 分布（主要 24 欄）

| 欄位 | n | 缺值率 | mean | std | p01 | p25 | median | p75 | p99 | skew | 負值數 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| acs_median_rent | 14335 | 0.013 | 2100.19 | 663.98 | 746.00 | 1641.00 | 1984.00 | 2539.00 | 3501.00 | 0.38 | 0 |
| acs_median_income | 14337 | 0.013 | 99768.83 | 46843.12 | 23220.44 | 65433.00 | 91045.00 | 126995.00 | 245530.00 | 0.83 | 0 |
| acs_median_home_value | 13165 | 0.094 | 1027603.27 | 449883.25 | 238800.00 | 691000.00 | 916700.00 | 1282500.00 | 2000000.00 | 0.68 | 0 |
| acs_renter_share | 14435 | 0.007 | 0.72 | 0.19 | 0.18 | 0.62 | 0.76 | 0.87 | 1.00 | -0.91 | 0 |
| acs_rent_dw500 | 14390 | 0.010 | 2087.07 | 575.74 | 1074.43 | 1664.46 | 1936.68 | 2530.38 | 3478.60 | 0.50 | 0 |
| subway_nearest_entrance_log_m | 14531 | 0.000 | 5.73 | 1.01 | 3.18 | 5.17 | 5.71 | 6.23 | 8.54 | 0.16 | 0 |
| subway_nearest_entrance_m | 14531 | 0.000 | 541.61 | 860.48 | 23.09 | 174.44 | 301.13 | 506.35 | 5115.99 | 4.28 | 0 |
| subway_complex_500m | 14531 | 0.000 | 1.68 | 1.66 | 0.00 | 0.00 | 1.00 | 2.00 | 8.00 | 1.55 | 0 |
| subway_routes_500m | 14531 | 0.000 | 2.84 | 3.55 | 0.00 | 0.00 | 2.00 | 4.00 | 14.00 | 1.80 | 0 |
| subway_complex_1000m | 14531 | 0.000 | 5.38 | 3.81 | 0.00 | 3.00 | 5.00 | 7.00 | 16.00 | 0.85 | 0 |
| cbd_distance_m | 14531 | 0.000 | 8302.99 | 5444.09 | 486.19 | 4182.76 | 7863.99 | 11252.50 | 23961.00 | 0.81 | 0 |
| park_nearest_ge1acre_m | 14531 | 0.000 | 285.75 | 194.01 | 3.92 | 137.16 | 251.97 | 405.87 | 841.01 | 0.90 | 0 |
| park_nearest_ge10acre_m | 14531 | 0.000 | 924.92 | 686.52 | 13.57 | 371.76 | 784.07 | 1313.28 | 2745.49 | 0.85 | 0 |
| park_area_500m_log_acres | 14531 | 0.000 | 2.71 | 1.82 | 0.00 | 1.46 | 2.25 | 3.67 | 6.78 | 0.81 | 0 |
| shoreline_nearest_m | 14531 | 0.000 | 1482.97 | 1169.87 | 95.61 | 624.93 | 1087.75 | 2105.44 | 5373.70 | 1.30 | 0 |
| nypd_felony_500m_log1p | 14531 | 0.000 | 5.98 | 0.82 | 3.71 | 5.51 | 6.09 | 6.55 | 7.67 | -0.69 | 0 |
| nypd_misdemeanor_500m_log1p | 14531 | 0.000 | 6.37 | 0.87 | 3.96 | 5.86 | 6.42 | 7.01 | 8.08 | -0.66 | 0 |
| restaurants_500m_log1p | 14531 | 0.000 | 3.05 | 1.28 | 0.00 | 2.20 | 3.00 | 3.99 | 5.45 | -0.16 | 0 |
| employment_500m_log1p | 14531 | 0.000 | 8.63 | 1.53 | 5.21 | 7.64 | 8.35 | 9.59 | 12.08 | 0.28 | 0 |
| zori_2023_12 | 12830 | 0.117 | 3356.97 | 786.89 | 2108.42 | 2728.83 | 3222.70 | 4003.51 | 5426.25 | 0.49 | 0 |
| zori_yoy | 12719 | 0.125 | 0.03 | 0.03 | -0.01 | 0.02 | 0.03 | 0.04 | 0.12 | 2.21 | 1062 |
| bus_nearest_stop_m | 14531 | 0.000 | 106.77 | 76.20 | 10.23 | 56.50 | 90.81 | 134.78 | 368.44 | 2.35 | 0 |
| bus_stops_500m | 14531 | 0.000 | 27.64 | 11.81 | 5.00 | 20.00 | 27.00 | 34.00 | 68.00 | 0.83 | 0 |
| ferry_nearest_m_vintage2026 | 14531 | 0.000 | 3677.25 | 2787.87 | 307.83 | 1395.76 | 2906.35 | 5329.85 | 11524.84 | 1.04 | 0 |
| landmark_nearest_m | 14531 | 0.000 | 410.02 | 563.50 | 2.81 | 80.25 | 213.85 | 492.66 | 2833.47 | 2.99 | 0 |
| landmarks_500m_log1p | 14531 | 0.000 | 2.97 | 2.45 | 0.00 | 0.69 | 3.00 | 5.19 | 7.13 | 0.14 | 0 |

### 與 target 關係（train）

MI 為分位分箱（20 箱）plug-in 估計，單位 nats；環境無 sklearn，非 kNN 估計，數值只作欄間相對比較。

| 欄位 | n | Pearson(price) | Pearson(log) | Spearman(price) | Spearman(log) | MI(log) |
|---|---|---|---|---|---|---|
| zori_2023_12 | 12830 | 0.057 | 0.368 | 0.375 | 0.375 | 0.1096 |
| cbd_distance_m | 14531 | -0.046 | -0.260 | -0.302 | -0.302 | 0.0829 |
| acs_rent_dw500 | 14390 | 0.047 | 0.307 | 0.296 | 0.296 | 0.0774 |
| ferry_nearest_m_vintage2026 | 14531 | -0.045 | -0.264 | -0.294 | -0.294 | 0.0730 |
| restaurants_500m_log1p | 14531 | 0.042 | 0.266 | 0.278 | 0.278 | 0.0714 |
| acs_median_income | 14337 | 0.038 | 0.281 | 0.278 | 0.278 | 0.0743 |
| employment_500m_log1p | 14531 | 0.046 | 0.272 | 0.271 | 0.271 | 0.0714 |
| acs_median_rent | 14335 | 0.039 | 0.270 | 0.263 | 0.263 | 0.0741 |
| acs_median_home_value | 13165 | 0.040 | 0.236 | 0.249 | 0.249 | 0.0556 |
| landmark_nearest_m | 14531 | -0.026 | -0.147 | -0.243 | -0.243 | 0.0484 |
| landmarks_500m_log1p | 14531 | 0.034 | 0.232 | 0.238 | 0.238 | 0.0433 |
| subway_complex_1000m | 14531 | 0.042 | 0.241 | 0.224 | 0.224 | 0.0447 |
| subway_routes_500m | 14531 | 0.051 | 0.246 | 0.202 | 0.202 | 0.0424 |
| subway_complex_500m | 14531 | 0.036 | 0.200 | 0.178 | 0.178 | 0.0294 |
| shoreline_nearest_m | 14531 | -0.026 | -0.167 | -0.168 | -0.168 | 0.0398 |
| nypd_misdemeanor_500m_log1p | 14531 | 0.033 | 0.155 | 0.164 | 0.164 | 0.0360 |
| nypd_felony_500m_log1p | 14531 | 0.033 | 0.155 | 0.163 | 0.163 | 0.0384 |
| zori_yoy | 12719 | -0.024 | -0.149 | -0.141 | -0.141 | 0.0566 |
| subway_nearest_entrance_log_m | 14531 | -0.024 | -0.137 | -0.131 | -0.131 | 0.0251 |
| subway_nearest_entrance_m | 14531 | -0.018 | -0.096 | -0.131 | -0.131 | 0.0252 |
| bus_stops_500m | 14531 | 0.038 | 0.139 | 0.122 | 0.122 | 0.0237 |
| bus_nearest_stop_m | 14531 | -0.015 | -0.064 | -0.059 | -0.059 | 0.0170 |
| park_area_500m_log_acres | 14531 | 0.006 | 0.043 | 0.053 | 0.053 | 0.0272 |
| park_nearest_ge10acre_m | 14531 | 0.015 | -0.045 | -0.024 | -0.024 | 0.0229 |
| acs_renter_share | 14435 | 0.003 | 0.010 | -0.007 | -0.007 | 0.0245 |
| park_nearest_ge1acre_m | 14531 | -0.012 | -0.013 | -0.004 | -0.004 | 0.0155 |

### 分組統計（train，特徵中位數）

#### 依 room_type

| 組別 | n | price 中位數 | acs_median_rent | acs_median_income | acs_median_home_value | acs_renter_share | acs_rent_dw500 | subway_nearest_entrance_log_m | subway_nearest_entrance_m | subway_complex_500m | subway_routes_500m | subway_complex_1000m | cbd_distance_m | park_nearest_ge1acre_m | park_nearest_ge10acre_m | park_area_500m_log_acres | shoreline_nearest_m | nypd_felony_500m_log1p | nypd_misdemeanor_500m_log1p | restaurants_500m_log1p | employment_500m_log1p | zori_2023_12 | zori_yoy | bus_nearest_stop_m | bus_stops_500m | ferry_nearest_m_vintage2026 | landmark_nearest_m | landmarks_500m_log1p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Entire home/apt | 8092 | 161.0 | 2098.00 | 100096.00 | 992500.00 | 0.75 | 2058.93 | 5.68 | 291.08 | 1.00 | 2.00 | 5.00 | 6384.14 | 251.64 | 771.12 | 2.30 | 986.15 | 6.12 | 6.46 | 3.22 | 8.66 | 3531.35 | 0.03 | 89.34 | 27.00 | 2266.18 | 176.08 | 3.66 |
| Hotel room | 82 | 222.0 | 2776.00 | 146051.00 | 1239600.00 | 0.71 | 2865.01 | 5.01 | 148.39 | 3.00 | 9.00 | 11.00 | 1968.59 | 364.45 | 1058.17 | 2.24 | 1032.85 | 6.80 | 7.22 | 4.91 | 11.27 | 4241.79 | 0.02 | 73.52 | 35.00 | 1430.96 | 76.71 | 5.01 |
| Private room | 6146 | 80.0 | 1862.00 | 81827.00 | 839300.00 | 0.77 | 1843.65 | 5.75 | 314.54 | 1.00 | 1.00 | 4.00 | 8679.77 | 251.42 | 799.89 | 2.18 | 1270.99 | 6.03 | 6.37 | 2.83 | 8.14 | 2976.95 | 0.03 | 93.34 | 26.00 | 3702.70 | 280.48 | 1.79 |
| Shared room | 211 | 69.0 | 1853.00 | 85011.00 | 784450.00 | 0.76 | 1822.67 | 5.90 | 365.35 | 1.00 | 1.00 | 4.00 | 9951.63 | 248.71 | 748.91 | 2.27 | 1322.35 | 6.04 | 6.42 | 2.56 | 8.14 | 2976.95 | 0.03 | 92.27 | 25.00 | 4248.70 | 350.37 | 1.10 |

#### 依 neighbourhood_group

| 組別 | n | price 中位數 | acs_median_rent | acs_median_income | acs_median_home_value | acs_renter_share | acs_rent_dw500 | subway_nearest_entrance_log_m | subway_nearest_entrance_m | subway_complex_500m | subway_routes_500m | subway_complex_1000m | cbd_distance_m | park_nearest_ge1acre_m | park_nearest_ge10acre_m | park_area_500m_log_acres | shoreline_nearest_m | nypd_felony_500m_log1p | nypd_misdemeanor_500m_log1p | restaurants_500m_log1p | employment_500m_log1p | zori_2023_12 | zori_yoy | bus_nearest_stop_m | bus_stops_500m | ferry_nearest_m_vintage2026 | landmark_nearest_m | landmarks_500m_log1p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Bronx | 654 | 90.0 | 1513.00 | 52092.00 | 556100.00 | 0.83 | 1488.22 | 6.07 | 432.22 | 1.00 | 1.00 | 3.00 | 13985.65 | 220.32 | 444.45 | 3.62 | 936.20 | 6.08 | 6.39 | 2.20 | 7.79 | 2410.17 | 0.08 | 129.16 | 17.00 | 6488.28 | 564.98 | 0.00 |
| Brooklyn | 5420 | 125.0 | 1875.00 | 86190.00 | 1053000.00 | 0.76 | 1850.88 | 5.80 | 328.75 | 1.00 | 1.00 | 4.00 | 9483.48 | 249.66 | 907.05 | 2.06 | 1805.59 | 5.89 | 6.21 | 2.71 | 7.93 | 2976.95 | 0.03 | 93.41 | 26.00 | 3643.54 | 275.57 | 2.08 |
| Manhattan | 5640 | 150.0 | 2410.00 | 117622.00 | 1033650.00 | 0.80 | 2427.35 | 5.38 | 215.63 | 2.00 | 4.00 | 7.00 | 3362.26 | 220.15 | 673.61 | 2.61 | 762.13 | 6.63 | 7.10 | 4.34 | 9.86 | 4003.51 | 0.02 | 77.00 | 33.00 | 1506.26 | 93.63 | 4.60 |
| Queens | 2614 | 98.0 | 1912.00 | 84242.00 | 710000.00 | 0.60 | 1894.67 | 6.41 | 605.91 | 0.00 | 0.00 | 2.00 | 10996.95 | 331.88 | 832.64 | 1.46 | 2094.91 | 5.19 | 5.56 | 2.20 | 7.68 | 2528.65 | 0.06 | 122.98 | 19.00 | 5462.30 | 708.62 | 0.00 |
| Staten Island | 203 | 100.0 | 1704.00 | 88356.50 | 596500.00 | 0.46 | 1685.65 | 6.92 | 1006.37 | 0.00 | 0.00 | 0.00 | 18021.80 | 304.35 | 520.67 | 2.44 | 877.13 | 4.42 | 5.02 | 1.10 | 6.58 | 2399.23 | 0.06 | 123.31 | 16.00 | 4028.10 | 480.01 | 0.69 |

#### 依 price_band

| 組別 | n | price 中位數 | acs_median_rent | acs_median_income | acs_median_home_value | acs_renter_share | acs_rent_dw500 | subway_nearest_entrance_log_m | subway_nearest_entrance_m | subway_complex_500m | subway_routes_500m | subway_complex_1000m | cbd_distance_m | park_nearest_ge1acre_m | park_nearest_ge10acre_m | park_area_500m_log_acres | shoreline_nearest_m | nypd_felony_500m_log1p | nypd_misdemeanor_500m_log1p | restaurants_500m_log1p | employment_500m_log1p | zori_2023_12 | zori_yoy | bus_nearest_stop_m | bus_stops_500m | ferry_nearest_m_vintage2026 | landmark_nearest_m | landmarks_500m_log1p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| <=P50(125) | 7319 | 80.0 | 1855.00 | 82099.00 | 836300.00 | 0.76 | 1831.44 | 5.79 | 324.63 | 1.00 | 1.00 | 4.00 | 8979.47 | 251.35 | 781.21 | 2.19 | 1229.85 | 6.01 | 6.34 | 2.77 | 8.12 | 2959.56 | 0.03 | 93.19 | 26.00 | 3886.03 | 282.60 | 1.79 |
| P50-P90(125-306) | 5763 | 180.0 | 2135.00 | 100750.00 | 1015600.00 | 0.76 | 2091.36 | 5.66 | 284.99 | 2.00 | 2.00 | 5.00 | 6282.06 | 253.20 | 798.18 | 2.27 | 1001.48 | 6.13 | 6.48 | 3.26 | 8.68 | 3690.12 | 0.03 | 89.36 | 28.00 | 2201.16 | 176.18 | 3.66 |
| >P90(306) | 1449 | 432.0 | 2491.00 | 118260.00 | 1119000.00 | 0.75 | 2494.97 | 5.50 | 244.58 | 2.00 | 3.00 | 6.00 | 4717.83 | 250.65 | 750.43 | 2.47 | 934.22 | 6.27 | 6.76 | 3.78 | 9.28 | 4003.51 | 0.03 | 84.60 | 29.00 | 1705.20 | 111.81 | 4.39 |

### 與原始特徵關係（Spearman，取絕對值前 4）

| 新欄 | 最相關原始欄（r） |
|---|---|
| acs_median_rent | longitude (-0.415)；reviews_per_month (-0.117)；number_of_reviews (-0.109)；number_of_reviews_ltm (-0.109) |
| acs_median_income | longitude (-0.439)；reviews_per_month (-0.112)；number_of_reviews_ltm (-0.099)；number_of_reviews (-0.095) |
| acs_median_home_value | longitude (-0.467)；reviews_per_month (-0.083)；number_of_reviews_ltm (-0.074)；minimum_nights (-0.072) |
| acs_renter_share | latitude (0.249)；longitude (-0.143)；beds (-0.073)；bedrooms (-0.063) |
| acs_rent_dw500 | longitude (-0.469)；reviews_per_month (-0.125)；number_of_reviews_ltm (-0.115)；number_of_reviews (-0.111) |
| subway_nearest_entrance_log_m | longitude (0.371)；latitude (-0.188)；calculated_host_listings_count (-0.105)；minimum_nights (0.104) |
| subway_nearest_entrance_m | longitude (0.371)；latitude (-0.188)；calculated_host_listings_count (-0.105)；minimum_nights (0.104) |
| subway_complex_500m | longitude (-0.434)；latitude (0.223)；minimum_nights (-0.133)；calculated_host_listings_count (0.130) |
| subway_routes_500m | longitude (-0.489)；latitude (0.242)；minimum_nights (-0.151)；calculated_host_listings_count (0.147) |
| subway_complex_1000m | longitude (-0.560)；latitude (0.261)；calculated_host_listings_count (0.161)；minimum_nights (-0.144) |
| cbd_distance_m | longitude (0.618)；latitude (-0.501)；calculated_host_listings_count (-0.209)；reviews_per_month (0.157) |
| park_nearest_ge1acre_m | latitude (-0.105)；calculated_host_listings_count (0.055)；baths (-0.040)；bedrooms (-0.027) |
| park_nearest_ge10acre_m | latitude (-0.183)；calculated_host_listings_count (0.100)；minimum_nights (-0.068)；number_of_reviews (-0.032) |
| park_area_500m_log_acres | latitude (0.198)；longitude (-0.062)；calculated_host_listings_count (-0.042)；minimum_nights (0.033) |
| shoreline_nearest_m | latitude (-0.411)；longitude (0.400)；reviews_per_month (0.113)；number_of_reviews_ltm (0.105) |
| nypd_felony_500m_log1p | longitude (-0.430)；latitude (0.416)；calculated_host_listings_count (0.171)；minimum_nights (-0.143) |
| nypd_misdemeanor_500m_log1p | longitude (-0.460)；latitude (0.403)；calculated_host_listings_count (0.175)；minimum_nights (-0.140) |
| restaurants_500m_log1p | longitude (-0.662)；latitude (0.333)；calculated_host_listings_count (0.178)；reviews_per_month (-0.147) |
| employment_500m_log1p | longitude (-0.643)；latitude (0.407)；calculated_host_listings_count (0.227)；minimum_nights (-0.158) |
| zori_2023_12 | longitude (-0.712)；minimum_nights (-0.145)；latitude (0.132)；calculated_host_listings_count (0.119) |
| zori_yoy | longitude (0.253)；latitude (-0.230)；calculated_host_listings_count (-0.094)；minimum_nights (0.075) |
| bus_nearest_stop_m | longitude (0.179)；latitude (-0.123)；calculated_host_listings_count (-0.046)；number_of_reviews_ltm (0.042) |
| bus_stops_500m | longitude (-0.328)；latitude (0.241)；calculated_host_listings_count (0.149)；minimum_nights (-0.091) |
| ferry_nearest_m_vintage2026 | longitude (0.658)；latitude (-0.192)；reviews_per_month (0.135)；calculated_host_listings_count (-0.126) |
| landmark_nearest_m | longitude (0.563)；latitude (-0.222)；reviews_per_month (0.094)；minimum_nights (0.091) |
| landmarks_500m_log1p | longitude (-0.544)；latitude (0.144)；reviews_per_month (-0.091)；number_of_reviews_ltm (-0.069) |

### 新欄彼此高相關對（|Pearson r| > 0.7）

| 欄 A | 欄 B | r |
|---|---|---|
| nypd_felony_500m_log1p | nypd_misdemeanor_500m_log1p | 0.961 |
| acs_median_rent | acs_rent_dw500 | 0.875 |
| restaurants_500m_log1p | employment_500m_log1p | 0.839 |
| acs_median_rent | acs_median_income | 0.829 |
| subway_complex_500m | subway_routes_500m | 0.804 |
| subway_routes_500m | subway_complex_1000m | 0.795 |
| subway_complex_500m | subway_complex_1000m | 0.794 |
| acs_median_income | acs_rent_dw500 | 0.791 |
| cbd_distance_m | restaurants_500m_log1p | -0.776 |
| cbd_distance_m | zori_2023_12 | -0.774 |
| cbd_distance_m | employment_500m_log1p | -0.771 |
| subway_nearest_entrance_log_m | subway_nearest_entrance_m | 0.759 |
| subway_complex_1000m | employment_500m_log1p | 0.748 |
| cbd_distance_m | ferry_nearest_m_vintage2026 | 0.748 |
| employment_500m_log1p | zori_2023_12 | 0.732 |
| restaurants_500m_log1p | zori_2023_12 | 0.729 |
| subway_routes_500m | employment_500m_log1p | 0.721 |
| zori_2023_12 | ferry_nearest_m_vintage2026 | -0.720 |
| subway_complex_1000m | restaurants_500m_log1p | 0.720 |
| nypd_felony_500m_log1p | restaurants_500m_log1p | 0.719 |
| nypd_misdemeanor_500m_log1p | employment_500m_log1p | 0.707 |
| nypd_misdemeanor_500m_log1p | restaurants_500m_log1p | 0.705 |
| subway_complex_1000m | nypd_felony_500m_log1p | 0.704 |
| nypd_felony_500m_log1p | employment_500m_log1p | 0.703 |

### 延伸欄位覆蓋（不入主要分析）

| 欄位 | 階段 | 缺值率 | median |
|---|---|---|---|
| alt2023_matched | 延伸-非價格歷史 | 0.000 | 1.000 |
| alt2023_hist_reviews | 延伸-非價格歷史 | 0.217 | 13.000 |
| alt2023_hist_min_nights | 延伸-非價格歷史 | 0.217 | 5.000 |
| alt2023_hist_reviews_per_month | 延伸-非價格歷史 | 0.268 | 0.750 |
| alt2019_matched | 延伸-非價格歷史 | 0.000 | 0.000 |
| alt2019_hist_reviews | 延伸-非價格歷史 | 0.725 | 18.000 |
| alt2019_hist_min_nights | 延伸-非價格歷史 | 0.725 | 3.000 |
| alt2019_hist_reviews_per_month | 延伸-非價格歷史 | 0.745 | 1.060 |
| alt2023_hist_price_log | 延伸-歷史價格 | 0.217 | 4.852 |
| alt2019_hist_price_log | 延伸-歷史價格 | 0.725 | 4.727 |
| dof_median_sale_500m_log | DOF 佔位（缺 PLUTO） | 1.000 | — |
| dof_sales_500m_log1p | DOF 佔位（缺 PLUTO） | 1.000 | — |

## 家族層級小結與 OOF 優先序建議（只建議，未啟動）

- **zillow**：最強欄 zori_2023_12，Spearman(log price)=0.375。ZIP 租金指數與目標概念最接近；事後修訂 vintage 噪音、ZIP 邊界誤判、約 12% 缺值。只用 ≤2023-12。
- **subway**：最強欄 cbd_distance_m，Spearman(log price)=-0.302。可達性連續距離對偏移穩健；500m 計數在門檻附近敏感。2024 同年靜態快照，車站位置年內幾乎不變。
- **acs**：最強欄 acs_rent_dw500，Spearman(log price)=0.296。街區租金/收入水準是價格的直接市場訊號，預期增量最高；tract 邊界誤配為平滑噪音，home_value 有 top-code。
- **bus_ferry**：最強欄 ferry_nearest_m_vintage2026，Spearman(log price)=-0.294。公車 2023-12-31 切片可用；渡輪 2026 vintage 只作敏感度。
- **restaurants**：最強欄 restaurants_500m_log1p，Spearman(log price)=0.278。商業活力代理；survivorship bias（只剩存續店家），camis 去重。
- **employment**：最強欄 employment_500m_log1p，Spearman(log price)=0.271。LODES 2021 block 就業數，CBD 距離以外的就業可達性；block 代表點邊界效應。
- **landmarks**：最強欄 landmark_nearest_m，Spearman(log price)=-0.243。歷史街區代理訊號，desdate 篩 ≤2023。
- **parks**：最強欄 shoreline_nearest_m，Spearman(log price)=-0.168。現行版以 acquisitiondate 篩 ≤2024；polygon 距離對 150m 偏移中等敏感，市中心小廣場定義需事先寫死。
- **nypd**：最強欄 nypd_misdemeanor_500m_log1p，Spearman(log price)=0.164。投訴密度混人口/商業密度與報案傾向（confound），方向可能反直覺，解讀不可標籤化街區。2023 年資料。

建議步 3 單族 OOF 順序依上表由強到弱，但 A/B/C 資格與 vintage 風險優先於 EDA 強度：ferry 只作敏感度、DOF 待 PLUTO、歷史價格與非價格歷史不進主要階段。EDA 強度不等於增量效益，與 base 特徵共線者增量可能小，須以 OOF 配對差值判定。
