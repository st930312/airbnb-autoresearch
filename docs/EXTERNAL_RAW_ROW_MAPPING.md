# 外部資料 raw row 對應文件（EXTERNAL_RAW_ROW_MAPPING）

產出日期：2026-12-13。範圍：NYC Airbnb 2024 價格預測，外部十族（acs、subway、parks、nypd、restaurants、employment、zillow、bus_ferry、landmarks、dof_sales）存於 `external/`，每族來源與 vintage 見各族 `SOURCE.md`，彙總見 `external/MANIFEST.md`。

目的：外部資料先找到對應的 raw data row 才有意義。本文用 train.csv 一列具體 listing，逐族示範「原始檔哪一列 → 用什麼鍵/公式對應 → 算出什麼特徵值」，所有數字皆為 2026-12-13 以本機檔案實算（純 Python stdlib，未跑 fit、未開 test 評估、未改程式碼），並附驗證指令供其他 agent 複核。特徵定義（半徑、門檻、篩選）是示範口徑，正式入模前須事先寫死、不可看 validation 結果再挑。

## 0. 示例 listing 與共通計算定義

示例取 train.csv 第 2 列（座標精度高、十族皆有近鄰，便於示範）：

| 欄位 | 值 |
|---|---|
| id | 1000041661179181846 |
| neighbourhood_group / neighbourhood | Manhattan / Upper East Side |
| latitude, longitude | 40.7718464804292, -73.95974140912894 |
| room_type | Entire home/apt |
| price | 215.0（**僅作示例標示，是目標 y，不是特徵**；以下所有對應計算都不使用 price） |

共通定義：

- 點對點距離：haversine，地球半徑 R=6,371,008.8 m。`a=sin²(Δφ/2)+cosφ1·cosφ2·sin²(Δλ/2)`，`d=2R·asin(√a)`。
- 點到 polygon/線距離：以 listing 為原點做局部等距投影（x=Δλ·R·cosφ0，y=Δφ·R，單位 m），再算點到每條邊線段的最短距離；點在 polygon 內距離定義為 0。point-in-polygon 用 ray casting（奇偶規則，含洞）。
- 半徑計數：距離 ≤ 半徑（含邊界）計入。示範半徑 250/500/1000 m。
- Airbnb 公開座標可能偏移約 150 m（Inside Airbnb 慣例）：因此 250 m 計數與「最近距離」對偏移敏感，只作輔助；500 m 以上計數、tract/ZIP 層級聚合較穩健；單棟 lot 配對（如 DOF 單筆交易）不可做。以下每個數字都要在這個誤差尺度下解讀——例如最近地鐵入口 181.6 m，偏移後真值可能約 30–330 m，但「500 m 內有 2 個 complex」這類結論穩健得多。

複核示例列本身：

```bash
grep '^1000041661179181846' ~/workspace/airbnb-autoresearch-prepared/prepared/train.csv
wc -l ~/workspace/airbnb-autoresearch-prepared/prepared/train.csv   # 14532（含表頭，train 14,531 列）
```

以下指令皆以 `cd ~/workspace/airbnb-autoresearch-prepared/external` 為前提。檔案完整性先對 MANIFEST：`sha256sum <檔>` 前 12 碼須與 `external/MANIFEST.md` 表格一致（2026-12-13 已全數核對相符）。

## 1. ACS（acs/）— point-in-polygon → GEOID → 查表

原始檔：`acs/tl_2023_36_tract.zip`（TIGER/Line 2023 tract 邊界，5,411 個 NY state tract，其中五 county 2,327 個）＋ `acs/acs_2018_2022_5yr.csv`（主版，2,327 列）。

對應過程：listing 座標對五 county tract polygon 做 point-in-polygon，恰落入 1 個 tract（ray casting 命中 ring 數為奇數），得 GEOID，再以 GEOID 查 ACS 表。命中 tract 的 DBF 原始列：

```
STATEFP=36, COUNTYFP=061, TRACTCE=012800, GEOID=36061012800,
NAMELSAD=Census Tract 128, ALAND=178794, AWATER=0,
INTPTLAT=+40.7713809, INTPTLON=-073.9615172
```

ACS 主版對應 raw row（原文照貼）：

