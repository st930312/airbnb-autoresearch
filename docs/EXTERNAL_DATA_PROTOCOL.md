# External-Data Protocol（EXTERNAL_DATA_PROTOCOL）

日期：2026-12-13。彙整自 `external/*/SOURCE.md`、`external_features/FEATURE_LINKAGE_REPORT.md`、
`EXTERNAL_RAW_ROW_MAPPING.md`、`AIRBNB_ALT_SOURCES.md`。本文件只定 protocol，不啟動實驗。
原始 protocol 第二輪禁止外部資料；外部特徵屬**另開的 external-data protocol**，
結果與純內部特徵分開報告、不混比。

## 0. 基準時點與分類原則

- Airbnb 快照推斷約 **2024-01-05**（證據見 ARTIFACT_INVENTORY.md §10；不確定性 ±數日~兩週）。
  Point-in-time 判準：**觀察期間結束且公開發布日皆 ≤ 2024-01-05** 才算嚴格事前。
- **A 類（嚴格時點，主實驗可用）**：滿足上判準，或幾何/存在性可由日期欄回篩至基準日且
  殘留誤差可量化者（須在報告標明回篩方式）。
- **B 類（回溯敏感度）**：觀察期間在基準日前、但發布/修訂/檔案 vintage 在基準日後；
  或現行版檔案回篩不完全者。只能作敏感度對照，結論不得以 B 類為主證據。
- **C 類（禁用/不可用）**：含同期目標價格、未來資訊、或 join 缺口未補而全缺值者。
- 共通洩漏規則：同房源同期 price 禁用；聚合輸入只含外部列者三 split 同法計算；
  由 listing 資料估計的量（填補、target encoding、對照表）只用 train 估計。
  Airbnb 公開座標偏移約 150 m：500 m 計數與 tract/ZIP 層級較穩健，
  最近距離與邊界判定（tract/ZIP 邊緣）誤差尺度須保留在解讀中。
- 特徵表現況：`external_features/` 三表共 38 欄（DOF 2 欄全缺值，實際可用 36 欄），
  id 為鍵、順序同原 split；test 只產特徵、未碰標籤。

## 1. 逐族 protocol 表

