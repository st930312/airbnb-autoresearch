# Airbnb NYC 免費免申請替代來源調查（2026-12-13）

背景：NYC Airbnb 2024 價格預測，train 14,531 / valid 3,111 / test 3,111。Inside Airbnb archived（2023/2024）要申請可能付費，使用者明確排除要錢／要申請者。本調查只找免費、免申請、免登入可直接下載者；Kaggle 本身需登入/API key，標記不可直接下載，改找其公開鏡像。id 配對只查 train，未碰 valid/test。

## 結論先講

1. **最有價值：AB_US_2023 的 NYC 子集（約 2023-03 快照）已下載**，42,931 列，train id 配對率 78.2%。這是 homework（約 2024-01 快照）前約 10 個月的同源 summary 資料，歷史 price 可合法作 lag 特徵（同房源前期價格、價格變化、存活年數等），或做 neighbourhood×room_type 歷史聚合。這是免申請路線下最接近「2023 版 Inside Airbnb」的替代品。
2. **次選：AB_NYC_2019 已下載**，48,895 列，train 配對率 27.5%。年代較遠，lag 價格訊號較弱，但可作街區歷史聚合與長存活房源標記。
3. **警告：HF 上有 homework 同一快照的副本（097adi/Airbnb）**，欄位一字不差、train 配對 price 99.8% 相同，內含 valid/test 同期價格。已下載驗證後刪除，**絕不可用**（見下）。
4. Inside Airbnb 公開版最新為 2026-09-14、archived 僅近 12 個月，雖免費免登入、欄位最全（含 amenities 的 detailed 版），但晚於 homework 兩年多，任何欄位做特徵都是未來資訊（lookahead），不建議用於本專題；僅在「不計時間效度、純探索」時才考慮，且須明確標示。
5. 其餘 Kaggle 版多為 2019 同一資料的轉載、或 id/price 被竄改的合成版（arianazmoudeh），或需登入；data.world 無 NYC Airbnb 資料集；付費／申請制（AirROI 部分、Doorstep、Inside archived）依指示排除。

## 來源總表

