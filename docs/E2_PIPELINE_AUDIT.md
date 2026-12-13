# P0 稽核：G20-06 vs E2-G03-12 vs E2-G02-10 是否同一 pipeline

日期：2026-12-13。範圍：只讀稽核，未跑訓練、未碰 test 標籤、未改 main。
證據：copy repo `~/workspace/airbnb-autoresearch-copy/core/`、原始報告
`~/workspace/airbnb-autoresearch/airbnb-exploration-e1-e3.md`、
`~/workspace/airbnb-autoresearch-prepared/runs-nosandbox/exploration/`
（G2/G3/E3.json、run/events.jsonl、run/<id>/worker.json、snapshots manifest）、
`configs/agent_generations/20.json`、`configs/inner_loop.json`、
`runs-nosandbox/optuna-100/G20-06/summary.json`、`ABLATION_TOP.md`、`OPTUNA_100_REPORT.md`。

## 結論：(a) E2 實際輸入不同 —「重複 pipeline」結論錯誤

三者的 `operations`/`features` 清單確實逐字相同（12 項，含
`drop_raw_minimum_nights`），但 exploration 的完整 Genome 還包含
`family`、`mode`、`variant`、`use_features`，而 `family/variant` 在
`operations` **之外**產生一整塊監督式（用到 train 價格）特徵並 append 到
feature matrix 尾端：

- **E2-G03-12**（`family=market, mode=log1p, variant=3`）：多 **4 欄**
  市場近鄰價格特徵 → 實際維度 **31**（G20-06 為 27）。
- **E2-G02-10**（`family=hybrid, mode=log1p, variant=3`）：多 **13 欄**
  （4 欄市場近鄰 + 9 欄階層式監督編碼）→ 實際維度 **40**。

因此 `ABLATION_TOP.md:49-57`「identical to G20-06 / 差異只能來自 pipeline
路徑（exploration worker vs t4_worker matrices/schema handling）」與
`OPTUNA_100_REPORT.md:11`「feature-identical to G20-06, tuning them would
duplicate that study」兩處去重依據**不成立**。原始報告的記載
（`airbnb-exploration-e1-e3.md` 結尾「只加市場近鄰的候選…再加分層價格編碼」）
與實作一致；錯的是後來的去重判斷只比了 `operations`。

最乾淨的反證在同一支 exploration worker 內部：`E3-anchor-G20-06`
（`family=anchor`，同 12 operations）精確重現 G20-06 的
56.8973 / 172.2006、RMSE 143.5483（events.jsonl），證明 exploration 與
t4 兩條路徑在基底 matrix/schema 上**沒有**可造成 0.25 MAE 差的差異；
E2-G03-12 的 56.6492 差異就是那 4 欄市場特徵造成的。
`E3-repeat-1`（與 E2-G03-12 完整 Genome 相同）prediction_hash 與
E2-G03-12 完全一致（`522b8a4d…`），也證明該結果可重現、非路徑噪音。

## 完整差異比較表

