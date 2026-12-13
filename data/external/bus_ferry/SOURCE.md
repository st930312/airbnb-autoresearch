# SOURCE — 公車站與渡輪（MTA Bus Stops + NYC Ferry GTFS）

- 下載日期：2026-12-13
- 是否 Airbnb 原生：否（MTA / NYC Ferry；用法 3 座標距離/計數）
- 年份類別：公車＝其他年份切片（2023-12-31 有效版，見下）；渡輪＝現行版（2026 feed，vintage 風險見下）

## MTA Bus Stops

- 官方來源：NY State Open Data dataset 2ucp-7wg5，https://data.ny.gov/Transportation/MTA-Bus-Stops/2ucp-7wg5/about_data
- SODA endpoint：https://data.ny.gov/resource/2ucp-7wg5.csv
- 查詢參數：`$select=` 全部 21 個原始欄位（不含 computed region）；`$where=valid_from<='2023-12-31T00:00:00' AND valid_to>='2023-12-31T00:00:00'`；`$order=route_id,stop_sequence`；`$limit=50000`（該切片 24,980 列，一頁抓完）
- Vintage 說明：資料集 2024-12-20 才發布（原報告註記的 vintage 風險），但內容含 2018 年起的歷史 bundle 與 valid_from/valid_to；整檔 3,258,243 列為歷年 route-stop 列。為符合其他年份口徑，**只下載 2023-12-31 當日有效的切片**（bundle 2023Sep，valid 2023-11-10 至 2024-01-06），不用現行 in_effect 版（2026Sep bundle，valid 2026-11-16 起）。風險殘留：歷史 bundle 為事後發布的回溯資料，站點狀態以 valid 區間為準。
- 授權：NY State Open Data / MTA 條款，公開使用註明來源
- 配對方式：latitude/longitude 半徑計數（distinct stop_id）、路線數（distinct route_id）、最近站距離

| 檔名 | 列數（不含表頭） | 大小 bytes | SHA-256 |
|---|---:|---:|---|
| mta_bus_stops_2023-12-31_slice.csv | 24980（route-stop 列；distinct stop_id 15083、distinct route_id 350） | 6261255 | 3fbb92093a7c8262fc5f191dc221b09407aec072ac1c387210acd586c4113faf |

- 欄位：valid_from, valid_to, in_effect, route_id, route_short_name, route_long_name, route_description, route_color, stop_id, stop_name, stop_sequence, direction_id, direction, revenue_stop, timepoint, boarding, alighting, is_cbd, latitude, longitude, bundle；latitude 全列非空

## NYC Ferry GTFS static

- 官方來源：https://www.ferry.nyc/developer-tools/ 頁面連結的 GTFS zip：http://nycferry.connexionz.net/rtt/public/resource/gtfs.zip（Connexionz 為 NYC Ferry 系統供應商，連結 verbatim 出現在官方 developer tools 頁）
- 授權：NYC Ferry Developer Terms（非專屬、可撤銷授權），研究用途可接受；再散布前須看條款
- 配對方式：stops.txt 的 stop_lat/stop_lon 最近渡輪站距離
- Vintage 風險：下載到的 feed 為現行版，feed_info feed_start_date=20261127、feed_end_date=20271231、feed_version=20261203，屬 2026 年底狀態，非 2024 同年版；渡輪站網絡變化慢，但 2024 後新增/遷移站點會混入，報告須註明此為現行版近似。

| 檔名 | 內容 | 大小 bytes | SHA-256 |
|---|---|---:|---|
| nyc_ferry_gtfs.zip | stops.txt 50 站、routes.txt 7 條路線，另含 trips/stop_times/calendar/shapes/fare_attributes/agency/feed_info | 80251 | b0cd76e59bfe1ddccd97adac0087b43e0d5e8aaaddce3f48370eda7dd8031e03 |

- stops.txt 欄位：stop_id,stop_code,stop_name,stop_lat,stop_lon,wheelchair_boarding

## GitHub 上傳轉換（2026-12-13）

`nyc_ferry_gtfs.zip` 為 binary，repo 內改放解開的 10 個 GTFS `.txt` 於 `nyc_ferry_gtfs/` 子目錄；原 zip 大小與 SHA-256 見上表，要原封裝依上方官方連結重新下載。

## GitHub 上傳分片（2026-12-13）

connector 實際 HTTP body 上限約 5 MiB（文件寫 16 MiB，實測 6.26 MB 批回 413），本族超過約 4.2 MB 的檔案切為 `_part1`、`_part2`… 分片上傳：CSV 每份重複表頭、列數合計與原檔相同，合併方式同 nypd/SOURCE.md（head 取表頭 + 逐份 tail -n +2）；GeoJSON 每份為合法 FeatureCollection、features 合計與原檔相同。原檔大小與 SHA-256 見上表。
