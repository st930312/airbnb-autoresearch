# Review Response 最終交付（NYC Airbnb 專案，2026-12-13）

範圍：彙整三路稽核與先前 subagent 結論，逐項回應 reviewer findings 1–13。
本文件**未重跑訓練、未碰 test 標籤、未改 main**。所有數字皆引自既有產物與
稽核文件；未實測者明標「尚未驗證」。資料：train 14,531 / valid 3,111 /
test 3,111 / excluded 5；雙目標 validation 整體 MAE 與 P90–P99 高價 MAE
（門檻 125/306/999），最佳同時報 RMSE/R²。test 未開封。

## P0 結論（最前，先講清楚）

**結論 (a)：E2 實際輸入不同，「與 G20-06 重複 pipeline」結論錯誤，撤回。**
（證據：`E2_PIPELINE_AUDIT.md`）

- 三者 `operations/features` 清單逐字相同（12 項，含
  `drop_raw_minimum_nights`），但 exploration 完整 Genome 另含
  `family/mode/variant/use_features`，在 operations **之外** append 一整塊
  監督式（用 train 價格）特徵：**G20-06 維度 27；E2-G03-12
  （family=market, variant=3）31，含 market 4 欄；E2-G02-10
  （family=hybrid, variant=3）40，含 market 4 欄＋階層式監督編碼 9 欄。**
  market variant 3 第 1/4 欄完全重複（log1p weighted 兩次），有效新資訊
  3 欄＋1 複本。
- **anchor 重現證明非路徑差異**：同一 exploration worker 內
  `E3-anchor-G20-06`（family=anchor，同 12 operations）精確重現 G20-06
  56.8973 / 172.2006、RMSE 143.5483；`E3-repeat-1`（與 E2-G03-12 完整
  Genome 相同）prediction_hash 與 E2-G03-12 完全一致（`522b8a4d…`）。
  故 E2-G03-12 的 56.6492 / 173.2636 與 E2-G02-10 的
  56.6835 / 170.8938，差異就是額外監督區塊，不是 exploration vs t4
  路徑噪音。固定設定下兩者整體比 G20-06 低 0.21–0.25、RMSE 低
  1.7–1.9、R² 高約 0.014，E2-G02-10 高價還低 1.31；但配對 bootstrap
  整體差 −0.25、95% CI [−0.92, +0.40] 跨 0——小幅、方向有利、未證明，
  不是突破。
- **Optuna 排除 E2 不成立**：`OPTUNA_100_REPORT.md` 以
  「feature-identical to G20-06, tuning them would duplicate」排除
  E2-G03-12/E2-G02-10，依據錯誤；十組調參名單因此沒有任何一組含監督式
  市場/編碼特徵，G20-06 調參最佳（55.1391/166.3241）不能代表 E2 候選
  調參後表現。
- **root cause**：兩套 Genome schema 不相容（t4/inner-loop 只有
  `{branch, features}`，exploration 是
  `{family, mode, variant, operations, use_features, fold}`），跨系統
  去重只對齊共同子集，把 family/variant 丟掉；正式 registry 甚至明文
  拒絕監督式 operator，該區塊在 registry 語彙裡沒有名字；exploration
  自身的 `genome_key()` 其實包含完整 Genome，去重時沒用它。
- **pipeline identity 定義（今後去重/快取/調參名單準則）**：兩候選同一
  pipeline 當且僅當全部相等——(1) 資料 hash/split/列序；(2) adapter/
  schema 欄集順序、投影、categorical 索引、缺失處理；(3) operations
  有序清單＋operator 程式碼 hash/參數/fit 範圍；(4) 監督區塊
  family/variant 展開參數/use_features/OOF 折定義/overlap 排除/額外欄
  名序型態；(5) target representation 與 ref 定義；(6) CatBoost 完整
  effective config＋cat_features＋套件版本；(7) worker 模組與程式碼
  hash。任一不同即不同候選。實作建議：擴充 `genome_key()` 為跨系統
  identity，每候選保存最終 feature schema 與 matrix hash（exploration
  未保存 matrix 本體/欄名，是證據鏈最弱一環，結論靠程式碼＋eda 筆數＋
  anchor 精確重現三方印證）。
