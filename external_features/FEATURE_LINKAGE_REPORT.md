# 外部特徵連結報告（FEATURE_LINKAGE_REPORT）

產出日期：2026-12-13。任務：把已下載外部資料與 Airbnb 房源做特徵連結，產出可查核特徵表。**未跑模型 fit、未讀 valid_y/test_y、未跑 test 評估**；train.csv 的 price 欄未被用作任何特徵（程式只取 id/座標）。定義依 `EXTERNAL_RAW_ROW_MAPPING.md` 與各族 `SOURCE.md`，疑慮處在 §5 標明。

## 1. 產出檔案

| 檔案 | 列數（不含表頭） | SHA-256 |
|---|---:|---|
| external_features_train.csv | 14,531 | dbe883aea9010b452bfdc74b8a35e618a4bbccf6b0b9f96a0af085a177eb416e |
| external_features_valid.csv | 3,111 | 1d62b56ffe969c6e947d009342e11a2bc576f56af038186d4fbbb1f532ff56dd |
| external_features_test.csv | 3,111 | 1d3bb912096ca6e9a0b656cda4ac6ef237653bf87e536a1cf3d092db9a161e80 |

以 id 為鍵、順序與原 split 檔一致；test 只產特徵。連結程式 `build_external_features.py`（numpy/scipy cKDTree + stdlib 解析 shapefile/GeoJSON，局部等距投影，R=6,371,008.8m，cos 緯度取 40.7°）。共 38 個特徵欄。

## 2. 每族連結方式與特徵定義

| 族 | 連結方式 | 特徵 | 年份/vintage 與洩漏判定 |
|---|---|---|---|
| acs | 座標 point-in-polygon（TIGER 2023 tract）→ GEOID 查表；負值代碼轉缺值 | acs_median_rent、acs_median_income、acs_median_home_value、acs_renter_share、acs_rent_dw500（500m 內 tract 內部點距離加權租金，w=1/(d+100)） | 2018–2022 五年期（2023-12 發布，事前）；外部市場統計非目標洩漏。home_value 含 top-code 2,000,001 原值，入模前建議截尾/旗標 |
| subway | 入口座標距離（只計 Entry Allowed=YES） | subway_nearest_entrance_m、_log_m、subway_complex_500m、subway_routes_500m、subway_complex_1000m、cbd_distance_m（至 Times Square 40.7580,-73.9855 定義常數） | 出入口 2024 同年靜態快照；站點位置年內不變 |
| parks | polygon 線段最短距離（acquisitiondate ≤2024-12-31 篩選）；水岸線距離 | park_nearest_ge1acre_m、park_nearest_ge10acre_m、park_area_500m_log_acres、shoreline_nearest_m | 現行版回篩取得日期；水岸變化慢 |
| nypd | 2023 投訴座標 500m 半徑計數，felony/misdemeanor 分開 log1p | nypd_felony_500m_log1p、nypd_misdemeanor_500m_log1p | 2023 其他年份；投訴密度含人口/報案 confound，不可標籤化解讀 |
| restaurants | 排除 1900 占位日期與 latitude=0，camis 去重取最新檢查（9,167 家）後 500m 計數 log1p | restaurants_500m_log1p | inspection_date ≤2023；survivorship 低估須揭露 |
| employment | WAC 2021 block join xwalk 座標，500m 內 C000 加總 log1p | employment_500m_log1p | LODES 2021（2023-11 上架，事前）；2022 版未用 |
| zillow | 最近 LODES block 的 zcta 定義 ZIP（無 ZCTA 邊界檔，見 §5）→ 查 ZORI | zori_2023_12、zori_yoy（對 2022-12） | 只用 ≤2023-12 月份，2024 後月份禁用；事後修訂 vintage 噪音；標示 Data Provided by Zillow Group |
| bus_ferry | 公車 distinct stop 距離/500m 計數；渡輪最近站距離 | bus_nearest_stop_m、bus_stops_500m、ferry_nearest_m_vintage2026 | 公車 2023-12-31 切片；渡輪 GTFS 為 2026 現行版，欄名標 vintage，只作敏感度 |
| landmarks | DESIGNATED 且 desdate ≤2023-12-31（38,791 列）距離/500m 計數 log1p | landmark_nearest_m、landmarks_500m_log1p | 現行全集以指定日期回篩；列為逐棟建築，多為 historic district 密度 |
| dof_sales | **無法連結**：無座標、缺 PLUTO BBL→座標表 | dof_median_sale_500m_log、dof_sales_500m_log1p（全缺值佔位欄） | 2021–2023 交易；補 PLUTO 後做 500m 聚合，不做單 lot 配對；ZIP 粗聚合不冒充正式特徵 |
| airbnb_alt 2023 | id 配對 AB_US_2023（2023 年初快照） | alt2023_matched、alt2023_hist_price_log（歷史價 log，price>0）、alt2023_hist_reviews、alt2023_hist_min_nights、alt2023_hist_reviews_per_month | 事前資訊；只用歷史值本身，未用目標價格算變化；未配對缺值+旗標；存續偏誤須揭露 |
| airbnb_alt 2019 | id 配對 AB_NYC_2019 | alt2019_* 同上五欄 | 同上，配對率低 |