| 族 | source | snapshot / 下載 | observation period | publication / vintage | join key | match / missing（train） | 地理配對誤差 | feature definition（已連結欄） | leakage risk | 類別 |
|---|---|---|---|---|---|---|---|---|---|---|
| ACS | Census ACS 5yr table-based SF + TIGER 2023 tract | 2026-12-13 下載篩選 CSV（2,327 tract） | 主版 2018–2022（60 個月 pooled）；對照 2019–2023 | 主版 2023-12 發布（基準日前）；對照版 **2024-12-12 發布（基準日後）**；TIGER 邊界基準 2023-01-01、2023-11-22 發布 | 座標 point-in-polygon → GEOID | tract 命中 99.99%（20,751/20,753）；欄缺值 rent 1.3%、income 1.3%、home_value 9.4%（含抑制負值轉缺值）、renter_share 0.7% | 150 m 偏移在 tract 邊界可錯判 tract；`acs_rent_dw500` 距離加權緩解 | `acs_median_rent/income/home_value/renter_share`、`acs_rent_dw500`（w=1/(d+100)，本專案定義）；home_value 含 top-code 2,000,001，入模前截尾/旗標 | 低：外部市場統計；對照版發布日晚屬 vintage 洩漏 | 主版 **A**；2019–2023 版 **B** |
| Subway | MTA Entrances/Exits 2024 + Stations 現行版 | 2026-12-13 下載；出入口 2,120 列、車站 496 列 | 出入口 2024 年版（年內靜態）；車站清單現行版 | 出入口檔確切發布日未紀錄（2024 年內，**可能晚於 2024-01-05**）；車站清單 2026 現行版 | 座標距離；Complex/Station ID | 缺值 0%；Entry Allowed=YES 2,072 列計入 | 最近入口距離對 150 m 偏移敏感（中位數 301 m，誤差占比大）；500/1000 m 計數較穩 | `subway_nearest_entrance_m/_log_m`、`subway_complex_500m/1000m`、`subway_routes_500m`、`cbd_distance_m`（Times Square 定義常數） | 低：站點位置年內幾乎不變；車站清單只取屬性不用其存在性 | **A−**（幾何穩定、發布日未證實在基準日前，報告須註明）；車站清單屬性 **B** |
| Parks/水岸 | NYC Parks Properties + Planimetric Shoreline（現行版） | 2026-12-13 下載；公園 2,061 polygon、水岸 413 線 | 現行版全集，以 acquisitiondate 回篩 | 現行版（2026）；已連結版篩 `acquisitiondate ≤2024-12-31`，**含基準日後取得的公園** | polygon/線最短距離 | 缺值 0% | 最近公園距離對偏移敏感（中位數 252 m）；面積計數較穩；typecategory 未篩（mall/plaza 計入） | `park_nearest_ge1acre_m/ge10acre_m`、`park_area_500m_log_acres`、`shoreline_nearest_m` | 低-中：2024 年內新增公園屬事後存在性；水岸變化極慢 | **B**（ as-built）；改篩 ≤2024-01-05 後可升 A−，須重建特徵並記 hash |
| NYPD | NYPD Complaint Data Historic（qgea-i56i） | 2026-12-13 以 SODA 分段下載 553,468 列 | 2023 全年投訴 | Historic 檔為滾動更新現行版，2023 全年資料在 2024-01-05 尚不可能完整公開；含事後修正可能 | 座標 500 m 半徑計數 | 缺值 0%（13 列無效座標已排除） | 500 m 計數對偏移穩健；投訴座標本身精度另計 | `nypd_felony_500m_log1p`、`nypd_misdemeanor_500m_log1p`（violation 未用） | 低：觀察期在基準日前；發布完整性屬回溯。投訴密度含人口/報案 confound，不可標籤化解讀 | **B**（回溯完整版）；若要 A 須改用基準日前可得的滾動版，現無此 snapshot |
| Restaurants | DOHMH Restaurant Inspections（43nn-pn8j） | 2026-12-13 下載，篩 inspection_date ≤2023-12-31，43,418 列 | 檢查紀錄至 2023-12-29（1900 占位列排除） | 現行 active 資料集回篩；**survivorship**：2023 存在但其後歇業、或三年未檢查者缺席 | camis 去重（9,167 家）後座標 500 m 計數 | 缺值 0%（計數型） | 500 m 計數穩健 | `restaurants_500m_log1p` | 中：survivorship 使密度系統性低估且低估程度與街區存續相關；非目標洩漏 | **B** |
| Employment | Census LEHD LODES8 WAC + xwalk | 2026-12-13 下載；2021 主版、2022 敏感度 | 2021 年就業（工作地） | 2021 版 2023-11-01 上架（基準日前）；2022 版 2024-10-03 上架（基準日後）；xwalk 現行版（2020 block 地理穩定） | w_geocode → xwalk block 座標 → 500 m 加總 | 缺值 0% | block 代表點非公司位置，邊界效應存在但量級穩健 | `employment_500m_log1p`（C000 加總） | 低 | 2021 **A**；2022 **B** |
| Zillow ZORI | Zillow Research ZORI ZIP 月指數 | 2026-12-13 下載現行月度版（Last-Modified 2026-11-16）；NYC 子集 155 ZIP | 只用 ≤2023-12 月份欄（2024 後月份禁用） | **事後修訂**：現行版 2023-12 值 ≠ 2024-01 時點可見值（smoothed 指數回修）；2023-12 值本身在 2024-01-05 亦未必已發布 | ZIP 查表；ZIP 以**最近 LODES block 的 zcta 近似**（無 ZCTA 邊界檔） | 缺值 11.7%（yoy 12.5%）；115/155 ZIP 有 2023-12 值 | ZIP 邊界錯判誤差可達約 6%（鄰近 ZIP 例）；150 m 偏移疊加最近-block 近似雙重誤差 | `zori_2023_12`、`zori_yoy`；須標示 Data Provided by Zillow Group | 中：修訂 vintage 噪音 + ZIP 近似；非目標洩漏 | **B**（補 ZCTA 邊界與 vintage 說明後仍為 B，因修訂不可逆） |
| Bus | MTA Bus Stops（2ucp-7wg5） | 2026-12-13 下載 2023-12-31 有效切片 24,980 route-stop 列 | bundle 2023Sep，valid 2023-11-10–2024-01-06 | 資料集 **2024-12-20 才發布**，屬回溯重建的歷史 bundle | distinct stop_id 座標距離/500 m 計數 | 缺值 0% | 最近站距離中位數 91 m，**小於座標偏移尺度**，解讀須謹慎；計數較穩 | `bus_nearest_stop_m`、`bus_stops_500m` | 低-中：valid 區間回切正確，但發布在基準日後近一年 | **B** |
| Ferry | NYC Ferry GTFS static | 2026-12-13 下載現行 feed（50 站） | **feed 2026-11-27–2027-12-31（vintage 2026）** | 2026 版，含 2024 後新增/遷移站 | stop 座標最近距離 | 缺值 0% | 距離中位數 2,906 m，偏移占比小；站網變化為主要誤差 | `ferry_nearest_m_vintage2026`（欄名已標 vintage） | 高（時間面）：未來站網資訊 | **B−/建議擱置**：只作敏感度，主實驗不進；無 2024 前 feed 可替代 |
| Landmarks | LPC Designated/Calendared（ncre-qhxs） | 2026-12-13 下載現行全集 39,395 列 | desdate ≤2023-12-31 且 DESIGNATED（38,791 列） | 現行版回篩；指定狀態可能事後變更（撤銷/修正）未量化 | 座標距離/500 m 計數（不用 district 內外二元） | 缺值 0% | 逐棟建築列（多為 historic district 密度）；最近距離中位數 214 m 對偏移敏感 | `landmark_nearest_m`、`landmarks_500m_log1p` | 低：指定日期回篩乾淨；狀態回溯殘留小 | **A−** |
| DOF sales | NYC DOF Annualized Sales 2021–2023（15 檔，268,928 列） | 2026-12-13 下載 | 2021–2023 逐年交易 | 2023 年檔 2024 年中發布（基準日後）；2021–2022 檔基準日前可得 | **缺口：無座標，BBL→座標需 PLUTO，未下載**；ZIP/NEIGHBORHOOD 粗聚合不冒充正式特徵 | **100% 缺值**（兩欄全 NaN 佔位） | 未連結；補 PLUTO 後 150 m 偏移下只做 500 m/1 km 聚合、不做單 lot 配對 | `dof_median_sale_500m_log`、`dof_sales_500m_log1p`（佔位，未產出） | 補齊後低（外部市場價）；$0/名義交易與 building class 篩選規則須事先定 | **C（現況不可用）**；補 PLUTO 後 2021–2022 版 **A**、含 2023 版 **B** |
| alt2023 | AB_US_2023 NYC 子集（HF 鏡像，上游 Inside Airbnb summary） | 2026-12-13 下載，42,931 列 | 約 2023-03 快照（last_review 最大 2023-03-06），LL18 執法前 | 2023-04-14 重編（基準日前） | **id 配對** | train 配對 78.3%（SOURCE 以 train 查 78.2%）；歷史欄缺值 21.7%、reviews_per_month 26.8% | 無地理誤差（id 精確）；座標欄未用於連結 | `alt2023_matched`、`alt2023_hist_price_log`、`alt2023_hist_reviews`、`alt2023_hist_min_nights`、`alt2023_hist_reviews_per_month` | 中：**target proxy**——同房源歷史價與目標高度相關，只存續房源有值（survivorship/選擇偏誤）；市場組成與 2024 不同（42,931 vs 20,758） | **A（時點）但高 proxy 風險**：主實驗須單獨成族、報告配對/未配對子群，不得與區域族混估效果 |
| alt2019 | AB_NYC_2019（HF 鏡像） | 2026-12-13 下載，48,895 列 | 2019 快照（last_review 最大 2019-07-08） | 2019（基準日前） | id 配對 | train 配對約 27.5%；歷史欄缺值 72.5% | 同上 | `alt2019_*` 五欄同上 | 同 alt2023 且年代更遠、缺值更高 | **A（時點）高 proxy 風險**；優先序低於 alt2023 |