- **Base 名單保留四組，不覆蓋既有成果**：主 base G20-06+H1 t22
  （54.5529/168.1832）、G20-02 t52（54.7354/166.2293）、G19-02 t80
  （55.0190/166.0922，RMSE 138.00/R² 0.5021）、G20-06+H1 t82
  （55.3723/164.8119，Pareto 高價端）。E2 錯誤去重後**重新評估建議**：
  E2 候選（market / hybrid）納入後續 train OOF / inner loop 評估，
  **不**直接取代四組 base、**不**重跑 100 trials。最小補實驗方案：
  先把 `derive()/feature_state()` 移植進 worker 並擴充候選 schema
  （保留 OOF＋overlap exclusion，順手修或明文保留 market 重複欄），
  再以 train 5 折 grouped OOF 對 G20-06+H1 base 做配對比較
  （base、+market、+hybrid、+H1 疊加各一跑，配對 bootstrap），通過
  預設門檻才進 Optuna 調參名單。成本：單 fit wall +27%（market）/
  +52%（hybrid）。此補實驗尚未批准、未執行。

## 逐項回應 1–13

每項依序：reviewer finding／是否同意／既有證據／root cause／已修正／
未解決／是否需新增實驗／對既有結論影響。

### 1.（P0）E2-G03-12/E2-G02-10 與 G20-06 是否同一 pipeline、去重是否成立
- 同意：完全同意 reviewer 質疑；原去重結論錯誤，撤回（見 P0 段）。
- 證據：`E2_PIPELINE_AUDIT.md` 完整差異表、anchor 精確重現、
  E3-repeat-1 hash 一致、eda 筆數（4/13 欄）、worker.json config 全等。
- Root cause：跨 schema 比對只比 operations，family/variant 被丟掉；
  監督區塊不在 registry 語彙。
- 已修正：稽核文件定案結論 (a) 與 pipeline identity 定義；
  `ABLATION_TOP.md`、`OPTUNA_100_REPORT.md`、`STAGE_CONCLUSION` 中
  「identical / 差異來自 pipeline 路徑 / feature-identical」措辭以本文件
  與稽核為準更正（原文保留可追溯，修訂註記已加於各檔檔首/檔末）。
- 未解決：exploration 未保存 feature matrix/欄名；t4_worker 尚不能執行
  E2 候選（需移植 derive/feature_state）。
- 新增實驗：需，最小方案見 P0 段（OOF 配對先行，不直接 100 trials）。
- 影響：Optuna 十組名單缺監督式族此一事實須揭露；既有十組數字本身
  不變；「E2 不可引為特徵有效證據」改為「改善來自 market 區塊、配對
  CI 跨 0、尚未證明」。

### 2. Optuna trial 計數口徑（1000 是否為完成數、timeout/不合法/zombie/cache）
- 同意：同意須分項揭露，不能只報「1000 次」。
- 證據：`OPTUNA_TRIAL_COUNTS.md`——總列 **1035**、COMPLETE **882**、
  timeout PRUNED **118**（計費、無分數）、不合法 **17**（全在 G19-09
  trial 9–52，不計）、zombie FAIL **18**（不計、皆有 rerun 標記，
  17 次原參數逐字相同、1 次 effective 相同）、counted valid **1000**
  =882+118。RMSE-loss COMPLETE **660**、MAE-loss **190**、6 維舊
  trial 32。cache hit **無紀錄**，不能宣稱 =0。
- Root cause：計費規則（timeout 計入 100）與完成數混報；搜尋空間中途
  擴充（6→9→10 維→條件式）未在總數旁揭露。
- 已修正：分項統計表與計費/完成差異說明已產出；timeout 區為系統性截斷
  （大 iterations/depth），非隨機缺失，已明標。
- 未解決：cache hit 無紀錄無法補證；timeout 截斷對最佳值偏差量未量化。
- 新增實驗：不需為計數重跑；未來跑法須記錄 cache 與 timeout 參數分布。
- 影響：最佳值是從 882 個完成分數挑出；「1000 counted valid」引用時
  須註明口徑。

### 3. MAE-loss「不適合、不用再試」結論過強（best-of-N 不對等）
- 同意：同意降級限定。
- 證據：每組 MAE-loss 完成僅 17–23 次 vs RMSE-loss 59–72 次，loss 由
  TPE 自行抽、非平衡設計，MAE timeout 率較高（38/228）。
- Root cause：把搜尋條件下的 best-of-N 結果寫成 loss 本質結論。
- 已修正：`OPTUNA_100_REPORT.md`、`STAGE_CONCLUSION` 已加修訂註記，
  限定為本次條件；未做同預算同參數 loss 對照。
