# Airbnb 替代來源下載紀錄（2026-12-13）

原則：免費、免申請、免登入直接下載；要錢／要申請／需登入者不取。完整評估見 ../../AIRBNB_ALT_SOURCES.md。

## 已保留檔案

### AB_US_2023_NYC_extract.csv（首選）
- 來源頁：https://huggingface.co/datasets/almador2002/us-airbnb-eda-2023
- 原始下載：https://huggingface.co/datasets/almador2002/us-airbnb-eda-2023/resolve/main/AB_US_2023.csv
- 上游：Kaggle U.S. Airbnb Open Data https://www.kaggle.com/datasets/kritikseth/us-airbnb-open-data （2023-04-14 重編；Kaggle 本身需登入/API key，故用 HF 鏡像免登入取得）
- 全檔：232,147 列 × 18 欄，38 MB，SHA-256 `7dc646ef5119aefe5e15c1cebdd40d5d734f7ffac0456ff64f724fc754b97887`（下載後只保留 NYC 子集，全檔已刪以省空間）
- NYC 子集：42,931 列（city=New York City），7.0 MB，SHA-256 `9f39e8fb662103ff05bccf34b0a90d48aa22615c21b504b5a22946d6e6edc12a`
- 欄位：id, name, host_id, host_name, neighbourhood_group, neighbourhood, latitude, longitude, room_type, price, minimum_nights, number_of_reviews, last_review, reviews_per_month, calculated_host_listings_count, availability_365, number_of_reviews_ltm, city
- vintage：NYC last_review 最大 2023-03-06，即約 2023 年初快照，早於 homework（2024-01 前後），歷史價格可作 lag 特徵、無同年洩漏
- id 配對（只查 train，未碰 valid/test）：train 14,531 筆中 11,371 筆（78.2%）在此檔有同 id
- 授權：HF 鏡像未標授權；上游為 Inside Airbnb summary 資料（CC BY 4.0），引用時標 Inside Airbnb

### AB_NYC_2019_hf_gradio.csv
- 來源頁：https://huggingface.co/datasets/gradio/NYC-Airbnb-Open-Data
- 原始下載：https://huggingface.co/datasets/gradio/NYC-Airbnb-Open-Data/resolve/main/AB_NYC_2019.csv
- 上游：Kaggle New York City Airbnb Open Data https://www.kaggle.com/datasets/dgomonov/new-york-city-airbnb-open-data?ref=datatodeploy.com （2019 快照，last_review 最大 2019-07-08；Kaggle 需登入，故用 HF 鏡像）
- 48,895 列 × 16 欄（同上但無 number_of_reviews_ltm、city），6.8 MB
- SHA-256 `e420db40ff10fcb40efc1b5b1648ee0b18a48f4e4537155cecc59fe95d18783a`
- id 配對（只查 train）：3,991 / 14,531（27.5%）
- 授權：HF card 標 afl-3.0；上游 Inside Airbnb CC BY 4.0，另有來源稱 Kaggle 版 CC0。引用標 Inside Airbnb 較穩妥

## 已下載但刪除（洩漏風險，勿再取用做特徵）
### hf_097adi_datasets.csv — 已刪除
- 來源：https://huggingface.co/datasets/097adi/Airbnb （datasets.csv，20,770 列 × 22 欄，欄位與 homework 完全相同）
- SHA-256（刪除前）`1e7572c3c0cab52738d37377fc2223c636f7dbeb5bd45f84103070bfff2f1bad`
- 判定為 homework 同一快照（約 2024-01）的變形副本：train 可配對 8,934 筆中 8,915 筆 price 完全相同（99.8%）；8,050 筆 id 被科學記號截斷。內含 valid/test 同期價格，用之即洩漏，故刪除、不保留。

## 未下載（僅記錄，見 AIRBNB_ALT_SOURCES.md）
- Inside Airbnb 公開版：https://insideairbnb.com/get-the-data/ 最新 NYC 2026-09-14，archived 僅近 12 個月（約 2025-09 起），CC BY 4.0，免登入；但晚於 homework 兩年多，做特徵屬未來資訊（lookahead），未下載。
- GitHub oggyluky11/Data listings_1.csv（2019-09-13 detailed，約 50k 列、含 amenities）：84 MB 超過 50 MB 上限，未下載。
- Kaggle 各版：需登入/API key，不直接下載（已用 HF/GitHub 鏡像替代）。
- data.world：未找到 NYC Airbnb 公開資料集。
- NYC OSE Local Law 18 註冊資料、AirROI、Doorstep：見報告排除理由。

## GitHub 上傳分片（2026-12-13）

connector 實際 HTTP body 上限約 5 MiB（文件寫 16 MiB，實測 6.26 MB 批回 413），本族超過約 4.2 MB 的檔案切為 `_part1`、`_part2`… 分片上傳：CSV 每份重複表頭、列數合計與原檔相同，合併方式同 nypd/SOURCE.md（head 取表頭 + 逐份 tail -n +2）；GeoJSON 每份為合法 FeatureCollection、features 合計與原檔相同。原檔大小與 SHA-256 見上表。
