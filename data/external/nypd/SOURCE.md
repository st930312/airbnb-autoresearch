# NYPD 治安（2023 投訴） — SOURCE

下載日期：2026-12-13（Asia/Taipei）
年份類別：其他年份（2023，刊登年前一年）
Airbnb 原生：否
範圍：只要紐約 — NYPD 全市投訴，篩 2023 年。
配對方式：座標距離/半徑計數 — listing 座標 500m（主）/250m（輔）內 2023 年 felony/misdemeanor 計數。保留逐筆原始欄位（日期、LAW_CAT_CD、經緯度）與座標配對鍵，未只存聚合值；未抓 suspect/victim 等人口欄位。
用法類別：區域聚合特徵（投訴密度），非同房源資料，無同房源價格洩漏問題。與原資料同切 train/valid/test 時，特徵計算只用座標、不看 y。解讀用「投訴密度」措辭，不標籤化街區；投訴量同時反映密度與報案傾向（confound）。

## 來源與查詢

- NYPD Complaint Data Historic（NYC Open Data dataset qgea-i56i）
  - 頁面：https://data.cityofnewyork.us/d/qgea-i56i
  - 未整檔下載；用 SODA API 只抓四欄：`$select=cmplnt_fr_dt,law_cat_cd,latitude,longitude`
  - 分頁方式（與原計畫的差異）：原計畫 `$limit=50000` + offset 分頁。實測 `$order=cmplnt_num` 的小查詢逾時（90 秒無回應），無 order 的 offset 分頁不保證不重不漏；改以日期切 24 個半月區間，每區間單頁 `$limit=50000`：
    `https://data.cityofnewyork.us/resource/qgea-i56i.csv?$select=cmplnt_fr_dt,law_cat_cd,latitude,longitude&$where=cmplnt_fr_dt >= '<起>T00:00:00' AND cmplnt_fr_dt < '<訖>T00:00:00'&$limit=50000`
    區間為 [每月 1 日, 16 日) 與 [16 日, 次月 1 日)，2023-01-01 至 2024-01-01 共 24 段，互斥且完整覆蓋 2023 年。每段列數 17,849–25,047，皆遠低於 50,000 上限，無截斷。
  - 節奏：免 token（未註冊 Socrata token），每段間隔 2 秒，24 段全部 HTTP 200 一次成功，無 throttling（無 429）、無重試。
  - 總量核對：事前 count 查詢 `$where=cmplnt_fr_dt between '2023-01-01T00:00:00' and '2023-12-31T23:59:59'` 回 553,468，與合併後總列數完全一致。
- 授權：NYC Open Data Terms of Use，註明 NYPD/NYC Open Data 來源。
- 時間紀律：只用 2023 年（刊登年前一年），不用 2024 年投訴。Historic 檔歷史紀錄可能有少量事後修正，以本 snapshot hash 為準。

## 檔案

| 檔名 | 列數 | 大小 (bytes) | SHA-256 | vintage | 年份類別 | Airbnb 原生 |
|---|---:|---:|---|---|---|---|
| nypd_2023.csv | 553,468 | 32,123,361 | 34355e760f8c4878c9496091b0aba8782cc31f46f744114388ac9dd2a5152bde | 2023 年投訴（Historic 檔 2026-12-13 snapshot） | 其他年份 | 否 |

## 驗證

- 總列數 553,468，與 API count 查詢一致；日期範圍 2023-01-01 至 2023-12-31。
- LAW_CAT_CD 分布：MISDEMEANOR 281,813（50.9%）、FELONY 185,713（33.6%）、VIOLATION 85,942（15.5%），無其他/空白類別。
- 缺座標：latitude/longitude 空白 11 列（0.002%）；座標為 0 者另有 2 列；有效座標 553,455 列，lat 40.4993–40.9127、lon -74.2532–-73.7006（NYC 範圍）。入模前排除空白與 0 座標共 13 列。

## GitHub 上傳分片（2026-12-13）

原檔 `nypd_2023.csv`（32,123,361 bytes、553,468 資料列、SHA-256 `34355e760f8c…`，全 hash 見 MANIFEST）超過 connector 單批 16 MiB 上限，repo 內切為 `nypd_2023_part1.csv`、`nypd_2023_part2.csv`、`nypd_2023_part3.csv`，每份重複表頭、列數合計 553,468。合併還原：

```bash
head -n 1 nypd_2023_part1.csv > nypd_2023.csv
tail -n +2 -q nypd_2023_part1.csv nypd_2023_part2.csv nypd_2023_part3.csv >> nypd_2023.csv
wc -l nypd_2023.csv   # 553469（含表頭）
```

修正（實測）：connector 實際 HTTP body 上限約 5 MiB（9.45 MB 與 6.26 MB 批皆回 413），原計畫切 3 份仍超限，改切 **8 份** `nypd_2023_part1.csv` … `nypd_2023_part8.csv`（每份重複表頭、列數合計 553,468）。合併：

```bash
head -n 1 nypd_2023_part1.csv > nypd_2023.csv
for f in nypd_2023_part1.csv nypd_2023_part2.csv nypd_2023_part3.csv nypd_2023_part4.csv nypd_2023_part5.csv nypd_2023_part6.csv nypd_2023_part7.csv nypd_2023_part8.csv; do tail -n +2 "$f" >> nypd_2023.csv; done
wc -l nypd_2023.csv   # 553469（含表頭）
```