- 未解決：MAE loss 在專門調參/不同 iterations 上限下是否適合，未驗證。
- 新增實驗：若要再主張，須同預算對照；目前不建議優先投入。
- 影響：MAE-loss 另排不混比維持；「之後不用再試」撤回為條件式結論。

### 4. Warm start 與搜尋空間中途擴充使十組不可同條件比較；缺 B2 對照
- 同意：同意。
- 證據：前四組續跑舊 study（含 8 次 6 維舊 trial、無 warm seed）；後六組
  每組 5 個 validation 選出的 warm seed 計入 100（G20-06+H1 種子在
  trial 22–26 且全域最佳 t22 本身即種子，源自 G19-09 t124）。
  十組全為 B2+agent 特徵，**缺 B2 本身同擴大空間、同 100 counted、
  同 warm start 對照**（B2 只有固定參數 58.7430/180.1518）。
- Root cause：完整性規則與加速決策（續跑、種子）優先於同條件設計，
  揭露不足以拆分貢獻。
- 已修正：`OPTUNA_TRIAL_COUNTS.md` 明列前四/後六差異與缺 B2；
  「進步 1.39」（55.9466→54.5529）不得拆分調參/特徵貢獻，已註明。
- 未解決：B2 同條件對照未實測；adaptive overfitting 未除。
- 新增實驗：需 B2 對照才可宣稱特徵組在同等預算下贏多少；是否跑待批准。
- 影響：54.5529 是 validation 挑出最佳，不是已確認泛化分數。

### 5. 消融「proven effective」措辭過強與內部矛盾
- 同意：同意降為「較強證據」分級。
- 證據：`ABLATION_TOP.md` P1 修訂段——原文「No P90–P99 CI excludes
  zero」與 stay_tier 高價 Δ +1.825 [+0.103,+3.712] 矛盾；「All five」
  實列 4 個。分級：較強證據 4 個（stay_tier、numeric_bedrooms 僅調參
  父代、recent_date 僅調參父代、H1 僅 Private room 子群）；方向一致
  證據不足 7 個；無明確改善 4 個（含 recent_established 拿掉 −0.075
  只能說該父代/參數下無明確改善，不能宣稱普遍有害）。
- Root cause：單一父代、單一超參數下區間不跨 0 被寫成普遍證明。
- 已修正：檔首修訂註記、就地更正矛盾句、分級表與最小核心差異表。
- 未解決：t22 參數下 LOO、train OOF LOO、兩兩交互作用未實測。
- 新增實驗：若要升級證據，須跨父代/OOF 複現；目前不宣稱。
- 影響：LOO 數據本身不變；結論強度降級。

### 6. H1/H2 證據呈現缺口與 H2「已殺掉」過強
- 同意：同意。
- 證據：H1 OOF 整體 −0.53（70.8287→70.2961）、Private room −1.31
  （61.1887→59.8816）；validation H1-only −0.18（56.8973→56.7125）
  為未配對點比較，配對區間跨 0 證據來自消融 LOO +0.185
  [−0.169,+0.509]。OOF 配對區間 [0.36,0.71] 與「5 折皆改善」出現在
  STAGE_CONCLUSION，`H1_H2_OOF_REPORT.md` 本身未記載、無法由該檔產物
  驗證，引用須註明來源。H2 standalone OOF −0.09 未達門檻，但 H1+H2
  OOF −0.62 為四組最佳、Optuna t61/t64 在 Pareto 前緣。
- Root cause：跨文件引用未標來源；standalone 判定被擴大為全面淘汰。
- 已修正：H1_H2 檔首/檔末修訂段——H2 standalone 暫停、H1+H2 保留
  Pareto 候選；STAGE「已殺掉」以修訂註記為準。
- 未解決：OOF 逐折/配對區間產物未保存（fold manifest 缺，見第 12 項）。
- 新增實驗：不需為 H1 重跑；H2 交互作用未實測，不宣稱普遍無效。
- 影響：H1 維持「真實但小的 Private room 特徵、非突破」；H2 由淘汰
  改為保留候選。

### 7. 最小核心「unproven ballast / jointly worth」超出對照支持範圍
- 同意：同意降級。
- 證據：minimal core 8 固定參數 57.2637/174.5151、借用調參參數
  56.2520/173.9983，皆未優於完整組（G19-09 55.9466、G20-06+H1
  56.7125）；但 core 未自行調參、未逐步移除，整組差異不能量化為互補
  貢獻。注意 common core 8 與 minimal core 8 是不同集合。
