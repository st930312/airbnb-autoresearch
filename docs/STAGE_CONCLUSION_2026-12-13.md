> **P1 稽核修訂（2026-12-13）**：原文保留，下列措辭以此註記為準。
> (1)「MAE-loss 每組都比 RMSE-loss 差……不適合此雙目標，之後不用
> 再試」限定為本次搜尋條件：每組 MAE-loss 完成 17–23 次 vs
> RMSE-loss 59–72 次，best-of-N 不對等，未做同預算 loss 對照
> （見 OPTUNA_TRIAL_COUNTS.md）。(2) 54.5529 與「進步 1.39」是
> validation 挑選結果，不是已確認的泛化改善；缺 B2 同條件
> 100-trial 對照，進步無法拆分調參與特徵貢獻。(3)「真正被證明
> 有效的只有 4 個」應降為「較強證據 4 個」（單一父代/參數下區間
> 不跨 0，見 ABLATION_TOP.md P1 修訂段）。(4) H2「已殺掉」修正為
> standalone 暫停、H1+H2 保留 Pareto 候選（見 H1_H2_OOF_REPORT.md
> P1 修訂段）。(5) 最小核心結論修正為：目前測試的最小核心配置
> 未優於完整配置，暫保留完整組，互補貢獻需更嚴格對照。

# 階段結論（2026-12-13）

NYC Airbnb 2024 每晚刊登價預測。資料 20,758 筆，split：train 14,531 /
valid 3,111 / test 3,111 / excluded 5（價格異常）。雙目標：validation 整體
MAE 與 P90–P99 高價 MAE（USD，train 門檻 P50/P90/P99 = 125/306/999，
validation 高價 n=286），每個最佳同時報 RMSE、R²。**test 未開封**，
全程 validation only，test 不用於挑選。

## 效度提醒（先講）

- **無沙箱偏差**：原 protocol 用 `unshare -Urn bwrap --proc /proc` 隔離
  worker；本 VM 的 seccomp 擋住新 user namespace 掛 /proc（驗證三次），
  使用者 2026-12-11 同意不建立 sandbox 直接跑。配對消融、原 Optuna、
  E1–E3、H1/H2 validation、消融、Optuna 100×10 都是無沙箱重現，不是符合
  protocol 的沙箱重現：隔離沒有執行，valid_y/test 在硬碟上讀得到
  （worker 程式只讀 train 與 valid_X）。
- **adaptive overfitting**：validation 被反覆用於搜尋與挑選（Optuna
  100×10 共 1000 次有效 trial 在同一份 3,111 筆上挑最佳，後六組種子也由
  validation 選）。最佳 trial 是 validation 挑出的，不是已證明的泛化改善；
  須配對 bootstrap 與凍結後 test 才能證明。
- MAE-loss 是改 protocol（原固定 RMSE loss），一律另排，不與 RMSE-loss 混比。

## 重現結果

- Baseline（validation）：B0 中位數 92.6172 / 高價 340.0629；B1 Raw
  88.4038 / 176.2392；B2 Log1p 58.7430 / 180.1518、RMSE 148.90、
  R² 0.4203、高價偏差 -143.93。與原報告一致（<0.01）。
- 配對消融 G19-02 57.1379 / 173.6231 → G20-06 56.8973 / 172.2006，
  prediction_hash 皆對上；差異 -0.2406，95% 配對 bootstrap 區間
  [-0.538, +0.046] 跨 0。
- 原 Optuna 80/80，最佳 G19-09 trial 7：55.9466 / 171.9660、RMSE 142.00、
  R² 0.4727，hash 對上。改串行跑（並行在 1.5 共享 CPU 會 timeout 且
  /output 路徑打架），偏差已記錄。
- E1–E3 共 111 次完成（診斷 15、E1 36、E2 55、E3 5），最佳 E2-G03-12
  56.6492 / 173.2636；高價最佳 E1-target-1 86.6134 / 165.1049。中途機器
  重開，E2-G05-10/11/12 未跑，最佳結果在第 3 代已出現，不受影響。
- Q16 挑戰目標（B2 整體 MAE × 0.70 ≈ 41.12）未達，見下方差距。

## H1 / H2 新特徵

假設來自直接閱讀 train 70%（只讀約 280 行窗口，計數多為目測估計；
LLM 預訓練可能看過公開資料，假設一律以 train OOF 與固定 evaluator 驗證）。

- **H1 bath privacy**（`agent_bath_privacy_v1`，由 name 解析共用/私人浴室）：
  train 5 折 OOF，G20-06 整體 70.83 → 加 H1 70.30（-0.53，95% 區間
  [0.36, 0.71] 不跨 0）；Private room 61.19 → 59.88（-1.31，5 折皆改善）。
  Validation 單獨 H1：56.7125 / 171.7705、RMSE 143.63、R² 0.4606，對
  G20-06 的 56.8973 / 172.2006（-0.18 / -0.43，配對區間跨 0）。
  結論：真實但小的 Private room 特徵，非突破（突破須配對區間不跨 0、
  OOF 與 validation 皆成立、整體降幅約 1–2）。
