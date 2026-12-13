# SOURCE — 就業密度（Census LEHD LODES8 WAC）

- 下載日期：2026-12-13
- 是否 Airbnb 原生：否（U.S. Census Bureau LEHD；用法 3 區域聚合）
- 年份類別：其他年份（2021 為主版；2022 為敏感度版，見下）
- 官方來源：https://lehd.ces.census.gov/data/ → LODES8 目錄 https://lehd.ces.census.gov/data/lodes/LODES8/ny/wac/（目錄逐層確認檔名後下載）
  - https://lehd.ces.census.gov/data/lodes/LODES8/ny/wac/ny_wac_S000_JT00_2021.csv.gz
  - https://lehd.ces.census.gov/data/lodes/LODES8/ny/wac/ny_wac_S000_JT00_2022.csv.gz
  - https://lehd.ces.census.gov/data/lodes/LODES8/ny/ny_xwalk.csv.gz（block 座標與上層地理 crosswalk，join 必需）
  - https://lehd.ces.census.gov/data/lodes/LODES8/ny/version.txt
- 授權：聯邦公開資料，免 key，註明 Census LEHD 來源
- 配對方式：w_geocode（2020 census block GEOID）join xwalk tabblk2020 取 blklatdd/blklondd，再做 500m/1km 半徑就業聚合；NYC 五 county FIPS：36005 Bronx、36047 Kings、36061 New York、36081 Queens、36085 Richmond
- 查詢參數：無（州別整檔下載，NY 州檔小；特徵階段篩五 county）

## Vintage 判定（重要）

- 2021 版伺服器 Last-Modified：2023-11-01（2024 快照前可得）→ **主版**。
- 2022 版伺服器 Last-Modified：2024-10-03（可能晚於 2024 listings 快照時點）→ 只作敏感度對照，不作主分析，除非確認快照在 2024-10 之後。
- version.txt 內容為現行版（Data Vintage: 20261014_0725，Release Format Version 8.5）；xwalk 為現行版（createdate 20261014），block 邊界為 2020 census 地理、座標穩定，但上層地理欄位（選區等）為現行版，特徵階段只用 tabblk2020/blklatdd/blklondd/cty/trct。

## 檔案

| 檔名 | 列數（不含表頭） | 大小 bytes | SHA-256 |
|---|---:|---:|---|
| ny_wac_S000_JT00_2021.csv.gz | 104520（NY 州；NYC 五 county 24721） | 2653852 | c0c1ae60f7a3191619a9cfd9f107e77cd3e4daec9b8c1ca01467cd719d8f51f2 |
| ny_wac_S000_JT00_2022.csv.gz | 106994（NY 州；NYC 五 county 25279） | 2730593 | b4f824362357316cecbd211d2ecc6210a500316085e9c40c38fac8f4812c55cc |
| ny_xwalk.csv.gz | 288819 | 5210370 | c542fc2af8a86d3f1fed5942bd496a4edea11e7c39a7821679546fc79f69792c |
| version.txt | 3 行 | 123 | 29bbcef7595ac1e1af8e4c098bd871a577ecf9b401e6c44167546adf4b0d3291 |

- WAC 欄位：w_geocode, C000, CA01, CA02, CA03, CE01, CE02, CE03, CNS01, CNS02, CNS03, CNS04, CNS05, CNS06, CNS07, CNS08, CNS09, CNS10, CNS11, CNS12, CNS13, CNS14, CNS15, CNS16, CNS17, CNS18, CNS19, CNS20, CR01, CR02, CR03, CR04, CR05, CR07, CT01, CT02, CD01, CD02, CD03, CD04, CS01, CS02, CFA01, CFA02, CFA03, CFA04, CFA05, CFS01, CFS02, CFS03, CFS04, CFS05, createdate（C000 總就業；CNS01–CNS20 產業別；CE01–CE03 薪資級距；createdate 為檔案建立日）
- 2021 NYC county block 數：{'36005': 3326, '36047': 7386, '36061': 3124, '36081': 8488, '36085': 2397}；2022：{'36005': 3399, '36047': 7459, '36061': 3139, '36081': 8771, '36085': 2511}
- xwalk 關鍵欄位：tabblk2020、cty、trct、zcta、blklatdd、blklondd（NYC 五 county block 共 37984 列）

## GitHub 上傳轉換與缺口（2026-12-13）

- `ny_wac_S000_JT00_2021.csv.gz`、`ny_wac_S000_JT00_2022.csv.gz`：repo 內放解壓後的 `ny_wac_S000_JT00_2021.csv`、`ny_wac_S000_JT00_2022.csv`（內容與 gz 內 CSV 相同）；原 gz 大小與 SHA-256 見上表。
- `ny_xwalk.csv.gz` **未上傳**：解壓後 143,821,678 bytes 超過 GitHub 單檔 100 MiB 硬限，gz 本體為 binary connector 也推不了。取得方式：`curl -O https://lehd.ces.census.gov/data/lodes/LODES8/ny/ny_xwalk.csv.gz`，下載後 SHA-256 應為上表 `c542fc2af8a8…`（全 hash 見上表）。

## GitHub 上傳分片（2026-12-13）

connector 實際 HTTP body 上限約 5 MiB（文件寫 16 MiB，實測 6.26 MB 批回 413），本族超過約 4.2 MB 的檔案切為 `_part1`、`_part2`… 分片上傳：CSV 每份重複表頭、列數合計與原檔相同，合併方式同 nypd/SOURCE.md（head 取表頭 + 逐份 tail -n +2）；GeoJSON 每份為合法 FeatureCollection、features 合計與原檔相同。原檔大小與 SHA-256 見上表。