- Root cause：把整組移除變差歸因於每個被移除特徵的聯合價值。
- 已修正：結論改為「目前測試的最小核心配置未優於完整配置，暫保留
  完整組；互補貢獻需更嚴格對照」，差異表已附。
- 未解決：core 自行調參/分批移除未做。
- 新增實驗：僅在要主張精簡時才需；目前保留完整組，不優先。
- 影響：不採 minimal core 的決策維持，理由強度降級。

### 8. Base 穩定度混用五種概念（近鄰/跨組複現/穩定）
- 同意：同意逐一區分。
- 證據：`BASE_STABILITY_CHECK.md` P1 修訂段——score density 已驗證
  （t22 同組近鄰 7、t52 只有自己，定義為分數相近非參數鄰近）；
  hyperparameter sensitivity 未驗證；cross-feature-set transferability
  部分驗證但 t22 參數是 warm seed 植入後六組，部分源自建構非獨立收斂，
  只能支持「移植不崩」；seed stability 未驗證（單一種子）；
  OOS generalization 未驗證（同一 validation 事後分析）。
- Root cause：分數密度被讀成參數穩定與泛化。
- 已修正：五概念分表、主 base 依據改述為務實挑選理由（分數密度高、
  含 OOF 支持 H1、移植不崩）；t52 孤立僅為分數密度低，不等於泛化差。
- 未解決：參數擾動、多 seed、OOS 皆未做。
- 新增實驗：若要宣稱穩定，須擾動/多 seed；目前四組 base 並列對照
  （t22/t52/t80/t82）正是為避免單點依賴。
- 影響：主 base t22 選擇維持，證據表述降級；t52/t80/t82 保留對照。

### 9. 外部資料 point-in-time / vintage 分類（發布日晚於快照者）
- 同意：同意嚴格分類，主實驗只用 A 類。
- 證據：快照推斷約 **2024-01-05/06**（train last_review 最大
  2024-01-05、2024 年僅 425 筆落在 1/1–1/5 截斷形狀、LL18 欄位體系；
  不確定性 ±數日~兩週，見 `ARTIFACT_INVENTORY.md` §10）。
  `EXTERNAL_DATA_PROTOCOL.md` 逐族 A/B/C：ACS 主版 2018–2022 為 A、
  2019–2023（2024-12-12 發布）為 B；Subway A−、Landmarks A−、
  Employment 2021 A/2022 B；Parks as-built B（篩 ≤2024-12-31 含基準日
  後公園，改篩 ≤2024-01-05 重建可升 A−）；NYPD/Restaurants/Bus/Zillow
  為 B（回溯完整版/survivorship/發布日晚/事後修訂+ZIP 近似）；Ferry
  2026 vintage B− 擱置；DOF 現況 C（缺 PLUTO，全缺值佔位）；alt2023/
  alt2019 時點 A 但 target proxy 高風險、單獨成族。
- Root cause：早期調研以觀察期間為準，未把發布/修訂 vintage 納入判準。
- 已修正：protocol 定基準日與 A/B/C 規則、B 類只作敏感度、優先序明標
  非有效性排名；Inside Airbnb 詳細版免費路徑評估（archived 要申請排除、
  公開近 12 個月未來資訊不用、amenities 無免費+時點合格來源）。
- 未解決：Parks 重篩、DOF 補 PLUTO、ZCTA 邊界、subway 發布日未證實。
- 新增實驗：外部 OOF 尚未批准；開跑前須凍結 snapshot hash 與定義。
- 影響：外部特徵連結表 38 欄中可用 36 欄的解讀受類別約束，不得以 B 類
  為主證據。

### 10. 外部實驗設計（篩選規則、多重比較、base 條件、validation 一次）
- 同意：同意事先定死規則。
- 證據：`EXTERNAL_EXPERIMENT_DESIGN.md`——主 base t22 先 train grouped
  OOF 單家族測試，通過者再套 t52/t80/t82；同 split/同 evaluator/凍結
  超參數不重調；約 11 族多重比較須全報含陰性；進 validation 預設規則
  六條（主效應區間不跨 0、量級 ≥0.10、至少 4/5 折 ≤0、子群不崩、
  A 類資格、跨 base 穩健）；通過後凍結只跑一次 validation，方向相反
  記未確認不追加。