```
36061012800,36,061,012800,2694,290,205685,44779,2000001,-333333333,2414,359,1745,305,669,206
```

欄位對照表頭 `GEOID,state,county,tract,B25064_001E,B25064_001M,B19013_001E,B19013_001M,B25077_001E,B25077_001M,B25003_001E,B25003_001M,B25003_002E,B25003_002M,B25003_003E,B25003_003M`，即：中位數毛租金 $2,694/月（MOE 290）、家戶收入中位數 $205,685（MOE 44,779）、房屋價值中位數 $2,000,001（top-code 上限，MOE 為負值代碼 -333333333，入模前須設 NaN 或截尾旗標）、占用戶總數 2,414、自有 1,745、租屋 669。

特徵值示例：`acs_median_rent=2694`、`acs_median_income=205685`、`acs_renter_share=669/2414=0.277`、`acs_rent_income_ratio=2694×12/205685=0.157`。對照版 2019–2023 同 GEOID 列為租金 2,564、收入 189,583、租屋比例 743/2382=0.312——只作敏感度（理由見 §11 vintage）。

注意：tract 面積 ALAND 僅 0.179 km²，150 m 座標偏移有可能跨 tract 邊界；正式版可加「500 m 內 tract 距離加權」作穩健性對照，但主口徑先用 point-in-polygon 單一 GEOID，定義簡單可複核。ACS 負值代碼（如 -666666666）全表存在（主版租金欄 145/2,327 列），入模前一律轉 NaN，不可當數值。

驗證指令：

```bash
grep '^36061012800' acs/acs_2018_2022_5yr.csv
grep '^36061012800' acs/acs_2019_2023_5yr.csv
wc -l acs/acs_2018_2022_5yr.csv        # 2328（含表頭）
unzip -l acs/tl_2023_36_tract.zip
sha256sum acs/acs_2018_2022_5yr.csv acs/tl_2023_36_tract.zip   # 前12: 859988856fbb / 010dfd8893c8
```

point-in-polygon 複核需讀 shapefile（本機 venv 無 shapely/geopandas；本文以 stdlib 解析 .shp/.dbf + ray casting 實算，命中 GEOID=36061012800）。驗證 agent 若有 shapely：`tract[tract.contains(Point(-73.95974140912894, 40.7718464804292))].GEOID` 應得同一值。

## 2. 地鐵（subway/）— 入口座標距離

原始檔：`subway/mta_subway_entrances_exits_2024.csv`（2024 版，2,120 列）；`subway/mta_subway_stations.csv`（現行版，496 列，只取屬性）。

最近入口 raw row（原文照貼關鍵欄位）：

```
Division=IRT, Line=Lexington Av, Borough=M, Stop Name=77 St, Complex ID=398,
Station ID=398, GTFS Stop ID=627, Daytime Routes=6, Entrance Type=Stair,
Entry Allowed=YES, Exit Allowed=YES,
Entrance Latitude=40.7734786, Entrance Longitude=-73.959652
```

距離計算：Δlat=0.0016321°（向北約 181.5 m）、Δlon=0.0000894°（向東約 7.5 m），haversine 得 **181.6 m**。次近兩個入口同屬 77 St（187.6 m、196.2 m）。以 Complex ID=398 join 車站清單得屬性列：`GTFS Stop ID=627, CBD=false, ADA=0, GTFS Latitude=40.77362, GTFS Longitude=-73.959874`。

特徵值示例（只計 Entry Allowed=YES）：`subway_nearest_entrance_m=181.6`；500 m 內入口 10 個、distinct Complex 2 個（77 St 的 6 號線與 72 St 的 Q 線）、路線 {6, Q} 共 2 條；1000 m 內入口 38 個、Complex 6 個、路線 {4,5,6,M,Q} 共 5 條。

注意：入口數受同一車站多入口灌水，distinct Complex 數與路線數比入口總數更能代表可達性；Entry Allowed=NO 的 48 列應排除（本文已排除）。

驗證指令：

```bash
grep '40.7734786' subway/mta_subway_entrances_exits_2024.csv
wc -l subway/mta_subway_entrances_exits_2024.csv subway/mta_subway_stations.csv   # 2121 / 497
python3 -c "
import math
lat,lon,la,lo=40.7718464804292,-73.95974140912894,40.7734786,-73.959652
a=math.sin(math.radians(la-lat)/2)**2+math.cos(math.radians(lat))*math.cos(math.radians(la))*math.sin(math.radians(lo-lon)/2)**2
print(2*6371008.8*math.asin(math.sqrt(a)))"   # 181.64
```