- **H2 大型長租業者**（`agent_operator_regime_v1`）：OOF 整體僅 -0.09、
  區間跨 0，已殺掉。H1+H2 合併 validation 56.8083 / 171.2978，H2 沒加東西。

## 消融與最小核心

Top 幾名 leave-one-out 配對消融（25 次 validation）：真正被證明有效的只有
4 個，各最多值約 0.5 MAE——stay_tier（拿掉 +0.33，區間不跨 0）、
numeric_bedrooms（G19-09 組 +0.46）、recent_date（G19-09 組 +0.46）、
bath_privacy H1（Private room +0.61）。recent_established 拿掉反而變好
-0.07，G20-06 用它取代 recent_date 像是換錯了。其餘 extra_beds、
cell_license_mix、license_interaction、borough_stay_share、
reviews_capacity、drop_raw_minimum_nights 皆很小。G19-09 贏 G20-06
主因是調參，不是特徵。E2-G03-12 特徵與 G20-06 一字不差，差異來自
pipeline 路徑。

最小核心 8 特徵：固定參數 57.2637 / 174.5151、RMSE 145.90、R² 0.4434；
調過參數 56.2520 / 173.9983、RMSE 143.40、R² 0.4623，皆比原整組差。
結論：留著原整組，不要精簡。

## Optuna 100×10 擴大調參（已完成）

方法：Top 10 候選，每組跑滿 100 次「有效」trial，共 1000 次。搜尋空間
iterations 300–3000、depth 4–10、learning_rate 0.008–0.12（log）、
l2 1–35（log）、random_strength 0–5、subsample 0.65–1.0，外加
loss_function（RMSE/MAE）、bootstrap_type、grow_policy、boosting_type。
TPE seed 410、串行 fit、180 秒 timeout（timeout 計入有效次數）。

完整性規則（使用者訂定）：被中斷的 trial 用原參數重跑、標 FAIL、不計次數，
不可跳過；確定性不合法參數組合（Bayesian+subsample、Ordered+Depthwise/
Lossguide，共 17 次）不計次數、補跑到 100 次有效；中途改條件式搜尋空間
（Bayesian 不抽 subsample、Depthwise/Lossguide 固定 boosting Plain），
effective 參數記在 user_attrs。背景程序在 VM 被換時分鐘級被 kill，改前景
分段（最終每 20 分鐘跑 18 分鐘）跑完；分段存活數據另有 log。

Warm start：前四組跑完後 top-10 參數已收斂（depth 8–10、iterations 中位數
約 2400、lr 約 0.029、subsample 約 0.85、Bernoulli 為主、grow_policy
只有 Depthwise/Lossguide），後六組每組先塞 5 組種子參數（前四組最佳 +
 pooled 中位數）再讓 TPE 跑，種子計入 100 次、搜尋空間不變。後六組因此
不是純 TPE 可比，種子由 validation 選，adaptive overfitting 加重。

### 十組最佳（RMSE loss；整體 / 高價 / RMSE / R²）

| 候選 | trial | 整體 MAE | 高價 MAE | RMSE | R² |
|---|---|---|---|---|---|
| G20-06+H1 | 22 | 54.5529 | 168.1832 | 139.39 | 0.4919 |
| G20-06+H1+H2 | 61 | 54.6158 | 167.8300 | 139.51 | 0.4911 |
| G20-02 | 52 | 54.7354 | 166.2293 | 140.36 | 0.4848 |
| G19-09 | 124 | 54.7749 | 168.5561 | 139.70 | 0.4897 |
| G20-01 | 3 | 54.8674 | 168.9917 | 139.28 | 0.4927 |
| G19-02 | 70 | 54.9164 | 171.1741 | 138.30 | 0.4999 |
| G20-06 | 64 | 55.1391 | 166.3241 | 139.10 | 0.4940 |
| G20-03 | 35 | 55.2668 | 170.5897 | 141.14 | 0.4791 |
| G20-04 | 0 | 55.3888 | 170.7443 | 139.63 | 0.4902 |
| G10-09 | 34 | 55.5793 | 168.3054 | 140.64 | 0.4828 |

MAE-loss 另排最佳（整體 / 高價 / RMSE / R²）：G19-09 t8 55.4117 /
175.0969 / 144.90 / 0.4510；G20-03 t54 55.6643 / 178.9214 / 146.60 /
0.4381；G20-06 t15 55.6479 / 172.3800 / 147.59 / 0.4304；G10-09 t94
56.3190 / 175.3515 / 145.06 / 0.4497；G20-06+H1 t10 54.8691 / 173.8447 /
145.42 / 0.4471；G20-06+H1+H2 t62 55.1412 / 172.1472 / 144.69 / 0.4526；
G19-02 t29 55.7533 / 172.3747 / 145.17 / 0.4489；G20-04 t54 56.2051 /
175.5923 / 148.31 / 0.4248；G20-01 t99 55.6980 / 172.4373 / 146.75 /
0.4369；G20-02 t91 55.7829 / 174.6053 / 147.18 / 0.4336。
MAE-loss 每組都比 RMSE-loss 差、高價尤其差，結論：不適合此雙目標，
之後不用再試。