- Root cause：若無預設規則，逐族挑選會把 validation 變第二搜尋集。
- 已修正：設計文件與開跑前檢查清單（fold manifest 凍結、Parks/DOF
  決策、每族假設與填補事先寫定、串行前景分段排程）已產出；**只寫
  設計，未啟動實驗，OOF 未獲批准**。
- 未解決：fold manifest 尚未產出；t22 無逐筆 validation 預測，配對須
  以 model.cbm 推論重建並以 prediction_hash 驗證（屬推論非訓練）。
- 新增實驗：需批准後才跑；本文件不啟動。
- 影響：外部結果與純內部特徵分開報告、不混比，維持。

### 11. Test 隔離與 sandbox 依賴；main 上既有 CSV 與建議衝突
- 同意：同意三層區分與不依賴 sandbox 的流程方案；main CSV 處置待
  使用者決定，本文件不刪除不更動。
- 三層區分：(i) **技術隔離**——原 protocol `unshare -Urn bwrap --proc
  /proc` 在本 VM 被 seccomp 擋住（驗證三次），使用者 2026-12-11 同意
  無沙箱跑，隔離沒有執行，valid_y/test 在硬碟上讀得到（worker 只讀
  train 與 valid_X、hash 皆對上），故結果只能稱無沙箱重現，不能稱
  符合 protocol 的沙箱重現；(ii) **流程隔離**——test 未用於挑選/
  評估、外部特徵 test 只產特徵未碰標籤、同快照副本刪除，此層有紀錄
  支持；(iii) **保管隔離**——目前無獨立保管角色，同一環境持有完整
  資料，防不了刻意查看，須誠實揭露。
- 不依賴 sandbox 方案（`EXTERNAL_EXPERIMENT_DESIGN.md` §6）：獨立可信
  保管角色持有 test_y 與完整原始資料、搜尋環境不存放 test_y 且腳本
  不開啟該路徑、test_X 亦不進搜尋環境；保留既有 split（split_ids
  hash `be7967f1…bf09e` 凍結、不重切）；最終配置凍結記錄 hash 後由
  保管角色執行一次 test，逐筆預測不回流，結果不如預期不重跑改配置；
  稽核軌跡記錄每次執行；明示此方案防流程誤用與適應性挑選、防不了
  持有者刻意查看。
- **Main 衝突註明**：GitHub main 已有使用者先前明確同意上傳的完整 CSV
  （含 test，理由 homework、最後要跑測試集），與 reviewer「CSV 不上
  公開 GitHub」建議衝突，**待使用者決定**是否移除；本交付不改 main、
  不刪 CSV，新文件只進 experiments 分支且不含 test 標籤/大型模型/
  原始資料。
- 未解決：保管角色尚未建立；prepared 內 test_y 與 main CSV 處置未定。
- 新增實驗：test 只在最終凍結、使用者批准後由保管角色執行一次。
- 影響：既有結論效度標籤維持「validation only、無沙箱、test 未開封」。

### 12. 可重現產物完整性（遺失清單、環境未凍結）
- 同意：同意如實盤點、不宣稱已補齊。
- 證據：`ARTIFACT_INVENTORY.md`——prepared 約 8.68 GB、model.cbm 998、
  metrics 997、predictions 30、study.sqlite 20。遺失/缺口：Optuna 兩輪
  +paired 無逐筆 validation 預測（只有 hash 與彙總，可由 model.cbm
  推論重建但未執行）；OOF fold manifest 不存在（fold 定義僅在 copy
  程式碼 partition()，可重算未凍結）；E1–E3 與 B0 無 model.cbm；
  optuna100_best.json 不在 prepared（在 stage 分支）；user_attrs
  effective_params 未入最佳彙總（分散在 trial metrics）；
  G10-09/trial-88 與 G20-06+H1+H2/trial-30 有 model 無 metrics；
  numpy/scipy/pandas 未 pin、prepared 無 lock、無 OS/CPU 紀錄、copy
  修改未 commit。
- Root cause：產物保存以彙總 metrics 為主，逐筆預測/fold/環境未列入
  必要產物。
- 已修正：盤點表、hash、保存位置建議（程式/設定進 experiments 分支；
  study/summary/OOF/manifest 與 Pareto model 上 Drive；全部 trial
  model 本地冷存；CSV/test 不上公開 GitHub）已產出；本交付將 Optuna
  十組 study.sqlite+summary.json 打包與 Pareto 四模型上 Drive 持久化。