| 面向 | G20-06 | E2-G03-12 | E2-G02-10 |
|---|---|---|---|
| 定義來源 | `configs/agent_generations/20.json` 第 6 項（branch B2, parent G19-02）；`configs/inner_loop.json` paired/candidates | `runs-nosandbox/exploration/G3.json`（phase E2, generation 3, action micro, parent E2-G01-08） | `runs-nosandbox/exploration/G2.json`（phase E2, generation 2, action residual, parent E2-G01-11） |
| Genome（完整） | branch=B2 + features 12 項（t4/inner-loop schema 無 family/variant 欄位） | family=**market**, mode=log1p, variant=**3**, use_features=預設 True + operations 12 項 | family=**hybrid**, mode=log1p, variant=**3**, use_features=預設 True + operations 12 項 |
| genome_key（exploration_run.py:29-34） | —（anchor 版 key `253eb692…`） | `dc361a08…` | `394aef67…` |
| operations/features | 12 項：numeric_bedrooms, rating_confidence, agent_borough_stay_share_residual_v1, agent_density_20_v1, agent_extra_beds_v1, agent_property_from_title_v1, agent_review_age_cap_v1, agent_stay_tier_v1, agent_recent_established_v1, agent_reviews_capacity_v1, agent_cell_license_mix_v1, drop_raw_minimum_nights | 與 G20-06 逐字相同、順序相同 | 與 G20-06 逐字相同、順序相同 |
| 執行 worker | `core/t4_worker.py:execute()`（branch+features CLI） | `core/exploration_worker.py:main(spec)` | 同左 |
| 基底 adapter/schema | `baseline.fit_schema/transform`：train 22 欄扣 EXCLUDED 7 欄 = 17 欄，`drop_raw_minimum_nights` 投影掉 minimum_nights → retained 16 欄 + 11 個 operator/extra 欄 = **27 欄** | 同一 `matrices()`（exploration_worker.py:219-232），基底同為 27 欄、欄序相同 | 同左 |
| operations 外的額外特徵 | 無 | **+4 欄** market（見下）append 於尾端（exploration_worker.py:248-257） | **+13 欄** market 4 + encoding 9，append 於尾端 |
| 最終維度（train/valid） | 27 | **31** | **40** |
| 額外欄型態/cat_features | — | 全 float 數值欄，未列入 cat_features（categorical 只含 retained 8 欄 + agent_property_from_title_v1、agent_stay_tier_v1，與 G20-06 相同索引） | 同左，13 欄全 float |
| target representation | log1p(price)（branch B2，t4_worker.py:117） | mode=log1p → `convert(y,'log1p')`；ref 只在 relative_* 模式進 target，本候選 ref **不**改 target（exploration_worker.py:260-261） | 同左 |
| CatBoost 設定 | catboost_fixed.json：iter 1000, depth 6, lr 0.03, l2 5, RMSE, random_strength 1, seed 42, thread_count 2 | worker.json `config` 與 `effective` 與 anchor/G20-06 **逐項相等**（本次稽核比對 config/effective dict 全等） | 同左 |
| 額外特徵的 fit 方式 | — | train：5 折 grouped OOF（`derive()` :189-206，fold 由 fold_group hash %5，fold_hash `5708a64a…`）；valid：全 train fit。同 title+座標+房型+bedrooms/beds/baths 的 group 列被排除於來源（:70-92 overlap exclusion） | 同左；encoding 子區塊再遞迴走一次 overlap exclusion（:114-116） |
| 保存的 feature matrix/hash | t4 路徑保存 `schema`（欄名 tuple）+ model.cbm；exploration anchor 不保存 matrix | **未保存** matrix 本體或其 hash；只保存 `detail.eda`（每額外欄 unique 數與 Pearson，共 4 筆）、fold_hash、prediction、config/effective、manifest（code/input hash）。欄名不存在——額外欄在程式中無名、靠位置 | 同左，`detail.eda` 共 13 筆 |
| validation 結果（固定設定） | 56.8973 / 172.2006，RMSE 143.5483，R² 0.4612 | 56.6492 / 173.2636，RMSE 141.6520，R² 0.4753 | 56.6835 / 170.8938，RMSE 141.8229，R² 0.4741 |
| 與 anchor 預測差 | — | mean\|Δpred\| 8.80 USD，max 466.28（worker.json prediction 逐筆比對，id 順序相同） | mean\|Δpred\| 9.29 USD，max 534.16 |
| 單次 wall time（events.jsonl） | anchor 36.3 s | 46.2 s（+27%） | 55.3 s（+52%） |

## 額外特徵的實際內容（variant=3）

程式：`core/exploration_worker.py:70-186` `feature_state()`，
由 `main():248-257` 在 `family != 'anchor'` 且 `use_features` 為真時呼叫
`derive()` 並逐列 `row.extend(...)`——完全在 `operations` 機制之外，
`operations` 只決定基底 27 欄（`matrices():219-232`）。

**Market 區塊（E2-G03-12 與 E2-G02-10 共用，subtype=variant%6=3，:93-117）**