聚合範圍：所有聚合輸入皆為外部列（半徑計數、tract 查表、歷史快照值），不含 listing price，故三 split 同法計算不構成洩漏；任何由 listing 資料估計的量（填補值、target encoding）未在此產出，入模時只能用 train 估計。座標偏移約 150m：500m 計數與 tract/ZIP 層級較穩健，最近距離類對偏移敏感，解讀須保留誤差尺度。

## 3. 覆蓋率與分布（缺值率 / train 中位數）

| 特徵 | train 缺值% / 中位數 | valid 缺值% | test 缺值% |
|---|---|---|---|
| acs_median_rent | 1.3% / 1984 | 0.9% | 1.3% |
| acs_median_income | 1.3% / 9.104e+04 | 1.2% | 1.5% |
| acs_median_home_value | 9.4% / 9.167e+05 | 8.6% | 8.9% |
| acs_renter_share | 0.7% / 0.7597 | 0.5% | 0.7% |
| acs_rent_dw500 | 1.0% / 1937 | 1.0% | 0.9% |
| subway_nearest_entrance_log_m | 0.0% / 5.711 | 0.0% | 0.0% |
| subway_nearest_entrance_m | 0.0% / 301.1 | 0.0% | 0.0% |
| subway_complex_500m | 0.0% / 1 | 0.0% | 0.0% |
| subway_routes_500m | 0.0% / 2 | 0.0% | 0.0% |
| subway_complex_1000m | 0.0% / 5 | 0.0% | 0.0% |
| cbd_distance_m | 0.0% / 7864 | 0.0% | 0.0% |
| park_nearest_ge1acre_m | 0.0% / 252 | 0.0% | 0.0% |
| park_nearest_ge10acre_m | 0.0% / 784.1 | 0.0% | 0.0% |
| park_area_500m_log_acres | 0.0% / 2.248 | 0.0% | 0.0% |
| shoreline_nearest_m | 0.0% / 1088 | 0.0% | 0.0% |
| nypd_felony_500m_log1p | 0.0% / 6.087 | 0.0% | 0.0% |
| nypd_misdemeanor_500m_log1p | 0.0% / 6.417 | 0.0% | 0.0% |
| restaurants_500m_log1p | 0.0% / 2.996 | 0.0% | 0.0% |
| employment_500m_log1p | 0.0% / 8.355 | 0.0% | 0.0% |
| zori_2023_12 | 11.7% / 3223 | 12.1% | 12.6% |
| zori_yoy | 12.5% / 0.02821 | 13.0% | 13.3% |
| bus_nearest_stop_m | 0.0% / 90.81 | 0.0% | 0.0% |
| bus_stops_500m | 0.0% / 27 | 0.0% | 0.0% |
| ferry_nearest_m_vintage2026 | 0.0% / 2906 | 0.0% | 0.0% |
| landmark_nearest_m | 0.0% / 213.9 | 0.0% | 0.0% |
| landmarks_500m_log1p | 0.0% / 2.996 | 0.0% | 0.0% |
| dof_median_sale_500m_log | 100.0% / nan | 100.0% | 100.0% |
| dof_sales_500m_log1p | 100.0% / nan | 100.0% | 100.0% |
| alt2023_matched | 0.0% / 1 | 0.0% | 0.0% |
| alt2023_hist_price_log | 21.7% / 4.852 | 21.7% | 22.1% |
| alt2023_hist_reviews | 21.7% / 13 | 21.7% | 22.1% |
| alt2023_hist_min_nights | 21.7% / 5 | 21.7% | 22.1% |
| alt2023_hist_reviews_per_month | 26.8% / 0.75 | 27.2% | 27.5% |
| alt2019_matched | 0.0% / 0 | 0.0% | 0.0% |
| alt2019_hist_price_log | 72.5% / 4.727 | 73.3% | 72.4% |
| alt2019_hist_reviews | 72.5% / 18 | 73.3% | 72.4% |
| alt2019_hist_min_nights | 72.5% / 3 | 73.3% | 72.4% |
| alt2019_hist_reviews_per_month | 74.5% / 1.06 | 75.2% | 74.1% |