調參前最佳 55.9466 → 現在 54.5529，進步 1.39。**Q16 目標 41.12 仍差
13.43**，調參基本榨乾。最佳參數在 GitHub `configs/optuna100_best.json`，
同候選/資料/loss 可直接重用，不必重搜。

## Pareto 前緣與 base 穩定度

雙目標 Pareto 前緣（RMSE-loss，整體 / 高價 / RMSE / R²）：
G20-06+H1 t22 54.5529 / 168.1832 / 139.39 / 0.4919；
G20-06+H1+H2 t61 54.6158 / 167.8300 / 139.51 / 0.4911；
G20-06+H1+H2 t64 54.6501 / 167.7107 / 139.38 / 0.4920；
G20-02 t52 54.7354 / 166.2293 / 140.36 / 0.4848；
G19-02 t80 55.0190 / 166.0922 / 138.00 / 0.5021；
G20-06+H1 t35 55.2611 / 165.8037 / 141.79 / 0.4743；
G20-06+H1 t82 55.3723 / 164.8119 / 140.27 / 0.4855。

穩定度：t52 是孤立單點（同組近鄰只有自己、top-10 中位數 55.13 / 169.01、
depth 10 只出現一次）；t22 同組近鄰 7 個、top-10 中位數 54.82 / 168.70，
同一組參數在 7 個特徵組整體都在 54.55–55.39。t22 含已 OOF 證明的 H1，
G20-02 沒有。

## 下一步：外部特徵，多組 base（使用者 2026-12-13 決定）

使用者決定外部特徵**多跑幾組 base、不要只跑最好的**。計畫：

- 至少 3 組 base（特徵組 + 凍結參數）：G20-06+H1 t22（54.5529 /
  168.1832 / 139.39 / 0.4919，穩定主 base）、G20-02 t52（54.7354 /
  166.2293 / 140.36 / 0.4848，平衡點）、G19-02 t80（55.0190 / 166.0922 /
  138.00 / 0.5021，RMSE/R² 最好）。base 是凍結對照組，加外部特徵時其他
  全部不變，效果才歸因得到。
- 外部特徵四族（座標可能偏移約 150 公尺，只選對偏移不敏感者）：地鐵
  可達性、ACS tract 中位數租金與收入（2023 以前 vintage）、公園與水岸
  距離、NYPD 治安；PLUTO 只做 250–500m 半徑聚合。範圍待使用者確認，
  尚未下載資料、未跑 fit。
- 驗證：外部資料存 snapshot 記 hash；每族分別對每組 base 跑 train 5 折
  OOF、配對 bootstrap，整體與高價 MAE 加 RMSE/R² 一起報；OOF 通過才跑
  一次 validation。原始 protocol 第二輪禁止外部資料，須另開
  external-data protocol，結果與純內部特徵分開報告、不混比。
- 外部特徵成立、特徵組改變後，才考慮用新特徵組再小調參。

## 重現與檔案位置

- GitHub：`st930312/airbnb-autoresearch`，分支
  `experiments/stage-2026-12-13`，commit
  `8a0a8ef02e2a865c96b830e9198f7fb7ccfebb13`（從
  `experiments/h1-bath-privacy` abd4910 開出；`main` 未動）。
  內容：`core/agent_exploration.py`（H1+H2）、`core/t4_worker.py`
  （expanded override allowlist）、`scripts/run_optuna100.py`、
  `scripts/h1_h2_oof.py`、`configs/optuna100_best.json`、
  `REPRODUCE_STAGE_2026-12-13.md`、`docs/no_sandbox_t4.patch`
  （no-sandbox shim 只存 patch，repo 的 `core/t4.py` 保持原 protocol 版）。
- 環境：Python 3.12.3、catboost 1.2.10、optuna 4.6.0、numpy 2.5.5、
  scipy 1.18.1。資料指紋與 prepare 步驟見 repo 的
  `REPRODUCE_STAGE_2026-12-13.md`（train.csv hash 3146d11d…、
  valid_X.csv 53f2cb3c…）。
- Drive「Airbnb AutoResearch」資料夾：本結論與 OPTUNA_100_REPORT.md、
  BASE_STABILITY_CHECK.md、H1_H2_OOF_REPORT.md、ABLATION_TOP.md、
  REPRODUCTION_REPORT_NOSANDBOX.md。
- 本地：報告與 runs 在 `~/workspace/airbnb-autoresearch-prepared/`；
  model.cbm、預測集、study.sqlite、原始 CSV 留本地，不進 git、不上 Drive。