- 近鄰座標：(lat×111, lon×84) 再加 beds×0.30、entire_home×2 兩維（:98-102）；
  cKDTree 取 k=48 近鄰（:103）。
- 4 欄依序：`log1p(ref)`、`log1p(q75−q25)`、`distances[:,-1]`（第 48 近鄰距離）、
  `log1p(weighted)`，其中 subtype 3 的 ref 本身就是距離加權平均價
  （weights=1/(0.08+d)，:107-112）——**第 1 欄與第 4 欄完全重複**
  （worker.json eda 兩欄 unique=14275、Pearson=0.09432 逐字相同可佐證）。
  有效新資訊是 3 欄 + 1 欄複本。
- 價格來源：train 列用其餘 4 折的 train 價格（OOF），valid 列用全 train 價格；
  同 group 列排除，避免同房源自洩漏。不使用 valid/test 價格。

**Encoding 區塊（僅 E2-G02-10，hybrid 在 market 後 append，:114-116、:118-140）**

- 3 個階層 peer_key（:64-67）：L0 borough×room_type、
  L1 neighbourhood×room_type、L2 neighbourhood×room_type×capacity
  （beds 截斷至 6）。
- 每層 3 欄（variant 3 為奇數，:135-136）：`log1p(收縮後中位數)`、
  `log1p(n)`、`log1p(收縮後 q75)`；收縮強度 shrink=48（:132），
  父層估計逐層向下傳遞（階層式 partial pooling）。共 9 欄。
- eda unique 數（81/71/82、1637/194/1642、3448/158/3448）與此結構吻合。

**對照組佐證**：`E3-reference-only`（family=target, mode=relative_log,
variant=3, use_features=false，同 12 operations）保留 market ref 改 target
但不 append 特徵，結果 62.7311 / 179.1499——證明 market 區塊的價值在
「當特徵」而非 target 表示，且 use_features 是 Genome 的實質維度。

## 為何原去重判斷會錯

1. 兩套 Genome schema 不相容：t4/inner-loop 候選只有
   `{branch, features}`（`inner_loop.py:fit()` CLI 只傳 branch+features；
   `t5.py:14-15` genome=(branch, features)），exploration 候選是
   `{family, mode, variant, operations, use_features, fold}`。
   跨系統比對時只對齊了共同子集 `operations≈features`，把
   family/variant 丟掉。
2. `core/registry.py` 的正式 Genome（schema_version/target/operators，
   :41-68）與 `core/pipeline.py` 只被 `smoke.py` 使用，兩條生產路徑
   都不走它；registry 甚至明文拒絕監督式 operator（pipeline.py:27-29
   「supervised operators require a trusted OOF implementation」），
   而 market/encoding 正是監督式、靠 exploration_worker 自帶的 OOF
   `derive()` 繞過 registry。也就是說這塊特徵在正式 registry 語彙裡
   **沒有名字**，去重時自然看不見。
3. exploration 自己其實有正確的 identity：`genome_key()`
   （exploration_run.py:29-34）包含 family/mode/variant/fold/operations/
   use_features，三者 key 互不相同；去重判斷沒有用它。

## Optuna 100×10 排除 E2 的去重依據：不成立

`OPTUNA_100_REPORT.md:11` 以「feature-identical to G20-06」排除
E2-G03-12/E2-G02-10，依據錯誤（見上）。後果是十組調參名單裡沒有任何
一組含監督式市場/編碼特徵；G20-06 的調參結果（最佳 55.1391/166.3241）
不能代表這兩個候選調參後的表現。固定設定下兩者整體 MAE 已比 G20-06
低 0.21–0.25、RMSE 低 1.7–1.9、R² 高約 0.014；E2-G02-10 高價 MAE
還低 1.31。原始報告的配對 bootstrap（E3-anchor-G20-06 → E3-repeat-1）
整體差 −0.25、95% CI [−0.92, +0.40]，高價 +1.06、CI [−3.05, +5.68]——
方向有利但區間跨 0，屬「小幅、未證明」，不是突破；但這正是 inner loop
調參 + OOF 驗證該處理的量級，不能以「重複」為由排除。

