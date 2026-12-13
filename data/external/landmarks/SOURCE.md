# SOURCE — 歷史地標（LPC Designated and Calendared Buildings and Sites）

- 下載日期：2026-12-13
- 是否 Airbnb 原生：否（NYC Landmarks Preservation Commission；用法 3 密度聚合）
- 年份類別：其他年份（以 desdate 篩 ≤2023-12-31；原始檔為現行版全集，含 2024 後指定，特徵階段必須篩日期並排除 CALENDARED）
- 官方來源：NYC Open Data dataset ncre-qhxs，https://data.cityofnewyork.us/Housing-Development/Designated-and-Calendared-Buildings-and-Sites/ncre-qhxs
- SODA endpoint：https://data.cityofnewyork.us/resource/ncre-qhxs.csv
- 查詢參數：`$select=` 全部 29 個原始欄位（不含 computed region）；無 `$where`（保留 desdate/caldate/status 供特徵階段切 vintage）；`$order=lp_number`；`$limit=50000`（總列數 39395，一頁抓完，下載前 count(*) 確認一致）
- 授權：NYC Open Data 通則（免註冊、無使用限制，公開再發布須標示來源）
- 配對方式：latitude/longitude 500m 密度（不用 district 內/外二元判定，150m 偏移下邊界翻轉）；保留 bbl/bin_number/lp_number/hist_distr 原始鍵

## 檔案

| 檔名 | 列數（不含表頭） | 大小 bytes | SHA-256 |
|---|---:|---:|---|
| lpc_designated_calendared_buildings_sites.csv | 39395 | 13857568 | 41650ba74d7de03a8090f0bf4ce07208ca460906b0ccc77adcac0bfa84058408 |

- 欄位：bin_number, bbl, boroughid, block, lot, lp_number, lm_name, pluto_addr, desig_addr, public_hea, lm_type, hist_distr, other_hear, boundaries, most_curre, status, last_actio, count_bldg, non_bldg, vacant_lot, secnd_bldg, desdate, caldate, latitude, longitude, council, cd, bct2020, nta2020
- status 分布：{'DESIGNATED': 39392, 'CALENDARED': 3}；desdate 非空 39392，其中 desdate ≤2023-12-31 共 38791 列
- lm_type 分布（前列）：[['Historic District', 36938], ['Individual Landmark', 2090], ['Scenic Landmark', 212], ['Interior Landmark', 152], ['Individual', 3]]（多數為 historic district 內逐棟建築）
- latitude、bbl 全列非空

## GitHub 上傳分片（2026-12-13）

connector 實際 HTTP body 上限約 5 MiB（文件寫 16 MiB，實測 6.26 MB 批回 413），本族超過約 4.2 MB 的檔案切為 `_part1`、`_part2`… 分片上傳：CSV 每份重複表頭、列數合計與原檔相同，合併方式同 nypd/SOURCE.md（head 取表頭 + 逐份 tail -n +2）；GeoJSON 每份為合法 FeatureCollection、features 合計與原檔相同。原檔大小與 SHA-256 見上表。