## 3. 公園與水岸（parks/）— polygon/線距離

原始檔：`parks/nyc_parks_properties.geojson`（現行版，2,061 個 MultiPolygon feature）；`parks/nyc_planimetric_shoreline.geojson`（413 個 MultiLineString）。

最近公園 feature 屬性（原文照貼關鍵欄位；geometry 為 MultiPolygon 座標串，不在此貼）：

```
signname=Park Avenue Malls, gispropnum=M060C, acres=4.623,
typecategory=Mall, subcategory=Sitting Area/Triangle/Mall,
waterfront=false, borough=M, acquisitiondate=1890-06-04T00:00:00.000,
zipcode=10021, 10022, 10028, 10029, 10065, 10075, 10128
```

點到 polygon 邊界最短距離（局部投影 + 點到線段）= **257.1 m**。次近為 Central Park（gispropnum=M010，acres=840.01，Flagship Park，acquisitiondate=1856-02-05）距離 **586.4 m**；第三為 St. Catherine's Park（M079，1.383 acres）692.7 m。最近水岸線段（shoreline feature，shape_leng=394.97，feat_code=3900，status=Unchanged）距離 **972.1 m**（東河方向）。

特徵值示例：`park_nearest_m=257.1`、`park_nearest_ge10acre_m=586.4`（Central Park）、`shoreline_nearest_m=972.1`；500 m 內公園 polygon 1 個（面積和 4.623 acres）；1000 m 內 5 個、面積和 853.93 acres——其中 Central Park 一個就佔 840.01，面積和對大型公園極敏感，正式版建議用 log 或改用「距 ≥10 acres 公園距離」，不要直接用面積和。

注意：現行版可能含 2024 後新增公園；acquisitiondate 已保留，正式版應篩 acquisitiondate ≤ 2024-12-31（本文三個最近公園皆為 19 世紀取得，不受影響）。typecategory 含 Triangle/Plaza、Garden、Mall 等非「公園」類型，篩選規則須事先寫死，否則「最近公園」在市中心多半是小廣場。

驗證指令：

```bash
python3 -c "
import json
d=json.load(open('parks/nyc_parks_properties.geojson')); print(len(d['features']))  # 2061
print([f['properties']['signname'] for f in d['features'] if f['properties']['gispropnum']=='M010'])
s=json.load(open('parks/nyc_planimetric_shoreline.geojson')); print(len(s['features']))  # 413"
sha256sum parks/nyc_parks_properties.geojson parks/nyc_planimetric_shoreline.geojson  # f5ae37d3f1d7 / 69e1ac8ea47e
```

## 4. NYPD 治安（nypd/）— 半徑計數

原始檔：`nypd/nypd_2023.csv`（2023 年投訴，553,468 列，四欄 cmplnt_fr_dt/law_cat_cd/latitude/longitude）。

500 m 內示例 raw rows（原文照貼，附實算距離）：

```
2023-01-08T00:00:00.000,MISDEMEANOR,40.771859,-73.957598   （180.5 m）
2023-01-13T00:00:00.000,FELONY,40.770592,-73.958524        （173.1 m）
2023-01-14T00:00:00.000,MISDEMEANOR,40.770072,-73.954344   （495.5 m）
```

對應過程：逐列 haversine 距離 ≤ 半徑計數，排除空白/0 座標 13 列。特徵值示例：250 m 內共 **235** 件（FELONY 124、MISDEMEANOR 81、VIOLATION 30）；500 m 內共 **1,549** 件（FELONY 473、MISDEMEANOR 949、VIOLATION 127）。換算密度：500 m 圓面積 0.785 km²，約 1,972 件/km²/年。

注意：這是「投訴密度」，同時反映人口/商業密度與報案傾向（confound），解讀不可標籤化街區；市中心高密度區計數天然高，模型學到的可能是密度而非治安。只用 2023 年（刊登年前一年），不用 2024 年投訴，避免同年事件與刊登價互相影響的時間問題。

驗證指令：

