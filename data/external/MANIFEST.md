# 外部資料 snapshot MANIFEST（四族）

下載日期：2026-12-13（Asia/Taipei）
範圍：NYC Airbnb 2024 價格預測第一批四族外部資料（ACS、地鐵、公園水岸、NYPD）。只下載與記錄，未跑 fit、未碰 validation/test、未改 repo、未上傳 Drive。
註：`external/` 下另有其他任務平行下載的目錄（bus_ferry、dof_sales、employment、landmarks、restaurants、zillow 等），不在本 MANIFEST 範圍內，其來源與狀態以各自 SOURCE.md 為準。
共通原則：只要紐約；保留原始欄位與可配對鍵（座標/GEOID/station-complex id/geometry），不只存聚合值；配對後照原 split 切 train/valid/test，特徵計算不看 y。四族皆非 Airbnb 原生，皆屬區域聚合/距離特徵，無同房源價格洩漏問題。Socrata 免 token 下載（未註冊），全程無 429 throttling。單檔皆 <200MB。

| 族 | 檔名 | 列數 | 大小 (bytes) | SHA-256 前 12 碼 | vintage | 年份類別 | Airbnb 原生 | 配對方式 |
|---|---|---:|---:|---|---|---|---|---|
| acs | acs/acs_2018_2022_5yr.csv | 2,327 | 206,068 | 859988856fbb | ACS 2018–2022 5yr 主版 | 其他年份 | 否 | GEOID（tract point-in-polygon） |
| acs | acs/acs_2019_2023_5yr.csv | 2,327 | 206,826 | 47ac15ed481d | ACS 2019–2023 5yr 對照（發布 2024-12-12，快照後） | 其他年份 | 否 | GEOID |
| acs | acs/tl_2023_36_tract.zip | 5,411（五 county 2,327） | 8,854,208 | 010dfd8893c8 | TIGER/Line 2023 | 其他年份 | 否 | tract polygon / GEOID |
| subway | subway/mta_subway_entrances_exits_2024.csv | 2,120 | 280,155 | 0ad1299502ac | MTA 出入口 2024 版 | 2024 同年 | 否 | 座標距離；Complex/Station ID |
| subway | subway/mta_subway_stations.csv | 496 | 69,292 | d5094fc7b367 | MTA 車站現行版（2026-12-13） | 其他年份（現行版） | 否 | 座標距離；Complex/Station ID、CBD |
| parks | parks/nyc_parks_properties.geojson | 2,061 | 7,942,290 | f5ae37d3f1d7 | NYC Parks Properties 現行版 | 其他年份（現行版） | 否 | polygon 距離；acres/type/waterfront |
| parks | parks/nyc_planimetric_shoreline.geojson | 413 | 14,435,870 | 69e1ac8ea47e | Planimetric Shoreline 59xk-wagz 現行版 | 其他年份（現行版） | 否 | 線距離（水岸） |
| nypd | nypd/nypd_2023.csv | 553,468 | 32,123,361 | 34355e760f8c | NYPD 2023 投訴（四欄） | 其他年份 | 否 | 座標半徑計數 |

每族詳細來源、endpoint、授權、驗證數字見各族 `SOURCE.md`（acs/、subway/、parks/、nypd/）。

## 失敗 / 未下載 / 與原計畫差異

- 無整族失敗；四族皆下載完成。
- ACS Census Data API 免 key 已不可用（302 → missing_key.html，`X-DataWebAPI-KeyError: 1`）：改用 Census 官方 table-based summary file 整表下載後篩五 county，同源資料，未用第三方鏡像；全國 .dat 原始檔未留存，只留篩選合併 CSV。詳見 acs/SOURCE.md。
- NYPD 分頁改半月日期區間（24 段 × $limit=50000）取代 offset 分頁：`$order=cmplnt_num` 查詢逾時、無 order offset 不保證不重不漏；總列數與 API count 553,468 完全一致。詳見 nypd/SOURCE.md。
- PLUTO：依使用者決定本次不下載。
- Inside Airbnb / 其他新族：依指示未自行加下載，等主 agent 彙總調研後決定。
- 車站清單與公園/水岸為現行版而非 2024 靜態版，可能含 2024 後變更；已在各 SOURCE.md 註明，入模前檢查（公園可用 acquisitiondate 篩）。
- hydrography（pjs3-c3z5）未下載：計畫只取 shoreline 一層（59xk-wagz，已確認 id）。

## 全部檔案清單（2026-12-13 彙總，含新族第一批小檔）

