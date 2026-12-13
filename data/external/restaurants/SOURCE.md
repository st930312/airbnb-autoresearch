# SOURCE — 餐廳密度（DOHMH Restaurant Inspection Results）

- 下載日期：2026-12-13
- 是否 Airbnb 原生：否（NYC DOHMH 官方檢查資料；用法 3 區域聚合）
- 年份類別：其他年份（篩 inspection_date ≤ 2023-12-31）
- 官方來源：NYC Open Data dataset 43nn-pn8j，DOHMH New York City Restaurant Inspection Results
  - 資料集頁：https://data.cityofnewyork.us/Health/DOHMH-New-York-City-Restaurant-Inspection-Results/43nn-pn8j
  - SODA endpoint：https://data.cityofnewyork.us/resource/43nn-pn8j.csv
- 查詢參數：`$select=camis,dba,boro,zipcode,cuisine_description,inspection_date,latitude,longitude,bin,bbl,nta,census_tract,community_board`；`$where=inspection_date<='2023-12-31T23:59:59'`；`$order=camis,inspection_date`；`$limit=50000&$offset=0`（總列數 43,418 < 50,000，一頁抓完；下載前以 count(*) 確認同為 43,418）
- 授權：NYC Open Data 通則（Local Law 11 of 2012，免註冊、無使用限制，公開再發布須標示來源與版本）
- 配對方式：座標半徑聚合（CAMIS 去重後 250m/500m 餐廳數、cuisine 多樣性）；保留 camis/bin/bbl/zipcode/nta 原始鍵

## 檔案

| 檔名 | 列數（不含表頭） | 大小 bytes | SHA-256 |
|---|---:|---:|---|
| dohmh_restaurant_inspections_le2023.csv | 43418 | 7195626 | 7ea2e5f9c0a3b16f6d5bb696e5df7cd3fe0568a1d119b7ea522f8efb7dc2ead4 |

- 欄位：camis, dba, boro, zipcode, cuisine_description, inspection_date, latitude, longitude, bin, bbl, nta, census_tract, community_board
- distinct camis：13581（列為檢查紀錄列，同一餐廳多次檢查/多列，特徵階段須以 camis 去重）
- inspection_date 範圍：1900-01-01T00:00:00.000 至 2023-12-29T00:00:00.000；其中 1900-01-01 占位列 4,148 列（4,148 個 camis，疑未檢查/無日期，特徵階段須排除或另行處理）
- latitude 非空 42777 列（另有 latitude=0 共 523 列，須排除）；zipcode 非空 42834 列
- boro 分布：{'Bronx': 3808, 'Manhattan': 17217, 'Queens': 9661, 'Brooklyn': 10758, 'Staten Island': 1718, '0': 256}（boro='0' 為未知 256 列）

## 限制

- Survivorship：資料集只含現行 active 且最近檢查前三年內的紀錄；2023 年存在但之後歇業的餐廳會缺席，密度訊號被低估而非高估，報告須註明。
- 座標偏移約 150m：以 500m 計數為主，250m/最近距離為輔。

## GitHub 上傳分片（2026-12-13）

connector 實際 HTTP body 上限約 5 MiB（文件寫 16 MiB，實測 6.26 MB 批回 413），本族超過約 4.2 MB 的檔案切為 `_part1`、`_part2`… 分片上傳：CSV 每份重複表頭、列數合計與原檔相同，合併方式同 nypd/SOURCE.md（head 取表頭 + 逐份 tail -n +2）；GeoJSON 每份為合法 FeatureCollection、features 合計與原檔相同。原檔大小與 SHA-256 見上表。