```bash
wc -l nypd/nypd_2023.csv        # 553469（含表頭）
head -n 3 nypd/nypd_2023.csv
sha256sum nypd/nypd_2023.csv    # 34355e760f8c
```

## 5. 餐廳（restaurants/）— CAMIS 去重後半徑計數

原始檔：`restaurants/dohmh_restaurant_inspections_le2023.csv`（檢查紀錄列 43,418 列，inspection_date ≤ 2023-12-31；distinct camis 13,581）。

最近餐廳 raw row（原文照貼）：

```
"40379662","MEZZALUNA","Manhattan","10021","Italian","2023-06-23T00:00:00.000",
"40.771283054919","-73.959466777028","1044020","1014290002","MN31","013400","108"
```

距離 66.8 m。次近 JG MELON（camis 40367241，American，zipcode 10021）74.8 m；NEW TANG'S GARDEN（50131223，Chinese，10021）90.5 m。

對應口徑（示範，須事先寫死）：排除 inspection_date 為 1900-01-01 占位列（4,148 列）與 latitude 空白/0 者，再以 camis 去重、每家取最新一列檢查，得 9,167 家。特徵值示例：250 m 內 **15** 家、cuisine 種類 10 種；500 m 內 **72** 家、cuisine 23 種（密度約 91.7 家/km²）。

注意：(1) 列是檢查紀錄不是餐廳，不去重會把常被檢查的店重複計；(2) survivorship——資料集只含現行 active 且近三年有檢查者，2023 年存在但之後歇業的店缺席，密度被低估；(3) zipcode 欄位在此族是餐廳自己的 ZIP，後文 zillow 的 ZIP 判定借它作旁證，但不能直接當 listing 的 ZIP。

驗證指令：

```bash
grep '40379662' restaurants/dohmh_restaurant_inspections_le2023.csv
wc -l restaurants/dohmh_restaurant_inspections_le2023.csv   # 43419（含表頭）
sha256sum restaurants/dohmh_restaurant_inspections_le2023.csv  # 7ea2e5f9c0a3
```

## 6. 就業密度（employment/）— block GEOID join xwalk 座標後半徑加總

原始檔：`employment/ny_wac_S000_JT00_2021.csv.gz`（LODES8 WAC 2021 主版，NY 州 104,520 列，五 county 24,721 列）＋ `employment/ny_xwalk.csv.gz`（block 座標 crosswalk，五 county 37,984 列）。

最近 block 的 WAC raw row（原文照貼前段）：

```
w_geocode=360610128001003, C000=154, CA01=25, CA02=80, CA03=49,
CE01=25, CE02=31, CE03=98, ..., createdate=20231016
```

xwalk 對應列關鍵欄位：`tabblk2020=360610128001003, cty=36061, trct=36061012800, zcta=10021, blklatdd=40.7717183, blklondd=-73.9602135`。注意 trct=36061012800 與 §1 ACS point-in-polygon 命中的 GEOID 完全一致，兩族互相印證。block 座標距 listing 42.2 m；次近 block 360610128001002（C000=180）56.2 m，第三 360610128001001（C000=32）114.6 m。

特徵值示例（block 座標半徑內 C000 加總）：500 m 內 60 個 block、總就業 **18,719** 人，其中高薪級距 CE03 合計 12,418（佔 66.3%）；1000 m 內 193 個 block、總就業 **77,472** 人、CE03 合計 54,831。

注意：座標是 census block 代表點而非每家公司位置，500 m 加總對 block 邊界效應敏感但量級穩健；C000 是工作地就業數（WAC），不是居民人口。2022 版（伺服器 Last-Modified 2024-10-03，可能晚於快照）只作敏感度。

驗證指令：

```bash
zgrep '^360610128001003' employment/ny_wac_S000_JT00_2021.csv.gz | cut -c1-120
zgrep '^360610128001003' employment/ny_xwalk.csv.gz | cut -c1-200
sha256sum employment/ny_wac_S000_JT00_2021.csv.gz employment/ny_xwalk.csv.gz  # c0c1ae60f7a3 / c542fc2af8a8
```

## 7. Zillow ZORI（zillow/）— ZIP 對應（邊界檔缺失，條件式示例）