| # | 來源 | URL | vintage | 列×欄 | id 配對 | price/amenities/host | 授權 | 下載方式 | 洩漏風險 | 判定 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | HF almador2002/us-airbnb-eda-2023（AB_US_2023） | https://huggingface.co/datasets/almador2002/us-airbnb-eda-2023 | 約 2023-03（2023-04-14 重編） | 全檔 232,147×18；NYC 42,931 | 有，train 78.2% | price 有；amenities 無；host_id/name 有 | 鏡像未標；上游 Inside Airbnb CC BY 4.0 | 免登入直接下載 ✅ 已下載 NYC 子集 | 低：早於 homework，歷史價格合法 | **採用（首選）** |
| 2 | Kaggle U.S. Airbnb Open Data（kritikseth） | https://www.kaggle.com/datasets/kritikseth/us-airbnb-open-data | 同上 2023 | 同上 | 同上 | 同上 | Kaggle 頁面為準 | 需登入/API key ❌ | 低 | 不直接下載，用 #1 鏡像 |
| 3 | HF gradio/NYC-Airbnb-Open-Data（AB_NYC_2019） | https://huggingface.co/datasets/gradio/NYC-Airbnb-Open-Data | 2019-07 | 48,895×16 | 有，train 27.5% | price 有；amenities 無；host 有 | HF 標 afl-3.0；上游 CC BY 4.0 | 免登入 ✅ 已下載 | 低：歷史資料 | **採用（次選）** |
| 4 | Kaggle New York City Airbnb Open Data（dgomonov） | https://www.kaggle.com/datasets/dgomonov/new-york-city-airbnb-open-data?ref=datatodeploy.com | 2019 | 48,895×16，7.08 MB | 有 | 同上 | 有來源稱 CC0 | 需登入/API key ❌ | 低 | 不直接下載，用 #3 鏡像 |
| 5 | GitHub heymegzz/E_G18_NYCAirbnbAnalysis 內 AB_NYC_2019.csv | https://github.com/heymegzz/e_g18_nycairbnbanalysis/blob/HEAD/README.md | 2019 | 48,895×16 | 有 | 同上 | repo 未明示資料授權 | 免登入 raw ✅（未下載，與 #3 重複） | 低 | 備用鏡像 |
| 6 | HF 097adi/Airbnb | https://huggingface.co/datasets/097adi/Airbnb | 約 2024-01（與 homework 同快照） | 20,770×22 | 部分（8,050 筆 id 科學記號截斷） | price 有（同期！）；amenities 無；host 有 | 未標 | 免登入（已下載驗證後**刪除**） | **極高：含 valid/test 同期價格** | **排除，勿用** |
| 7 | Inside Airbnb 公開版 NYC | https://insideairbnb.com/get-the-data/ | 最新 2026-09-14；archived 約 2025-09 起近 12 個月 | summary 約 3 萬列；detailed 約 90 欄 | 有 | price 有；detailed 含 amenities、host_since、superhost 等 | CC BY 4.0 | 免登入 ✅（未下載） | 高（時間面）：晚於 homework，屬未來資訊 | 不用於本專題特徵 |
| 8 | Inside Airbnb archived 2023/2024 | https://insideairbnb.com/get-the-data/ （data request） | 2023/2024 | — | 有 | 全 | 申請制 | 要申請可能付費 ❌ | 同年價格禁用、歷史聚合可用 | 依指示排除 |
| 9 | Kaggle Airbnb Open Data（arianazmoudeh） | https://www.kaggle.com/datasets/arianazmoudeh/airbnbopendata | 名義 2022 前後 | 102,599×26 | **無效**：id/host_id 被改寫（如 id 2539→1001254） | price 被竄改（149→$966）；house_rules、service fee 有；amenities 無 | 未明 | 需登入 ❌；GitHub 鏡像 Alpha38diallo/airbnb-analytics 免登入 | 資料不可信 | 排除（合成/竄改版） |
| 10 | GitHub oggyluky11/Data listings_1.csv | https://raw.githubusercontent.com/oggyluky11/Data/master/listings_1.csv | 2019-09-13 detailed | 約 50k×50+，84 MB | 有 | price 有；**amenities 有**；host 詳細 | repo 未標 | 免登入但 >50 MB，未下載 | 低 | 備選（需 amenities 時再取） |
| 11 | Kaggle Airbnb price（shreedhany，Deloitte 競賽版） | https://www.kaggle.com/code/shreedhany/airbnb-nyc-listings-data-cleaning-eda-pricing/log | 約 2017（6 城市） | 74,111×29，NYC 約 32k | 有（舊 id） | log_price；amenities 有；host_since 等有 | 競賽資料，授權不明 | 需登入 ❌ | 低但年代久、配對率預期低 | 排除（需登入） |
| 12 | Kaggle Airbnb Listings 八城市（samyakrajbayar） | https://www.kaggle.com/datasets/samyakrajbayar/airbnb-listings | 2026-09 快照彙整 | 288,431×76 | 有 | 全 | Inside Airbnb 轉載 | 需登入 ❌ | 未來資訊 | 排除 |
| 13 | data.world | —（搜尋無 NYC Airbnb 公開資料集） | — | — | — | — | — | — | — | 無可用來源 |
| 14 | NYC OSE Local Law 18 註冊資料 | https://www.nyc.gov/site/specialenforcement/registration-law/registration-and-listing-data.page | 2026-11-02 版（歷年版需另找） | 約 3.8k 註冊、3.7k listing 列 | Listing URL/Number 有，但覆蓋僅註冊短租 | 無 price/amenities；有地址、BIN、註冊狀態 | NYC 公開資料 | 免登入 ✅（未下載） | 未來資訊＋覆蓋率低（homework 多為 30+ 晚 exempt） | 排除（價值低） |
| 15 | AirROI NYC / Doorstep Analytics | https://www.airroi.com/data-portal/markets/new-york-united-states | 2026-10 快照 | 9,776 列 | 有 | 全 | CC BY-NC（AirROI）／付費全量（Doorstep） | 部分付費/申請 | 未來資訊 | 依指示排除 |

## 已下載檔案（external/airbnb_alt/，詳見該目錄 SOURCE.md）

- `AB_US_2023_NYC_extract.csv`：42,931 列 × 18 欄，7.0 MB，SHA-256 `9f39e8fb…d6e6edc12a`；train 配對 11,371/14,531（78.2%）
- `AB_NYC_2019_hf_gradio.csv`：48,895 列 × 16 欄，6.8 MB，SHA-256 `e420db40…d18783a`；train 配對 3,991/14,531（27.5%）
- 097adi 副本已刪除（SHA-256 記錄於 SOURCE.md）；AB_US 全檔（38 MB）抽 NYC 後已刪。

## 使用建議（若要做特徵，仍須先 train OOF 驗證）

- **lag 價格特徵（#1）**：2023 price、2024/2023 價格比需注意只能用 train 內計算目標相關統計；配對不到的 21.8% 給缺失指示。注意 2023 快照在 Local Law 18 執法（2023-09）之前，市場組成與 2024 不同（42,931 vs 20,758 列），聚合特徵要留意分布漂移。
- **歷史街區聚合（#1/#3）**：neighbourhood×room_type 的 2023/2019 中位數價格、listing 密度變化（2023→2024 存活率），聚合只用外部歷史檔本身、不混入 valid/test 價格即無洩漏。
- **存活/資歷特徵**：是否出現在 2019/2023、number_of_reviews 增量（2023→2024），屬事前資訊。
- 不要用：#6 同期副本、#7/#12/#14/#15 的 2025–2026 資訊、#9 竄改版。
- 授權標示：引用 Inside Airbnb（CC BY 4.0）為原始來源。