**納入 inner loop 的價值評估：值得，且優先序高。**

- 理由：這是目前唯一已實作、已跑出 validation 改善方向的監督式價格
  參考特徵族（近鄰價格 + 階層編碼），與外部資料、H1 等特徵正交；
  E2-G02-10 在固定設定下是雙目標都優於 G20-06 的少數候選之一
  （56.6835/170.8938 vs 56.8973/172.2006）。
- 成本：單 fit wall +27%（market）/+52%（hybrid）；且現行 t4_worker
  無法執行——`execute()` 只收 branch/features/超參 override，
  需把 `derive()/feature_state()` 移植進 worker 並擴充候選 schema
  （family/mode/variant/use_features），同時保留 OOF + overlap exclusion
  的防洩漏設計。移植時應順手修掉 market 第 1/4 欄重複（或明文保留並
  註記，維持與已跑結果可比）。
- 風險/注意：train 額外欄是 OOF 生成、valid 是全 train 生成，兩者
  分布不完全一致（近鄰池大小不同）；validation 已被用於挑選這兩個
  候選，adaptive overfitting 需靠凍結後 test 或 train OOF 配對檢定
  把關。建議先以 train 5 折 OOF 對 G20-06+H1 base 做配對比較
  （含 +market、+hybrid、+H1 疊加），通過再進 Optuna 調參名單，
  而非直接重跑 100 trials。

## Pipeline identity 完整定義（建議）

兩個候選視為同一 pipeline，當且僅當下列全部相等（任一不同即不同候選，
去重/快取/調參名單都以此為準）：

1. **資料**：train/valid 輸入 hash、split 定義、列順序/id 對齊。
2. **Adapter/schema**：基底欄位集合與順序、投影（drop 規則）、
   categorical 欄位索引、缺失 token 處理（即 baseline Schema + retained）。
3. **Operations**：有序清單（含版本後綴）及其 operator 程式碼 hash、
   參數；operator 的 fit 範圍（全 train / OOF 折）與 is_train 行為。
4. **監督式特徵區塊**：family、variant（展開後的實際參數：k、座標權重、
   shrink、階層鍵等）、use_features、OOF 折定義（partition 函數 +
   fold_hash）、overlap/自排除規則、額外欄的欄名/順序/型態。
5. **Target representation**：mode（raw/log1p/relative_log/relative_usd）、
   ref 的定義與來源、inverse 變換。
6. **模型**：CatBoost 完整 effective config（含 seed、thread_count、
   loss）、cat_features 索引、套件版本。
7. **執行路徑**：worker 模組與其程式碼 hash（manifest 已記錄
   exploration_worker.py hash，應比照辦理 t4 路徑）。

實作建議：把 exploration 的 `genome_key()` 擴充為跨系統 identity
（加入 branch/adapter 版本、operator code hash、model config hash），
並要求每個候選保存最終 feature schema（欄名+型態+順序）與 matrix hash
（或至少額外區塊的 hash）——本次稽核發現 exploration 未保存 matrix
本體與欄名，維度只能由程式碼 + eda 筆數推得，這是證據鏈最弱的一環，
雖然結論仍由程式碼、eda 筆數、anchor 精確重現三方互相印證而成立。

## 附帶發現

- market variant 3 的額外欄有 1 欄完全重複（log1p(weighted) 出現兩次），
  CatBoost 對重複欄無害但浪費一維；其他 variant（ref=median 時）
  第 1 欄為 log1p(median)、第 4 欄 log1p(weighted)，不重複。
- `ABLATION_TOP.md` 的 LOO 結論本身不受影響（它跑的是 G19-09 與
  G20-06+H1），只需更正其中 E2-G03-12 那一列與註記；
  「Do not cite E2-G03-12 as evidence that any feature helps」應改為
  「其改善來自 market 區塊、配對 CI 跨 0、尚未證明」。