原始檔：`zillow/zori_zip_nyc_counties.csv`（NYC 五 county 子集，155 個 ZIP，寬表月份欄 2015-01 至 2026-10）；全國原檔 `Zip_zori_uc_sfrcondomfr_sm_month.csv`（8,355 列）。

**缺口先講**：目標資料沒有 ZIP 欄位，external/ 內也沒有 ZIP/ZCTA 邊界 polygon 檔，所以目前無法像 ACS 那樣以 point-in-polygon 權威判定 listing 的 ZIP。現有旁證三條，指向同一 ZIP：(1) 最近 LODES block 的 zcta=10021（42.2 m，§6）；(2) 最近 3 家餐廳 zipcode 皆 10021（§5）；(3) 500 m 內 72 家餐廳 zipcode 眾數為 10021（45 家，其次 10075 有 22 家、10028 有 5 家）——顯示此點靠近 ZIP 邊界，旁證法在邊界附近會錯。正式版須補下載 ZCTA 邊界檔做 point-in-polygon，或明文採用「最近 block 的 zcta」為定義並接受其誤差；在此之前以下數值是「若 ZIP=10021」的條件式示例。

ZIP=10021 的 raw row 關鍵欄位（原文照貼）：

```
RegionID=61635, RegionName=10021, RegionType=zip, City=New York,
CountyName=New York County,
2022-12-31=3374.282380457803, 2023-06-30=3547.2803506245336,
2023-12-31=3444.282545339427
```

特徵值示例（只用 ≤2023-12 月份）：`zori_2023_12=3444.28`（美元/月，smoothed 租金指數）、`zori_yoy=3444.28/3374.28-1=+2.07%`。2024-12-31 欄值 3622.55 在原始檔中存在但**禁用**（快照後月份）。鄰近 ZIP 對照：10075 的 2023-12 值 3453.76、10028 為 3222.70——邊界錯判一個 ZIP，誤差可達約 220 美元（6%）。

注意：現行下載版的 2023 值經事後修訂，不等於 2024 時點可見值（vintage 噪音）；2023-12 欄在 155 個 NYC ZIP 中僅 115 個非空，缺值處理須事先定。授權要求標示「Data Provided by Zillow Group」。

驗證指令：

```bash
python3 -c "
import csv
r=[x for x in csv.DictReader(open('zillow/zori_zip_nyc_counties.csv')) if x['RegionName']=='10021'][0]
print(r['RegionID'], r['2022-12-31'], r['2023-12-31'])"
wc -l zillow/zori_zip_nyc_counties.csv   # 156（含表頭）
sha256sum zillow/zori_zip_nyc_counties.csv  # d68b3afdd970
```

## 8. 公車與渡輪（bus_ferry/）— 站點距離與 distinct 計數

原始檔：`bus_ferry/mta_bus_stops_2023-12-31_slice.csv`（2023-12-31 有效切片，24,980 列 route-stop 列，distinct stop_id 15,083、route_id 350）；`bus_ferry/nyc_ferry_gtfs.zip`（現行版 GTFS，stops.txt 50 站）。

最近公車站 raw rows（同一 stop 三條路線各一列，原文照貼關鍵欄位）：

```
valid_from=2023-11-10, valid_to=2024-01-06, bundle=2023Sep,
route_id=M101 / M102 / M103（各一列）, stop_id=402691,
stop_name=3 AV/E 75 ST, is_cbd=false, latitude=40.771857, longitude=-73.959001
```

距離 **62.4 m**。特徵值示例：`bus_nearest_stop_m=62.4`；250 m 內 route-stop 列 17 列、distinct stop_id 6 個、distinct route 5 條 {M101,M102,M103,M72,M98}；500 m 內 70 列、distinct stop 33 個、route 13 條。列數是 route×stop 展開，不可直接當站數，必須 distinct。

渡輪最近站 raw row（stops.txt 原文）：`113,"2319872","East 90th St",40.777475,-73.942172,1`，距離 **1,606.4 m**；次近 Roosevelt Island（stop_id=25）1,780.2 m。**vintage 警告**：此 GTFS feed_info 為 feed_start_date=20261127、feed_version=20261203，是 2026 年底狀態而非 2024 版；渡輪網絡變化慢，但 2024 後新站會混入。此族渡輪部分建議只作敏感度或先擱置，公車部分（2023-12-31 切片）可用。

