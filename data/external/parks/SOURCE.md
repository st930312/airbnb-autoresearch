# 公園與水岸 — SOURCE

下載日期：2026-12-13（Asia/Taipei）
年份類別：其他年份（現行版，2026-12-13 下載；非 2024 靜態快照）
Airbnb 原生：否
範圍：只要紐約 — NYC 五 borough。
配對方式：座標距離 — listing 點到公園 MultiPolygon 邊界的最短距離（點在 polygon 內為 0，shapely STRtree 粗篩）、半徑內公園面積、水岸 MultiLineString 最短距離。保留原始 geometry 與屬性（acres、typecategory、subcategory、waterfront、borough、acquisitiondate、gispropnum/objectid 等），未只存聚合值。
用法類別：距離/區域聚合特徵，非同房源資料，無同房源價格洩漏問題。與原資料同切 train/valid/test 時，特徵計算只用座標、不看 y。

## 來源

- NYC Parks Properties（NYC Open Data dataset enfh-gkve，現行版；舊版 ghu2-eden 已指向此版）
  - 頁面：https://data.cityofnewyork.us/d/enfh-gkve
  - 實際 endpoint：https://data.cityofnewyork.us/resource/enfh-gkve.geojson?$limit=50000 （HTTP 200，一次成功，無 throttling）
  - geometry 欄位名為 multipolygon（GeoJSON geometry），屬性含 acres、typecategory、subcategory、waterfront、borough、acquisitiondate、retired 等。
- 水岸：NYC Planimetric Database: Shoreline（NYC Open Data dataset 59xk-wagz）
  - 確認方式：Socrata catalog API `https://api.us.socrata.com/api/catalog/v1?domains=data.cityofnewyork.us&q=shoreline&only=datasets` 首筆即 59xk-wagz「NYC Planimetric Database: Shoreline」；同系列 hydrography 為 pjs3-c3z5（2,206 筆），本次依計畫只下載 shoreline 一層。
  - 頁面：https://data.cityofnewyork.us/d/59xk-wagz
  - 實際 endpoint：https://data.cityofnewyork.us/resource/59xk-wagz.geojson?$limit=50000 （HTTP 200，一次成功，無 throttling）
- Socrata 免 token 下載，未註冊 token。兩檔皆遠小於 200MB，未需篩選版。
- 授權：NYC Open Data Terms of Use，公開使用、註明 City of New York 來源。
- 時間紀律：Parks Properties 現行版可能含 2024 後新增公園；acquisitiondate 欄位已保留，入模前可用它篩 2024 年底以前已存在者，或在報告註明此為小量時間噪音。Planimetric shoreline 變化極慢，vintage 風險低，但本檔為現行版而非 2024 版。

## 檔案

| 檔名 | 列數（features） | 大小 (bytes) | SHA-256 | vintage | 年份類別 | Airbnb 原生 |
|---|---:|---:|---|---|---|---|
| nyc_parks_properties.geojson | 2,061 | 7,942,290 | f5ae37d3f1d71a2d04f27a9fb476f90f3fb96174cc435c745b74f7e2f4e63ab1 | 現行版（2026-12-13 下載） | 其他年份（現行版） | 否 |
| nyc_planimetric_shoreline.geojson | 413 | 14,435,870 | 69e1ac8ea47e1371fd4cf3a544e0045616a732e4062263af3404555bef24a98c | Planimetric 現行版（2026-12-13 下載） | 其他年份（現行版） | 否 |

## 驗證

- 公園 2,061 筆，geometry 全為 MultiPolygon（2,061/2,061），retired 全為 False。
- acres：n=2,061，min 0.001、中位數 0.7、平均 14.78、max 2,771.747；≥1 acre 864 筆、≥10 acres 212 筆（面積門檻特徵可用）。
- typecategory 分布：Triangle/Plaza 356、Garden 351、Neighborhood Park 295、Jointly Operated Playground 260、Playground 250、Community Park 113、Nature Area 89、Recreational Field/Courts 75、Strip 67、Undeveloped 38、Mall 34、Parkway 29、Waterfront Facility 23、Buildings/Institutions 20、Managed Sites 15、Flagship Park 15、Historic House Park 12、Cemetery 12、Lot 5、Operations 2（type 篩選規則入模前須事先寫死）。
- borough：B 628、Q 478、X 399、M 396、R 160。waterfront：True 178、False 1,882、缺值 1。
- shoreline 413 筆，geometry 全為 MultiLineString，屬性 shape_leng/feat_code/status/sub_code/source_id。

## GitHub 上傳分片（2026-12-13）

connector 實際 HTTP body 上限約 5 MiB（文件寫 16 MiB，實測 6.26 MB 批回 413），本族超過約 4.2 MB 的檔案切為 `_part1`、`_part2`… 分片上傳：CSV 每份重複表頭、列數合計與原檔相同，合併方式同 nypd/SOURCE.md（head 取表頭 + 逐份 tail -n +2）；GeoJSON 每份為合法 FeatureCollection、features 合計與原檔相同。原檔大小與 SHA-256 見上表。