- 未解決：上列遺失未補齊（不重跑補齊）；環境凍結待後續。
- 新增實驗：不需；未來每跑必存逐筆預測與 fold manifest（設計 §2）。
- 影響：重現主張限於已保存產物可驗證範圍。

### 13. Adaptive overfitting、Q16 目標與結論總強度
- 同意：同意總降級表述。
- 證據：validation 被 Optuna 100×10（882 完成分數挑最佳、種子亦由
  validation 選）反覆使用；最佳 54.5529/168.1832、Pareto 前緣 7 點；
  Q16 目標 41.12 仍差 13.43，調參基本榨乾；單一特徵 LOO 最多約
  0.5 MAE，無一關閉差距；高價偏差系統性低估（G20-06 −145.74）。
- Root cause：搜尋與挑選共用同一 validation，點估計被讀成泛化改善。
- 已修正：各報告修訂註記統一「validation 挑選、非已確認泛化、須配對
  bootstrap 與凍結後 test」；突破標準明定（配對區間不跨 0、OOF 與
  validation 皆成立、整體降幅約 1–2），H1/E2 皆未達。
- 未解決：test 未開封前泛化未知；B2 對照、E2 OOF、外部 OOF 皆未跑。
- 新增實驗：依序最小補實驗——E2 OOF 配對、B2 同條件對照（若批准）、
  外部 A 類 OOF；最後凍結一次 validation、保管角色一次 test。
- 影響：階段結論數字保留，宣稱強度全面降為條件式/未證明。

## 未解決清單（彙總）

1. E2 移植與 OOF 配對補實驗未批准未執行；exploration matrix 未保存。
2. B2 同條件 100-trial 對照未實測；cache hit 無紀錄；timeout 截斷偏差未量化。
3. MAE-loss 同預算對照、base 參數擾動/多 seed/OOS、t22 下 LOO 未做。
4. OOF fold manifest、Optuna 逐筆預測、E1–E3/B0 model、環境 pin 未補齊。
5. Parks ≤2024-01-05 重篩、DOF 補 PLUTO、ZCTA 邊界未決/未做。
6. 外部 OOF 未批准開跑；fold manifest 待產出凍結。
7. Test 保管角色未建立；main 上既有 CSV（含 test）與 reviewer 建議衝突，
   **待使用者決定**；prepared 內 test_y 處置未定。
8. ACS 主版 vintage 為助理預設（2018–2022），使用者未明示拍板。

---

# 附錄：先前 subagent 結論彙整

每項：摘要＋出處檔案＋維持/修正/降級＋對應 review 編號。

## A1. 無沙箱重現
- 摘要：配對消融 G19-02 57.1379/173.6231、G20-06 56.8973/172.2006
  hash 皆對上，差 −0.2406 CI [−0.538,+0.046]；原 Optuna 80/80 最佳
  G19-09 t7 55.9466/171.9660；E1–E3 111 次完成（診斷 15、E1 36、
  E2 55、E3 5；E2-G05-10/11/12 因重開未跑、最佳在第 3 代不受影響），
  最佳 E2-G03-12 56.6492/173.2636、高價最佳 E1-target-1
  86.6134/165.1049；Q16 41.12 未達差 15.53。偏差：無沙箱（使用者
  同意）、Optuna 改串行、探索中斷續跑。
- 出處：`REPRODUCTION_REPORT_NOSANDBOX.md`。判定：**維持**（數字與
  偏差揭露），E2 解讀依 P0 **修正**。對應：1、11、13。

## A2. H1–H5 假設（直接閱讀 train）
- 摘要：只讀四窗口約 280/14,531 行，計數多為目測估計，train 約
  60–70 萬 token 超出 context；LLM 預訓練可能看過公開資料（使用者所指
  leak），假設須 OOF+固定 evaluator 驗證。H1 name 解析共用/私人浴室、
  H2 大型長租業者、H3 minimum_nights=30×房型、H4 休眠房源、
  H5 beds/bedrooms 密度（最弱、可能與 extra_beds 重複）。
- 出處：`TRAIN_ANALYSIS_HYPOTHESES.md`。判定：**維持**為未驗證假設
  （H1/H2 已測見 A3，H3–H5 未測）。對應：6。