驗證指令：

```bash
grep '402691' bus_ferry/mta_bus_stops_2023-12-31_slice.csv | head -n 3
wc -l bus_ferry/mta_bus_stops_2023-12-31_slice.csv   # 24981（含表頭）
unzip -p bus_ferry/nyc_ferry_gtfs.zip stops.txt | grep '^113,'
unzip -p bus_ferry/nyc_ferry_gtfs.zip feed_info.txt
sha256sum bus_ferry/mta_bus_stops_2023-12-31_slice.csv bus_ferry/nyc_ferry_gtfs.zip  # 3fbb92093a7c / b0cd76e59bfe
```

## 9. 歷史地標（landmarks/）— 密度計數（列是逐棟建築）

原始檔：`landmarks/lpc_designated_calendared_buildings_sites.csv`（現行版全集 39,395 列；篩 status=DESIGNATED 且 desdate ≤ 2023-12-31 後 38,791 列）。

最近列關鍵欄位（原文照貼）：

```
bin_number=1043148, bbl=1014100026, lp_number=LP-02373,
lm_name=Upper East Side Historic District Extension,
pluto_addr=163 EAST 75 STREET, lm_type=Historic District,
hist_distr=Yes, Upper East Side Extension, status=DESIGNATED,
desdate=2010-03-23T00:00:00.000, latitude=40.772239793, longitude=-73.9598627233
```

距離 **44.9 m**；次近兩列同屬 LP-02373（176 EAST 75 STREET，53.8 m；157 EAST 75 STREET，59.3 m）——同一 historic district 內逐棟一列。特徵值示例（篩後口徑）：250 m 內 **110** 列（Historic District 列 94、其他類型 16），涉及 hist_distr {Upper East Side, Upper East Side Extension}；500 m 內 **522** 列（HD 列 487、其他 35），另加 Park Avenue。

注意：列數 ≈「受保護建築棟數密度」，不是地標個數；同一 lp_number 可有上千列。正式版應分開算 HD 列密度與 Individual Landmark 數，或用「是否落在 HD 內」的距離版（最近 HD 列距離），不要把兩者混加。150 m 偏移下不用 district 內/外二元判定，用密度/距離。

驗證指令：

```bash
grep '1014100026' landmarks/lpc_designated_calendared_buildings_sites.csv
wc -l landmarks/lpc_designated_calendared_buildings_sites.csv   # 39399（欄位內含換行，列數以 SOURCE.md 的 39,395 為準）
sha256sum landmarks/lpc_designated_calendared_buildings_sites.csv  # 41650ba74d7d
```

## 10. DOF 交易價（dof_sales/）— 目前無法對應到 row（缺 PLUTO 座標）

原始檔：`dof_sales/{2021,2022,2023}_{borough}.xlsx` 共 15 檔、268,928 列（表頭在第 7 列）。**此族目前無法完成 listing→raw row 對應**，原因：DOF 列沒有座標欄位，只有 BOROUGH+BLOCK+LOT（可組 BBL）、ADDRESS、ZIP CODE、NEIGHBORHOOD。要把交易列放到地圖上算半徑聚合，必須有 PLUTO 座標表（BBL→latitude/longitude），而 PLUTO 依使用者決定尚未下載（見 MANIFEST）。缺的就是這一張 join 表；補上後流程是：DOF 列組 BBL → PLUTO 查座標 → 與其他族相同的半徑聚合（500 m/1 km 中位數，150 m 偏移下不做單一 lot 配對）。

在缺表情況下能示範的只有 ZIP/NEIGHBORHOOD 層級的粗對應（且 listing 的 ZIP 本身尚待 §7 邊界檔確認）。以 ZIP=10021 為條件，2023_manhattan.xlsx 中該 ZIP 有 819 列，NEIGHBORHOOD 全為 `UPPER EAST SIDE (59-79)`（DOF 自己的街區體系，與目標資料 neighbourhood 名稱不完全對齊）。示例 raw rows（關鍵欄位原文）：

