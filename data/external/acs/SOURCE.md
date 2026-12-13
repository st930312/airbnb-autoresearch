# ACS tract 租金/收入 — SOURCE

下載日期：2026-12-13（Asia/Taipei）
年份類別：其他年份（主版 2018–2022 五年期；對照版 2019–2023 五年期；TIGER 2023 邊界）
Airbnb 原生：否
範圍：只要紐約 — state 36，county 005（Bronx）/ 047（Kings/Brooklyn）/ 061（New York/Manhattan）/ 081（Queens）/ 085（Richmond/Staten Island）全部 census tract。
配對方式：tract point-in-polygon — listing 座標落入 TIGER tract polygon 得 GEOID，再以 GEOID join ACS 表；或 500m 半徑內 tract 距離加權。保留 GEOID/state/county/tract 原始鍵，未只存聚合值。
用法類別：區域聚合特徵（街區長期租屋市場統計），非同房源資料，無同房源價格洩漏問題。與原資料同切 train/valid/test 時，特徵計算只用座標與外部表、不看 y。

## 來源與取得方式（與原計畫的差異，重要）

原計畫用 Census Data API（`https://api.census.gov/data/2022/acs/acs5?get=...&for=tract:*&in=state:36 county:...`）。
2026-12-13 實測 API 回 302 導向 `missing_key.html`（header `X-DataWebAPI-KeyError: 1`），即免 key 查詢已不可用；本任務未註冊 key。
改用 Census 官方 table-based summary file 整表下載後在本機篩五 county tract，資料內容與 API 同源（ACS Detailed Tables），非第三方鏡像：

- 主版 2018–2022（API 路徑年份 2022，2023 年 12 月發布，快照前已公開）：
  - https://www2.census.gov/programs-surveys/acs/summary_file/2022/table-based-SF/data/5YRData/acsdt5y2022-b25064.dat （17,221,201 bytes）
  - https://www2.census.gov/programs-surveys/acs/summary_file/2022/table-based-SF/data/5YRData/acsdt5y2022-b19013.dat （17,952,276 bytes）
  - https://www2.census.gov/programs-surveys/acs/summary_file/2022/table-based-SF/data/5YRData/acsdt5y2022-b25077.dat （18,533,040 bytes）
  - https://www2.census.gov/programs-surveys/acs/summary_file/2022/table-based-SF/data/5YRData/acsdt5y2022-b25003.dat （26,989,606 bytes）
- 對照版 2019–2023（API 路徑年份 2023；資料期間 2019-01-01 至 2023-12-31，**公開發布日 2024-12-12，在 2024 快照之後**，僅作敏感度對照，分開存檔標記）：
  - https://www2.census.gov/programs-surveys/acs/summary_file/2023/table-based-SF/data/5YRData/acsdt5y2023-b25064.dat （17,206,757 bytes）
  - https://www2.census.gov/programs-surveys/acs/summary_file/2023/table-based-SF/data/5YRData/acsdt5y2023-b19013.dat （17,884,943 bytes）
  - https://www2.census.gov/programs-surveys/acs/summary_file/2023/table-based-SF/data/5YRData/acsdt5y2023-b25077.dat （18,467,363 bytes）
  - https://www2.census.gov/programs-surveys/acs/summary_file/2023/table-based-SF/data/5YRData/acsdt5y2023-b25003.dat （26,878,591 bytes）
- 篩選規則：`.dat` 為 pipe 分隔，GEO_ID 形如 `1400000US36061000100`；保留前綴 `1400000US36` 且 county ∈ {005,047,061,081,085} 者，GEOID = GEO_ID 去掉 `1400000US` 前綴（11 碼）。全國原始 .dat 未留存，只留篩選後合併 CSV（欄位名轉回 API 慣例，如 `B25064_E001` → `B25064_001E`）。
- tract 邊界：TIGER/Line 2023，https://www2.census.gov/geo/tiger/TIGER2023/TRACT/tl_2023_36_tract.zip （邊界基準日 2023-01-01，2023-11-22 發布；全 NY state 檔，join 時只用五 county tract）。

變數：B25064_001E 中位數毛租金、B19013_001E 家戶收入中位數、B25077_001E 房屋價值中位數、B25003_001E 占用戶總數、B25003_002E 自有、B25003_003E 租屋；各附 MOE（_M 後綴）。
授權：美國聯邦政府資料，公開使用，註明來源；不得暗示 Census 背書。
五年期為 60 個月 pooled 估計、經通膨調整到期末年份幣值，非單年值。

## 檔案

| 檔名 | 列數 | 大小 (bytes) | SHA-256 | vintage | 年份類別 | Airbnb 原生 |
|---|---:|---:|---|---|---|---|
| acs_2018_2022_5yr.csv | 2,327 | 206,068 | 859988856fbb028efb5ee21f990930a1f8493047d2a18eefc4bb207d9b22c5b5 | ACS 2018–2022 5yr（主版） | 其他年份 | 否 |
| acs_2019_2023_5yr.csv | 2,327 | 206,826 | 47ac15ed481d9edfd3784122227dc7c2445800a8fdbdce002085b1abb949b5be | ACS 2019–2023 5yr（對照，發布日在快照後） | 其他年份 | 否 |
| tl_2023_36_tract.zip | 5,411（全 NY state tract；其中五 county 2,327） | 8,854,208 | 010dfd8893c8a2a6482c7a0420b0113a8c0a0029137d0f904635014f39ffb918 | TIGER/Line 2023 | 其他年份 | 否 |

## 驗證

- tract 數：兩版皆 2,327，與 TIGER 2023 五 county tract 數完全一致（005:361、047:805、061:310、081:725、085:126），GEOID 可完全對齊。
- 抑制負值（API/summary file 負值代碼，如 -666666666，入模前應設 NaN）：
  - 2018–2022：B25064_001E 145/2,327（6.2%）、B19013_001E 126（5.4%）、B25077_001E 360（15.5%）、B25003_001E/003E 0。空白值 0。
  - 2019–2023：B25064_001E 137（5.9%）、B19013_001E 135（5.8%）、B25077_001E 391（16.8%）、B25003 0。
- 正值分布（2018–2022）：毛租金中位數 $1,764（範圍 278–3,501，MOE 中位數 215）；收入中位數 $78,750（11,406–250,001，MOE 中位數 20,384）；房價中位數 $755,900（9,999–2,000,001，MOE 中位數 106,369）；租屋比例中位數 0.656（B25003_003E/B25003_001E，n=2,231，總戶數 0 的 tract 96 個）。
- 對照版（2019–2023）中位數：毛租金 $1,818、收入 $81,982、房價 $782,450、租屋比例 0.665。
- TIGER zip 內容：.shp/.shx/.dbf/.prj/.cpg + ISO XML；dbf 欄位含 STATEFP/COUNTYFP/TRACTCE/GEOID/INTPTLAT/INTPTLON。

## GitHub 上傳缺口（2026-12-13）

`tl_2023_36_tract.zip`（shapefile，binary）**未上傳**至 repo。取得方式：`curl -O https://www2.census.gov/geo/tiger/TIGER2023/TRACT/tl_2023_36_tract.zip`，下載後 SHA-256 應為上表 `010dfd8893c8…`（全 hash 見上表）。ACS 兩份 CSV 已上傳。