| 路徑 | 大小 bytes | SHA-256 前12 |
|---|---:|---|
| external/acs/SOURCE.md | 5541 | c0546935163f |
| external/acs/acs_2018_2022_5yr.csv | 206068 | 859988856fbb |
| external/acs/acs_2019_2023_5yr.csv | 206826 | 47ac15ed481d |
| external/acs/tl_2023_36_tract.zip | 8854208 | 010dfd8893c8 |
| external/subway/SOURCE.md | 3002 | 27ecf2278e25 |
| external/subway/mta_subway_entrances_exits_2024.csv | 280155 | 0ad1299502ac |
| external/subway/mta_subway_stations.csv | 69292 | d5094fc7b367 |
| external/parks/SOURCE.md | 3787 | 3c45bd928560 |
| external/parks/nyc_parks_properties.geojson | 7942290 | f5ae37d3f1d7 |
| external/parks/nyc_planimetric_shoreline.geojson | 14435870 | 69e1ac8ea47e |
| external/nypd/SOURCE.md | 3099 | 56e4112d586a |
| external/nypd/nypd_2023.csv | 32123361 | 34355e760f8c |
| external/restaurants/SOURCE.md | 2384 | fa9b2e803dab |
| external/restaurants/dohmh_restaurant_inspections_le2023.csv | 7195626 | 7ea2e5f9c0a3 |
| external/employment/SOURCE.md | 3160 | 956150d3d59b |
| external/employment/ny_wac_S000_JT00_2021.csv.gz | 2653852 | c0c1ae60f7a3 |
| external/employment/ny_wac_S000_JT00_2022.csv.gz | 2730593 | b4f824362357 |
| external/employment/ny_xwalk.csv.gz | 5210370 | c542fc2af8a8 |
| external/employment/version.txt | 123 | 29bbcef7595a |
| external/zillow/SOURCE.md | 2426 | 43eff72e3f9a |
| external/zillow/Zip_zori_uc_sfrcondomfr_sm_month.csv | 10239884 | 9e2e5c99f552 |
| external/zillow/zori_zip_nyc_counties.csv | 275234 | d68b3afdd970 |
| external/bus_ferry/SOURCE.md | 3172 | b4c35820a848 |
| external/bus_ferry/mta_bus_stops_2023-12-31_slice.csv | 6261255 | 3fbb92093a7c |
| external/bus_ferry/nyc_ferry_gtfs.zip | 80251 | b0cd76e59bfe |
| external/landmarks/SOURCE.md | 2039 | a705f26274f3 |
| external/landmarks/lpc_designated_calendared_buildings_sites.csv | 13857568 | 41650ba74d7d |
| external/dof_sales/2021_bronx.xlsx | 875625 | 9522f639b40b |
| external/dof_sales/2021_brooklyn.xlsx | 3212511 | 8932bb27c397 |
| external/dof_sales/2021_manhattan.xlsx | 2392011 | 473c79e4b53e |
| external/dof_sales/2021_queens.xlsx | 3296503 | bbb78253b5c4 |
| external/dof_sales/2021_staten_island.xlsx | 1119347 | b46fbab832f2 |
| external/dof_sales/2022_bronx.xlsx | 833864 | c15982105135 |
| external/dof_sales/2022_brooklyn.xlsx | 2995784 | 8c492456dd8f |
| external/dof_sales/2022_manhattan.xlsx | 2282690 | b7250fa26913 |
| external/dof_sales/2022_queens.xlsx | 3185385 | 370f3a2c37fd |
| external/dof_sales/2022_staten_island.xlsx | 990790 | db33240feb65 |
| external/dof_sales/2023_bronx.xlsx | 630231 | 8693c76f2c4d |
| external/dof_sales/2023_brooklyn.xlsx | 2230145 | a96b0f9a4417 |
| external/dof_sales/2023_manhattan.xlsx | 1553970 | fba9da2ebf2f |
| external/dof_sales/2023_queens.xlsx | 2480759 | 920965914abd |
| external/dof_sales/2023_staten_island.xlsx | 821804 | a1785db4a860 |
| external/dof_sales/SOURCE.md | 3521 | f31416ba64eb |

新族：restaurants（其他年份）、employment LODES 2021 主版/2022 敏感度（其他年份）、zillow ZORI（其他年份，只用 ≤2023-12）、bus_ferry（公車 2023-12-31 切片其他年份、Ferry GTFS 現行版 vintage 風險）、landmarks（篩 desdate≤2023）、dof_sales 2021-2023（其他年份，join 需 PLUTO）。皆非 Airbnb 原生。未下載：Inside Airbnb 歷史快照（須申請/可能付費，公開版僅近12個月）、PLUTO（等結果）、StreetEasy（官方 URL 未確認）、第二批與不建議族見 EXTERNAL_DATA_SOURCES_V2.md。

## GitHub 上傳補記（2026-12-13）

本目錄已上傳至 GitHub repo `data/external/`。轉換與缺口：NYPD 切 3 份（見 nypd/SOURCE.md）、DOF xlsx 轉 CSV、ferry GTFS zip 解開 txt、employment WAC gz 解壓（見各族 SOURCE.md）；`employment/ny_xwalk.csv.gz` 與 `acs/tl_2023_36_tract.zip` 未上傳，只留 SOURCE.md + hash + 下載指令。另新增第十一族 `airbnb_alt/`（AB_US_2023 NYC 子集、AB_NYC_2019，見該族 SOURCE.md 與 repo `docs/AIRBNB_ALT_SOURCES.md`），不在原十族 MANIFEST 範圍內。