```
BOROUGH=1, NEIGHBORHOOD=UPPER EAST SIDE (59-79), BLOCK=1386, LOT=10,
ADDRESS=9 EAST 71ST STREET, ZIP CODE=10021, YEAR BUILT=1910,
SALE PRICE=65603057, SALE DATE=2023-06-22     （BBL=1013860010）
BOROUGH=1, BLOCK=1389, LOT=29, ADDRESS=45 E 74TH ST, ZIP CODE=10021,
SALE PRICE=0, SALE DATE=2023-01-11            （$0 名義交易，須排除）
```

粗聚合示範（僅說明量級，不是可用特徵）：ZIP 10021、SALE PRICE>10,000 的中位數 2021 年 $1,100,000（867/1,034 列）、2022 年 $1,235,000（932/1,111 列）、2023 年 $1,200,000（624/819 列）。$0/名義交易佔比高（2023 年 195/819 列被 >10,000 門檻排除），building class 篩選與異常價處理規則須事先寫死，否則中位數不可比。

驗證指令（系統 python3 有 openpyxl，專案 venv 沒有）：

```bash
python3 -c "
import openpyxl
wb=openpyxl.load_workbook('dof_sales/2023_manhattan.xlsx',read_only=True,data_only=True)
rows=list(wb.active.iter_rows(values_only=True))
print(rows[6])                                   # 表頭在第 7 列
print(sum(1 for r in rows[7:] if any(v is not None for v in r)))  # 17009"
sha256sum dof_sales/2023_manhattan.xlsx          # fba9da2ebf2f
```

## 11. 分類原因：split、聚合範圍、vintage、洩漏邊界

### 11.1 train/valid/test 為什麼照原 split

原 split 由 split_ids.csv 固定（train 14,531 / valid 3,111 / test 3,111 / 排除 5），是整個專題的比較基準：所有既有結果（G20-06、Optuna 最佳組等）都在同一 valid 上評估。外部特徵是 listing 座標與外部表的確定性函數，不看 y，因此對三個 split 用同一函數逐列計算即可，不需要、也不可以重切——重切會讓新結果與舊結果不可比，且等於重新洗牌 test、破壞封存。正確流程：特徵函數在 train 上開發與驗證（5 折 OOF），凍結後原封不動套到 valid 跑一次，通過才在最終凍結時碰 test。

### 11.2 聚合為什麼只用 train 算、再套 valid/test

要分兩種聚合：

- **外部表自身的聚合**（NYPD 500 m 計數、就業加總、ACS tract 值）：只用到外部列與 listing 座標，不含任何 listing 的 price，對每個 listing 獨立計算，與 split 無關，三個 split 同法計算不構成洩漏。
- **由 listing 資料估計的聚合/參數**（neighbourhood 平均價、target encoding、缺值填補中位數、標準化參數、ZIP 眾數對照表等）：這些量一旦用 valid/test 的列（尤其 price）估計，就把評估集資訊漏進特徵，valid/test 分數會虛高且不可比。因此一律只用 train 估計、凍結後套到 valid/test。本文 §7 用餐廳 zipcode 眾數旁證 ZIP，屬於外部表聚合；但若改用「train listing 的 neighbourhood→ZIP 對照」就屬第二種，須 train-only。

同理，半徑/門檻/篩選規則的選擇若看了 valid 結果，就是 adaptive selection，須揭露並計入多重比較；原則是先在 train OOF 上選、凍結後才跑 valid。

### 11.3 每族 vintage 為什麼選這個年份

判準是 point-in-time：2024 年刊登快照時點「已經公開可得」的資訊才算事前資訊；資料期間在 2024 以前但發布日在快照之後的，同樣不合格，只能作敏感度對照。分「2024 同年」與「其他年份」兩類記錄：

