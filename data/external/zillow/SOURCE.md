# SOURCE — Zillow ZORI 租金指數（ZIP 層級）

- 下載日期：2026-12-13
- 是否 Airbnb 原生：否（Zillow Research 聚合指數；用法 3，事前外部市場資訊，非目標洩漏）
- 年份類別：其他年份（特徵階段只用 ≤2023-12 月份；原始檔含 2024 後月份，禁用該段）
- 官方來源：https://www.zillow.com/research/data/（Rentals → ZORI，ZIP Code geography）
  - 實際下載檔（Zillow 官方檔案 CDN）：https://files.zillowstatic.com/research/public_csvs/zori/Zip_zori_uc_sfrcondomfr_sm_month.csv
  - 取得方式註明：zillow.com/research/data 直接抓取回 403（頁面文字可讀但下載連結不在靜態 HTML）；上述 CDN URL 為搜尋結果中 verbatim 出現的官方檔案連結，檔案直接自 Zillow CDN 取得，未用非官方鏡像、未 scrape listing 頁。
  - 伺服器 Last-Modified：2026-11-16（現行月度版）
- 授權：Zillow Research 資料免費公開使用，**須標示「Data Provided by Zillow Group」**；禁止 scrape Zillow listing 頁，本檔為官方聚合下載。
- 配對方式：ZIP 層級（RegionName=ZIP）；目標資料無 ZIP 欄位，須以座標 point-in-polygon 對 ZIP 邊界（邊界檔另需取得）或 neighbourhood 對照。
- 查詢參數：無（全國 ZIP 整檔）；另存 NYC 子集：State='NY' 且 CountyName ∈ {Bronx, Kings, New York, Queens, Richmond} County。

## 檔案

| 檔名 | 列數（不含表頭） | 大小 bytes | SHA-256 |
|---|---:|---:|---|
| Zip_zori_uc_sfrcondomfr_sm_month.csv（原始全國檔） | 8355 | 10239884 | 9e2e5c99f552006658526ed6e8e06f9346e46c52edfde1e72c5bf43997a2e35e |
| zori_zip_nyc_counties.csv（NYC 五 county 子集，衍生） | 155 | 275234 | d68b3afdd9709c0f35d0b065b9fc74c358f9d8c209dbeab87b0010263ebbfced |

- 識別欄位：RegionID, SizeRank, RegionName, RegionType, StateName, State, City, Metro, CountyName；月份欄 2015-01-31 至 2026-10-31，共 142 個月（寬表）
- NYC 子集 county 分布：{'Kings County': 37, 'Queens County': 43, 'Bronx County': 21, 'Richmond County': 9, 'New York County': 45}；2023-12-31 欄非空 115/155 個 ZIP（其餘 ZIP 該月無 ZORI 值，特徵階段須處理缺值）

## 限制

- 指數修訂 vintage 噪音：現行下載版的 2023 值經事後修訂，不等於 2024 時點可見值，報告須註明。
- ZORI 為 smoothed、all homes plus multifamily（sfrcondomfr）口徑。

## GitHub 上傳分片（2026-12-13）

connector 實際 HTTP body 上限約 5 MiB（文件寫 16 MiB，實測 6.26 MB 批回 413），本族超過約 4.2 MB 的檔案切為 `_part1`、`_part2`… 分片上傳：CSV 每份重複表頭、列數合計與原檔相同，合併方式同 nypd/SOURCE.md（head 取表頭 + 逐份 tail -n +2）；GeoJSON 每份為合法 FeatureCollection、features 合計與原檔相同。原檔大小與 SHA-256 見上表。
