請你查核一個 NYC Airbnb 2024 價格預測專題的「外部特徵連結」作法是否合理。不要跑模型、不要開 test 標籤評估，只查核連結方法與產出，逐項給「通過／不通過／有疑慮」與理由，最後給整體結論與修正建議。

背景：目標資料 20,758 筆，split 固定 train 14,531／valid 3,111／test 3,111。外部資料十族（ACS、地鐵、公園水岸、NYPD、餐廳、就業、Zillow ZORI、公車渡輪、地標、DOF 交易）加兩個 Airbnb 歷史快照替代來源（2023、2019，id 配對）。Airbnb 公開座標可能偏移約 150m。連結產出三份特徵 CSV（以 id 為鍵），尚未入模。

檔案位置：
- GitHub repo：st930312/airbnb-autoresearch，main 分支看 README（結論與 branch 指路）、data/（CSV 資料）、docs/EXTERNAL_RAW_ROW_MAPPING.md（raw row 對應）；experiments/stage-2026-12-13 分支看程式與最佳參數。特徵 CSV 與連結報告在 main 的 external_features/（若尚未上傳，見下方 Drive 與本地路徑）。
- Google Drive：Airbnb AutoResearch 資料夾，含 FEATURE_LINKAGE_REPORT.md、EXTERNAL_RAW_ROW_MAPPING.md、external-data/（十族原始檔與 SOURCE.md、MANIFEST.md）。
- 本地（若你有存取）：~/workspace/airbnb-autoresearch-prepared/external_features/（三份 CSV、build_external_features.py、FEATURE_LINKAGE_REPORT.md、PROMPT_FOR_REVIEWER.md），外部原始檔在 ../external/，定義文件 ../EXTERNAL_RAW_ROW_MAPPING.md。

請逐項查核：
1. 洩漏：特徵是否用到目標價格或 valid/test 標籤？聚合是否混入 valid/test 資訊？歷史快照價格用法是否合理（存續偏誤、配對旗標）？
2. 年份 point-in-time：每族 vintage 在 2024 listings 快照時點是否已公開可得？2024 同年資料（地鐵出入口）是否可接受？渡輪 2026 vintage、ZORI 事後修訂、ACS 2018–2022 主版選擇是否恰當？
3. 聚合範圍與定義一致性：半徑、去重、篩選（餐廳 camis 去重、公園 acquisitiondate、地標 desdate、NYPD 分類）是否與 SOURCE.md／mapping 文件一致？自創定義（acs_rent_dw500 權重、CBD 點、zillow 以最近 block zcta 定義 ZIP）是否可接受、誤差多大？
4. 座標偏移：150m 偏移下哪些特徵穩健、哪些敏感？tract point-in-polygon 邊界誤配、ZIP 邊界誤判的影響評估是否充分？
5. 覆蓋率與缺值：三 split 列數與 id 對齊、缺值率分布是否合理？DOF 全缺值佔位、zillow 約 12% 缺值、alt 配對率（2023 約 78%、2019 約 27%）的處理是否恰當？
6. 可複核性：抽查示例列 id=1000041661179181846 的特徵值與 mapping 文件手算是否一致；hash 與列數是否對得上；重跑 build_external_features.py 是否得到相同結果。
7. 入模前建議：哪些特徵應先進 train OOF、哪些應擱置或只作敏感度、缺值填補與 top-code 處理應如何只用 train 估計。

輸出格式：逐項結論表（項目／判定／理由／證據位置），最後整體是否合理與優先修正清單。
