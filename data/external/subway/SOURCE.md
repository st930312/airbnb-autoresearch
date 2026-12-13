# 地鐵可達性 — SOURCE

下載日期：2026-12-13（Asia/Taipei）
年份類別：2024 同年（出入口 2024 版）；車站清單為現行版（下載日版本，含 2024 後可能變更，見下）
Airbnb 原生：否
範圍：只要紐約 — MTA NYC Subway + Staten Island Railway。
配對方式：座標距離 — listing 座標對出入口/車站座標算最近距離與半徑計數（haversine 或投影座標 cKDTree）。保留原始欄位與配對鍵：Entrance Latitude/Longitude、GTFS Latitude/Longitude、Complex ID、Station ID、GTFS Stop ID、Daytime Routes、CBD，未只存聚合值。
用法類別：距離特徵（交通可達性），非同房源資料，無同房源價格洩漏問題。與原資料同切 train/valid/test 時，特徵計算只用座標、不看 y。

## 來源

- MTA Subway Entrances and Exits: 2024（data.ny.gov dataset i9wp-a4ja）
  - 頁面：https://data.ny.gov/Transportation/MTA-Subway-Entrances-and-Exits-2024/i9wp-a4ja
  - 實際 endpoint：https://data.ny.gov/api/views/i9wp-a4ja/rows.csv?accessType=DOWNLOAD （HTTP 200，一次成功，無 throttling）
- MTA Subway Stations（data.ny.gov dataset 39hk-dx4f，現行版持續更新）
  - 頁面：https://data.ny.gov/Transportation/MTA-Subway-Stations/39hk-dx4f
  - 實際 endpoint：https://data.ny.gov/api/views/39hk-dx4f/rows.csv?accessType=DOWNLOAD （HTTP 200，一次成功，無 throttling）
- Socrata 免 token 下載，未註冊 token。
- 授權：NY State Open Data / MTA Open Data 條款，公開使用並註明來源。
- 時間紀律：主分析距離用出入口 2024 版（2024 同年靜態快照）；車站清單是現行版，可能含 2024 後新站/改名，只取路線/CBD/ADA 等屬性並註明版本為下載日 2026-12-13 現行版，入模前應檢查是否有快照後開通車站需排除。

## 檔案

| 檔名 | 列數 | 大小 (bytes) | SHA-256 | vintage | 年份類別 | Airbnb 原生 |
|---|---:|---:|---|---|---|---|
| mta_subway_entrances_exits_2024.csv | 2,120 | 280,155 | 0ad1299502ac29848b2f9798af7f2449a4f51966222f2aa96c154706597842e2 | 2024 版 | 2024 同年 | 否 |
| mta_subway_stations.csv | 496 | 69,292 | d5094fc7b3678cb84cc686912ca30def57115a78a197dd5d69b00dccd52bd4c6 | 現行版（2026-12-13 下載） | 其他年份（現行版） | 否 |

## 驗證

- 出入口 2,120 列（預期約 1,800，實際較多，含 SIR 與全部出入口類型）；車站 496 列（預期約 470）。
- 座標完整且在 NYC 範圍：出入口 lat 40.5122–40.9036、lon -74.2529–-73.7542（2,120/2,120 有座標）；車站 lat 40.5128–40.9031、lon -74.2520–-73.7554（496/496）。
- Entry Allowed：YES 2,072 / NO 48（NO 者算距離時應排除或分開）；Exit Allowed：YES 2,113 / NO 7。
- 出入口 borough：M 868、B 580、Q 355、Bx 251、SI 66；Entrance Type 以 Stair 1,629 為主。
- 車站 borough：Bk 169、M 153、Q 83、Bx 70、SI 21；CBD true 95 / false 401；ADA 1（全 accessible）166、2（部分）8、0 322。