## A3. H1/H2 OOF 與 validation
- 摘要：見第 6 項數字；H1 小幅方向對、非突破；H2 standalone 未達門檻。
- 出處：`H1_H2_OOF_REPORT.md`（含 P1 修訂段）。判定：H1 **維持**、
  H2 **修正**（standalone 暫停、H1+H2 保留 Pareto）、證據呈現
  **降級**註明來源。對應：5、6。

## A4. 消融與最小核心
- 摘要：25 次 LOO、兩父代；較強證據 4 特徵各最多約 0.5 MAE；
  recent_established 拿掉反而變好；G19-09 贏 G20-06 主因調參；
  minimal core 未優於完整組、保留完整組。頂尖組共用核心特徵高度重疊，
  交配/消融本為 formal search 一部分，宜先 OOF 再 validation。
- 出處：`ABLATION_TOP.md`（含 P1 修訂段）。判定：數據 **維持**、
  措辭 **降級**、E2 列 **修正**。對應：1、5、7。

## A5. Optuna 100×10
- 摘要：十組各 100 counted valid；最佳表（整體/高價/RMSE/R²）t22
  54.5529/168.1832/139.39/0.4919 全域最佳，t61、t52、t124、G20-01
  t3、G19-02 t70（RMSE/R² 最好）、G20-06 t64、G20-03 t35、G20-04 t0、
  G10-09 t34 依序；MAE-loss 每組較差（條件限定）；Pareto 前緣 7 點；
  完整性規則（中斷原參數重跑、不合法不計補滿）執行；前景分段跑完。
- 出處：`OPTUNA_100_REPORT.md`、`OPTUNA_TRIAL_COUNTS.md`。判定：數字
  **維持**、計數/MAE/warm start/B2 缺口 **降級**揭露、E2 排除
  **修正**。對應：1、2、3、4、13。

## A6. Base 穩定度
- 摘要：t22 近鄰 7、top-10 中位數 54.82/168.70；t52 孤立、top-10
  55.13/169.01、depth 10 一次；建議主 base t22、t52 參照，後擴為
  四組 t22/t52/t80/t82 並列。
- 出處：`BASE_STABILITY_CHECK.md`（含 P1 修訂段）。判定：選擇
  **維持**、穩定概念 **降級**區分。對應：8。

## A7. 外部調研（四族→十族→新族）
- 摘要：首批四族 ACS/地鐵/公園水岸/NYPD（PLUTO 可選），座標偏移約
  150m 只選不敏感者；擴大搜尋十族下載本地約 136–149MB 上 Drive
  external-data（ACS 雙 vintage、地鐵、公園水岸、NYPD 2023、餐廳、
  LODES、ZORI、公車渡輪、地標、DOF 待 PLUTO）；新族評估 Airbnb 原生
  優先、NYC only、2024 同年/其他年份分列、三種用法洩漏框架（id 非價格
  合法、同期價格禁用、聚合只用 train 或其他年份）。
- 出處：`EXTERNAL_DATA_SOURCES.md`、`EXTERNAL_DATA_SOURCES_V2.md`、
  `EXTERNAL_NEW_FAMILIES.md`。判定：調研 **維持**、vintage 分類依
  protocol **修正/降級**（B 類敏感度）。對應：9、10。

## A8. Raw row mapping
- 摘要：以 train 示例 listing（Upper East Side）逐族示範 raw row→鍵/
  公式→特徵值實算與驗證指令，含 ACS GEOID 查表、地鐵入口距離、公園
  polygon 距離、NYPD 半徑計數、餐廳 CAMIS 去重等；定義為示範口徑，
  入模前須寫死。
- 出處：`EXTERNAL_RAW_ROW_MAPPING.md`。判定：**維持**（查核範例），
  正式定義以 protocol/design 凍結為準。對應：9、10、12。

## A9. 特徵連結
- 摘要：三表以 id 為鍵（train 14,531/valid 3,111/test 3,111，test 只
  產特徵未碰標籤），共 **38 欄、DOF 2 欄全缺值佔位、實際可用 36 欄**；
  ACS tract 命中 99.99%，alt2023 train 配對 78.3%、alt2019 約 27.5%，
  Zillow 缺約 12%，ferry 2026 vintage 只作敏感度；示例列與 mapping
  手算一致。
- 出處：`external_features/FEATURE_LINKAGE_REPORT.md`。判定：**維持**，
  解讀受 A/B/C 分類約束。對應：9、10。

## A10. 階段結論
- 摘要：重現、H1/H2、消融、Optuna 十組最佳、Pareto、外部多 base
  計畫、檔案位置的階段彙總；Q16 差 13.43。