ACS point-in-polygon 命中 20,751/20,753（99.99%）；alt2023 配對率 train 78.3%、alt2019 約 27.5%（與 SOURCE.md 一致）。

## 4. 示例列查核（與 EXTERNAL_RAW_ROW_MAPPING.md 對照）

示例 listing id=1000041661179181846（Manhattan Upper East Side）：acs_median_rent=2694、acs_median_income=205685、acs_renter_share=0.2771、subway_nearest_entrance_m=181.64、subway_complex_500m=2、subway_routes_500m=2、park_nearest_ge1acre_m=257.3、park_nearest_ge10acre_m=586.9、shoreline_nearest_m=972.8、zori_2023_12=3444.28、bus_nearest_stop_m=62.4、bus_stops_500m=33、landmark_nearest_m=44.9，皆與 mapping 文件手算值一致（距離差 <1m 為投影近似）。該 id 未配對 alt2023/alt2019，旗標 0、歷史欄缺值。

## 5. 已知限制與定義疑慮（請查核者特別看）

1. zillow ZIP 以「最近 LODES block 的 zcta」定義，非 point-in-polygon 權威判定；邊界附近會錯，缺值率約 12%（ZORI 該 ZIP 無 2023-12 值）。
2. dof_sales 全缺值佔位，缺 PLUTO 座標表，未硬湊。
3. ferry 為 2026 vintage，欄名已標，建議敏感度或擱置。
4. acs_median_home_value 含 top-code 2,000,001；acs_rent_dw500 的權重 w=1/(d+100) 為本報告定義，mapping 文件只建議距離加權未定權重。
5. cbd_distance_m 的 CBD 點為 Times Square 定義常數，非資料檔欄位。
6. park_area_500m 用 log1p 壓大型公園面積敏感度；公園 typecategory 未再篩（mall/plaza 計入），與 mapping 注意事項一致待入模前寫死。
7. alt 歷史價格與目標高度相關且只有存續房源有值，入模時須報告配對/未配對子群，避免把存續偏誤當特徵效果。

## 6. 驗證指令

```bash
cd ~/workspace/airbnb-autoresearch-prepared/external_features
wc -l external_features_*.csv        # 14532 / 3112 / 3112（含表頭）
sha256sum external_features_*.csv    # 對照 §1
grep '^1000041661179181846' external_features_train.csv
~/workspace/airbnb-autoresearch-venv/bin/python build_external_features.py  # 重跑應得相同 hash（約 2.5 分鐘）
```