## 2. Inside Airbnb 詳細房源評估（免費路徑）

使用者已決定：要錢/要申請的來源不要。據此評估：

- **archived 2023/2024 詳細版**（含 amenities、bathrooms_text、host_since、superhost、
  review_scores 細項）：須申請、可能付費 → **排除，不申請**。
- **公開近 12 個月版**（2025-09 起，最新 2026-09-14，CC BY 4.0 免登入，detailed 約 90 欄
  含 amenities）：晚於基準日近兩年，任何欄位皆未來資訊 → **不可用於本專題特徵，未下載**。
  即使只取「不變屬性」（amenities/房型）也屬事後量測，房源存續與改裝皆含未來資訊。
- **免費可得且時點合格者**：只有 summary 層級的 AB_US_2023（已連結五欄）與 AB_NYC_2019。
  兩者皆無 amenities、無 host_since/superhost、無 review_scores 細項；
  增量資訊僅歷史 price/reviews/min_nights/reviews_per_month 與 matched 旗標。
- **amenities 等詳細欄位的免費路徑**：調查中唯一免費 detailed 候選為 GitHub
  oggyluky11/Data `listings_1.csv`（2019-09-13 detailed，約 50k 列、含 amenities，
  84 MB 未下載，repo 未標授權）。限制：2019 年代、配對率預期 ≤27.5% 量級、
  授權不明、單一鏡像無上游驗證。結論：**技術上存在免費 detailed 路徑，
  但時點/配對/授權三重限制使其只配作探索性敏感度，不進主實驗**；
  是否下載由使用者另行決定，本 protocol 不預設取得。
- 同快照副本（HF 097adi，含 valid/test 同期價格）已刪除，**絕不可用**。
- 結論：主實驗的 Airbnb 原生資訊上限就是 alt2023/alt2019 summary lag 欄；
  詳細房源屬性（amenities 等）在免費+時點合格條件下**無可用來源**，此為已知限制，須寫入報告。