| 族 | 選用 vintage | 類別 | 理由 |
|---|---|---|---|
| acs | 2018–2022 五年期（2023-12 發布） | 其他年份 | 快照前已公開；2019–2023 版 2024-12-12 才發布，在快照後，只作敏感度 |
| subway | 出入口 2024 版 | 2024 同年 | 同年靜態快照，車站位置年內幾乎不變；車站清單為現行版，只取 CBD/ADA 屬性並註明 |
| parks | 現行版 + acquisitiondate 篩 ≤2024 | 其他年份（現行版） | 無 2024 靜態版；用取得日期回篩存在性，水岸變化極慢 |
| nypd | 2023 全年 | 其他年份 | 刊登年前一年，避免同年事件與價格互為因果的時間糾纏 |
| restaurants | inspection_date ≤2023-12-31 | 其他年份 | 同上；代價是 survivorship 低估，須揭露 |
| employment | LODES 2021（2023-11-01 上架） | 其他年份 | 快照前可得；2022 版 2024-10-03 上架，可能晚於快照，只作敏感度 |
| zillow | 只用 ≤2023-12 月份欄 | 其他年份 | 原始檔含 2024 後月份必須禁用該段；另有事後修訂噪音 |
| bus_ferry | 公車 2023-12-31 有效切片；渡輪現行版 | 其他年份／現行版 | 公車用 valid 區間回切到快照前（資料集本身 2024-12-20 才發布，屬回溯資料）；渡輪 2026 feed 風險最高，建議敏感度或擱置 |
| landmarks | desdate ≤2023-12-31 且 DESIGNATED | 其他年份 | 原始檔是現行全集，必須以指定日期回篩，排除 CALENDARED |
| dof_sales | 2021–2023 交易 | 其他年份 | 2023 年檔 2024 年中才發布，嚴格 point-in-time 應只用 2021–2022、2023 作敏感度 |

### 11.4 洩漏邊界：三種用法

1. **id/座標配對非價格欄位——合法**。以 id 或座標把外部列配到 listing，取用事前存在的屬性（車站距離、tract 租金、歷史快照中的房型/狀態等），是正常特徵工程。本十族皆非 Airbnb 原生，沒有 id 配對，只有座標/地理鍵配對。
2. **價格本身——禁用**。同一房源同期價格（或其直接衍生，如同快照其他來源的同房源價、含 valid/test 價格的街區均價）當特徵，等於把答案寫進題目。外部市場價格（ACS 租金、ZORI、DOF 交易價）不是目標本身、是事前市場資訊，可用，但必須守 vintage（§11.3）且聚合範圍不含目標資料的 price。
3. **聚合範圍——看聚合的輸入**。輸入只有外部列的聚合（半徑計數、tract 查表）不受 split 限制；輸入含 listing 資料的聚合（target encoding、填補值、對照表）只准用 train 估計（§11.2）。判斷口訣：把 valid/test 整批換掉，特徵值會不會變？會變就是漏了。

## 12. 示例 listing 特徵值總表與結論

| 族 | 對應方式 | 示例特徵值 | 狀態 |
|---|---|---|---|
| acs | point-in-polygon → GEOID 36061012800 | 租金 2694、收入 205685、租屋比例 0.277 | 可用 |
| subway | 入口 haversine 距離 | 最近入口 181.6 m、500 m 內 Complex 2 個/路線 2 條 | 可用 |
| parks | polygon/線最短距離 | 最近公園 257.1 m、Central Park 586.4 m、水岸 972.1 m | 可用（篩 acquisitiondate） |
| nypd | 2023 投訴半徑計數 | 250 m 235 件、500 m 1,549 件 | 可用 |
| restaurants | camis 去重後半徑計數 | 250 m 15 家、500 m 72 家、cuisine 23 種 | 可用（揭露 survivorship） |
| employment | block join xwalk 後加總 | 500 m 就業 18,719、CE03 佔 66.3% | 可用 |
| zillow | ZIP 查表 | 若 ZIP=10021：ZORI 2023-12 = 3444.28、YoY +2.07% | **缺 ZIP 邊界檔**，判定待補 |
| bus_ferry | 站點距離/distinct 計數 | 最近公車站 62.4 m、500 m 路線 13 條；渡輪 1,606.4 m | 公車可用；渡輪現行版，敏感度 |
| landmarks | 篩 desdate 後密度 | 250 m 110 列、500 m 522 列（多為 HD 逐棟） | 可用（分開 HD/個別） |
| dof_sales | BBL→座標（缺 PLUTO） | 無法對應；ZIP 粗聚合中位數僅示範量級 | **缺 PLUTO 座標表**，暫不可用 |

結論：十族中八族已能從 raw row 一路算到特徵值且可複核；zillow 卡在 ZIP 邊界檔、dof_sales 卡在 PLUTO 座標表，兩者都是「缺一張 join 表」而非資料本身不可用。補表之前，這兩族不應以旁證/粗聚合冒充正式特徵進 OOF 比較，以免把對應誤差誤讀為特徵無效。
