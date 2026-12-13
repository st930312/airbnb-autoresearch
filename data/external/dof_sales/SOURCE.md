# SOURCE — 房地產交易價（NYC DOF Annualized Sales）

- 下載日期：2026-12-13
- 是否 Airbnb 原生：否（NYC Department of Finance；用法 3，事前外部市場資訊，非目標洩漏）
- 年份類別：其他年份（2021、2022、2023 逐年交易；2023 年檔於 2024 年中發布，嚴格 point-in-time 可只用 2021–2022、2023 作敏感度，報告須註明）
- 官方來源：https://home4.nyc.gov/site/finance/property/property-annualized-sales-update.page（頁面 verbatim 連結的逐 borough Excel）
  - URL 型式：https://home4.nyc.gov/assets/finance/downloads/pdf/rolling_sales/annualized-sales/{year}/{year}_{borough}.xlsx
- 授權：NYC 官方公開資料，免 key，註明 DOF 來源
- 配對方式：無座標欄位；BBL 由 BOROUGH+BLOCK+LOT 組成，座標 join 需 PLUTO 座標表（或先以 NEIGHBORHOOD 名稱聚合，名稱體系與目標 neighbourhood 須對照）；另保留 ZIP CODE、ADDRESS 原始欄位
- 查詢參數：無（逐年逐 borough 整檔，15 檔）

## 檔案（每檔單一 sheet，表頭在第 7 列，列數為表頭後非空資料列）

| 檔名 | 資料列數 | 大小 bytes | SHA-256 |
|---|---:|---:|---|
| 2021_manhattan.xlsx | 22756 | 2392011 | 473c79e4b53e7792ea63f3ed0fe3bf2e1059fe7d805c711b57dc6ff646045302 |
| 2021_bronx.xlsx | 7692 | 875625 | 9522f639b40b5937067c183afff7984f64b5c44abf68a88270dd65260b86b86b |
| 2021_brooklyn.xlsx | 28965 | 3212511 | 8932bb27c39747e86625e29104f2a8db2cce10cf3f362448a12b5253a7c48186 |
| 2021_queens.xlsx | 29812 | 3296503 | bbb78253b5c40fb362d0d5998b470d83442d6d4f7dc817079b9bdc0089f26639 |
| 2021_staten_island.xlsx | 9865 | 1119347 | b46fbab832f297df1efce835382b6dab705b0e16ba392f239b7c5f57d19de8af |
| 2022_manhattan.xlsx | 21787 | 2282690 | b7250fa26913cd4950f4d1cf3d4fa2ad8447f352f7b23f3ceab4bbf598a99288 |
| 2022_bronx.xlsx | 7300 | 833864 | c1598210513513efdf643c68f69d67dae07fb14890902474ef212d382ddf0ddf |
| 2022_brooklyn.xlsx | 26855 | 2995784 | 8c492456dd8f9c8a6e189c91a3df95029a75e6f9a57cb9a1f672617ab4335009 |
| 2022_queens.xlsx | 28840 | 3185385 | 370f3a2c37fdbb63231a5d87e3b72e3495cc78e53ef0edcc6e1038163aba4d82 |
| 2022_staten_island.xlsx | 8645 | 990790 | db33240feb65422edeb088eee259b8fd7b52f4c5463b7f375e974cc16142ad22 |
| 2023_manhattan.xlsx | 17009 | 1553970 | fba9da2ebf2f71dc9f25d04c3d74787ea200517cd5d6e9620b6c6b5cadb3c766 |
| 2023_bronx.xlsx | 5920 | 630231 | 8693c76f2c4db4737a625ed7e96e07039973116d96a089b39cdf685409297617 |
| 2023_brooklyn.xlsx | 21635 | 2230145 | a96b0f9a4417e549e63080e2186f91a19e751e10ef03833d92e10245c8715129 |
| 2023_queens.xlsx | 24256 | 2480759 | 920965914abdbdb163abaa2dfc9a630b79df48def3bb69c1ba1b30b024c3a594 |
| 2023_staten_island.xlsx | 7591 | 821804 | a1785db4a860715e66e9372f1d9b3583dae5c22434e3852ad71c2a018c57f7e1 |

- 合計：268928 列，28901419 bytes
- 欄位（21 欄，原始檔保留未改）：BOROUGH、NEIGHBORHOOD、BUILDING CLASS CATEGORY、TAX CLASS AT PRESENT、BLOCK、LOT、EASE-MENT、BUILDING CLASS AT PRESENT、ADDRESS、APARTMENT NUMBER、ZIP CODE、RESIDENTIAL UNITS、COMMERCIAL UNITS、TOTAL UNITS、LAND SQUARE FEET、GROSS SQUARE FEET、YEAR BUILT、TAX CLASS AT TIME OF SALE、BUILDING CLASS AT TIME OF SALE、SALE PRICE、SALE DATE

## 限制（特徵階段規則，事先註明）

- $0/名義交易須排除（規則事先定）；building class 篩選與價格異常處理同。
- join 依賴 PLUTO 座標表（BBL→座標）；150m 偏移下只做 500m/1km 聚合中位數，不做單一 lot 配對。

## GitHub 上傳轉換（2026-12-13）

原檔為 15 個 `.xlsx`（binary，connector 無法上傳），repo 內改放同名 `.csv`（如 `2023_manhattan.csv`）：以 openpyxl read_only/data_only 逐列轉出全部 sheet 列（含第 1–6 列標題與第 7 列表頭），日期轉 ISO 格式，空值為空字串。原 xlsx 的大小與 SHA-256 見上表；要原檔依上方 URL 型式重新下載並以 hash 核對。轉換可能改變日期/數字呈現格式，精確值以原 xlsx 為準。