## 3. 外部優先順序（非有效性排名）

優先序依「區域層級市場訊號 + 時點乾淨度 + 連結完整度」排定，
**不是預測有效性排名**；有效性只能由 OOF 實驗判定（見 EXTERNAL_EXPERIMENT_DESIGN.md）。

1. **ACS（主版）**：區域租金/收入，A 類，連結完整。
2. **Zillow ZORI**：區域租金指數，B 類（修訂+ZIP 近似），缺值 12% 須處理。
3. **DOF**：區域交易價，現況 C（缺 PLUTO）；補齊後優先序同級，補齊前不進實驗。
4. **Subway**：可達性，A−，連結完整。
5. 其餘依序：Employment（A）、Landmarks（A−）、Parks（B，待回篩修正）、
   NYPD（B）、Restaurants（B，survivorship）、Bus（B）、alt2023/alt2019（A 時點但
   target proxy，單獨成族、最後解讀）、Ferry（B−，擱置）。

## 4. Protocol 執行規則

1. 每族進實驗前凍結：source snapshot hash、feature definition、篩選規則、類別（A/B/C）。
   Parks 須先決定是否以 ≤2024-01-05 重篩重建；DOF 須先補 PLUTO 才解除 C。
2. A 類進主實驗；B 類只作敏感度且與 A 類結果分開報告；C 類不進。
   alt2023/alt2019 雖為 A 時點，因 target proxy 單獨報告，不與區域族合併宣稱「外部資料效果」。
3. 任何特徵定義變更（權重、半徑、門檻、top-code 處理）產生新 snapshot hash，
   不得在看過 OOF/validation 結果後回頭改定義而不揭露（adaptive selection 計入多重比較）。
4. 座標偏移 150 m 為所有距離/邊界特徵的共同誤差尺度；最近距離中位數 <300 m 的欄
   （bus、landmark、park、subway）在解讀時必須註明訊噪比限制。
5. 授權標示：Inside Airbnb CC BY 4.0、Zillow「Data Provided by Zillow Group」、
   NYC/NY State Open Data、Census/LEHD 註明來源。

## 5. 歷史價格分離原則與主要/延伸階段資格（2026-12-13 23:19 使用者方向）

外部資料研究定位為 **Feature Expansion**，不改變預測任務：維持原始筆數、
共同 split、target 與雙目標評估，外部資料只以合法 join key 增加欄位。
一般外部特徵與同一房源歷史價格必須區分：歷史價格可能過於強勢、
掩蓋其他特徵工程增量，故分階段資格如下（實驗流程見
EXTERNAL_EXPERIMENT_DESIGN.md 八步）。

- **主要研究階段**：只用外部環境特徵，優先 ACS、交通（地鐵/公車）、
  就業、地標及其他環境族。入模時**排除**同一房源歷史價格欄
  `alt2023_hist_price_log`、`alt2019_hist_price_log`，
  且非價格歷史欄（`alt2023_matched`、`alt2023_hist_reviews`、
  `alt2023_hist_min_nights`、`alt2023_hist_reviews_per_month` 及
  `alt2019_*` 對應四欄）亦不進主要階段，移至延伸階段比較。
  A/B/C 資格不變：A 類主證據、B 類敏感度、C 類（DOF 現況）不進。
- **延伸研究階段**（主要階段 EDA、單族/Full OOF、Outer Loop、
  Inner Loop 完成後）：已取得的 2023/2019 歷史資料保留作獨立延伸，
  分兩步比較增量——(a) 加入非價格歷史資訊（上列八欄），
  (b) 再加入歷史價格（兩欄）。兩步皆須報告 matched/unmatched 子群表現；
  歷史價格步另報 feature importance。存續偏誤須明示：matched 本身含
  存續至 2024 的選擇資訊。
- **歸因規則**：歷史價格帶來的改善不得全部歸因於一般特徵工程或
  AutoResearch；主要階段增量、非價格歷史增量、歷史價格增量分開列帳、
  分別宣稱。歷史價格在概念上為一般 lag 輸入特徵，不另建價格變動模型；
  Relative Target / Residual / Ensemble 為選擇性方向，待 Feature
  Expansion 成果後再決定。
- **E2 區塊資格**：E2 market（市場近鄰價格）與 encoding（階層監督編碼）
  特徵補入候選範圍，保留 fold-safe OOF 建構（監督量只用訓練折計算）。
  其市場近鄰價格由 train 折內房源價格聚合，屬監督式內部特徵、
  非同一房源歷史價格，不受本節歷史價格排除條款限制，
  但須與環境族分開報告增量。
- 禁止 test 模型選擇；歷史成果保留；split/target/評估規則不變。