- 出處：`STAGE_CONCLUSION_2026-12-13.md`（已加 P1 修訂註記）。判定：
  數字 **維持**、五處措辭 **降級/修正**以註記與本文件為準。對應：
  3、4、5、6、7、13。

## A11. 替代來源（Airbnb 原生免費路徑）
- 摘要：要錢/申請來源不要（使用者劃線）：Inside Airbnb archived
  2023/2024 放棄不申請、公開近 12 個月未來資訊未下載；免費首選
  AB_US_2023（42,931 列、train 配對 78.2%、約 2023-03 快照）作事前
  lag 特徵，次選 AB_NYC_2019（48,895 列、27.5%）；**2024 同快照副本**
  （HF 097adi，含 valid/test 同期價格、train 配對 price 99.8% 相同）
  判定洩漏已刪除、絕不可用；獨立免費 2024 來源沒找到；LL18 僅約
  3 千筆且版本在 2024 後、官方公開只有城市層級彙總。
- 出處：`AIRBNB_ALT_SOURCES.md`、`external/airbnb_alt/SOURCE.md`。
  判定：**維持**；alt 歷史價為 target proxy 單獨成族（protocol
  **修正**解讀）。對應：9、11。

## A12. 稽核與設計文件（本輪新增）
- 摘要：E2 pipeline 稽核定案 (a)；Optuna 分項計數閉合
  1035=1000+35；產物盤點與遺失清單、採集時間約 2024-01-05/06；
  外部 protocol A/B/C 與實驗設計預設規則、test 隔離方案。
- 出處：`E2_PIPELINE_AUDIT.md`、`OPTUNA_TRIAL_COUNTS.md`、
  `ARTIFACT_INVENTORY.md`、`EXTERNAL_DATA_PROTOCOL.md`、
  `EXTERNAL_EXPERIMENT_DESIGN.md`。判定：**維持**為本回應證據基礎。
  對應：1、2、4、9、10、11、12。

## 補充說明（2026-12-13 23:19 使用者方向調整）

本節為使用者在 review 回應完成後的研究方向補充，**不改動上文逐項結論**，
僅記錄後續外部資料實驗計畫的調整，已同步修訂
EXTERNAL_EXPERIMENT_DESIGN.md（依八步流程重寫）與
EXTERNAL_DATA_PROTOCOL.md（新增 §5 歷史價格分離原則）。

- **定位**：外部資料研究為 Feature Expansion，不改變預測任務；
  維持原始筆數、共同 split、target、雙目標評估，外部資料以
  listing ID/經緯度/合法 join key 連結增加欄位。
- **流程八步**：1 連結/時間效度/缺失/偏移驗證；2 全部新增特徵完整
  EDA（Pearson、Spearman、MI、分組統計、與原始特徵關係）；
  3 凍結 base 與超參數各家族單獨 OOF；4 全部合格特徵 Full Feature
  Baseline；5 單一 vs 多家族增量比較；6 依 EDA/殘差/結果規劃新一輪
  Outer Loop；7 Agent 自行設計交互特徵/數學公式/前處理/特徵選擇；
  8 新 Pareto Top Pipelines 後再 Inner Loop 調參。
- **E2 補入**：原被錯誤排除的 E2 Market 與 Encoding 特徵補入候選範圍，
  保留 fold-safe OOF 建構（對應上文 P0 第 1–2 項修正的後續處置）。
- **歷史價格分離**：2023/2019 歷史房價先作一般輸入特徵概念，
  不建獨立價格變動模型；但主要研究階段先不用同一房源歷史價格
  （入模排除 `alt2023_hist_price_log`、`alt2019_hist_price_log`，
  非價格歷史八欄亦移至延伸階段），優先 ACS、交通、就業、地標等
  環境特徵；完成 EDA、Outer Loop、Inner Loop 後，延伸階段分別比較
  加入非價格歷史資訊與加入歷史價格的效益，歷史價格實驗額外報告
  matched/unmatched 子群與 feature importance，不得將歷史價格改善
  全歸因一般特徵工程或 AutoResearch。
- **選擇性方向**：Relative Target、Residual Prediction、Ensemble
  待一般 Feature Expansion 成果後再決定。
- 維持 split、target、雙目標評估與 test 隔離；禁止 test 模型選擇；
  歷史成果保留。本補充不啟動任何訓練。
