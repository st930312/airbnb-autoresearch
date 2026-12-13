# Optuna 100×10 trial 分項統計（P1 稽核，2026-12-13）

來源：`runs-nosandbox/optuna-100/*/summary.json` 十組，交叉核對各組
`study.sqlite`（trials state 與 trial_user_attributes）。只讀既有產物，
未重跑訓練、未碰 test 標籤。分類規則依 OPTUNA_100_REPORT.md 的計費規則：
COMPLETE 與 timeout PRUNED 計入 counted valid；不合法參數組合 PRUNED 與
zombie FAIL 不計、補跑。

## 每組與總計

| 候選（執行順序） | 總列數 | COMPLETE | PRUNED timeout（計費） | PRUNED 不合法（不計） | FAIL zombie（不計） | counted valid | RMSE-loss COMPLETE | MAE-loss COMPLETE | 6 維舊 trial COMPLETE | zombie 重跑標記 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| G19-09 | 128 | 93 | 7 | 17 | 11 | 100 | 67 | 18 | 8 | 11 |
| G20-03 | 100 | 91 | 9 | 0 | 0 | 100 | 66 | 17 | 8 | 0 |
| G20-06 | 100 | 86 | 14 | 0 | 0 | 100 | 61 | 17 | 8 | 0 |
| G10-09 | 100 | 86 | 14 | 0 | 0 | 100 | 59 | 19 | 8 | 0 |
| G20-06+H1 | 100 | 93 | 7 | 0 | 0 | 100 | 70 | 23 | 0 | 0 |
| G20-06+H1+H2 | 102 | 87 | 13 | 0 | 2 | 100 | 67 | 20 | 0 | 2 |
| G19-02 | 101 | 87 | 13 | 0 | 1 | 100 | 66 | 21 | 0 | 1 |
| G20-04 | 102 | 92 | 8 | 0 | 2 | 100 | 72 | 20 | 0 | 2 |
| G20-01 | 101 | 82 | 18 | 0 | 1 | 100 | 64 | 18 | 0 | 1 |
| G20-02 | 101 | 85 | 15 | 0 | 1 | 100 | 68 | 17 | 0 | 1 |
| **總計** | **1035** | **882** | **118** | **17** | **18** | **1000** | **660** | **190** | **32** | **18** |

## 計費與成功完成的差異

- 「1000 counted valid」= 882 COMPLETE + 118 timeout PRUNED；成功完成
  （有 metrics）只有 882 次（88.2%），118 次（11.8%）是 180 秒 timeout
  被剪掉、沒有分數，但依規則計費。引用「1000 次 trial」時須區分計費數
  與完成數；最佳值是從 882 個完成分數中挑的，timeout 區（多為
  iterations/depth 大的參數）是被系統性截斷的，不是隨機缺失。
- 不計費的 35 列 = 17 不合法組合（全在 G19-09，trial 9–52：Bayesian+
  subsample 8 次、Ordered+Depthwise/Lossguide 9 次）+ 18 zombie FAIL。
  1035 = 1000 + 35，帳目閉合。
- zombie 重跑：18 次重跑皆有 `rerun_of_zombie` 標記；17 次與原 zombie
  參數逐字相同，1 次（G19-09 t57 重跑 t56）參數少了
  `boosting_type=Plain`（條件式搜尋空間修正後 Depthwise 不再抽該維，
  effective_params 仍為 Plain，實際設定相同）。
- cache hit：summary.json 與 study.sqlite 的 user_attrs
  （effective_params / failure / loss_function / metrics / model_hash /
  warm_seed / rerun_of_zombie）均無 cache 欄位，報告亦未記載。
  結論是「無紀錄」，不能宣稱 cache hit = 0。
- loss 分布不平衡：counted valid 中 RMSE-loss 740（660 完成 + 80
  timeout）、MAE-loss 228（190 完成 + 38 timeout）、6 維舊 trial 32
  （固定 RMSE、無 loss 維）。loss 是 TPE 抽的、非平衡設計：每組
  MAE-loss 完成僅 17–23 次、RMSE-loss 59–72 次，「每組最佳 MAE-loss
  差於最佳 RMSE-loss」部分是 best-of-N 的 N 不同（約 19 vs 66），
  見 OPTUNA_100_REPORT.md 修訂註記。

## Warm start 前四／後六組條件差異

- 前四組（G19-09、G20-03、G20-06、G10-09）：續跑各自舊 study，
  trial 0–7 是原 6 維搜尋的既有結果（共 32 次，計入 100），
  trial 8 起才進擴大空間；無 warm seed。
- 後六組（G20-06+H1、G20-06+H1+H2、G19-02、G20-04、G20-01、G20-02）：
  每組 5 個 warm seed（前四組各自最佳參數 + pooled median，共 30 次，
  計入 100），種子由 validation 分數選出。其中五組種子在 trial 0–4；
  G20-06+H1 例外，種子在 trial 22–26（先跑了 22 次冷啟動），且其
  全域最佳 t22 本身就是種子（源自 G19-09 t124）。
- 因此十組不是同條件比較：前四組含 8 次舊空間 trial、後六組含 5 次
  validation 選出的種子；跨組「同一組參數複現」有相當部分是種子
  植入的必然結果，不是獨立複現（見 BASE_STABILITY_CHECK.md 修訂段）。

## 搜尋空間中途擴充時序

1. trial 0–7（僅前四組）：原 6 維（iterations/depth/lr/l2/
   random_strength/subsample），固定 RMSE loss。
2. G19-09 trial 8：9 維（加 loss_function/bootstrap_type/
   grow_policy，無 boosting_type）。
3. G19-09 trial 9 起：10 維（加 boosting_type），但為無條件抽樣，
   產生 17 次不合法組合（至 trial 52）。
4. 2026-12-12 條件式修正：Bayesian 不抽 subsample、
   Depthwise/Lossguide 不抽 boosting_type（effective 固定 Plain，
   記在 user_attrs.effective_params），params 長度 8–10。
   G20-03/G20-06/G10-09 自 trial 8 起即為條件式；後六組全程條件式。
   既有 trial 未重啟，故同一 study 內前後 trial 的搜尋空間定義不同，
   TPE 的歷史分布混了三種空間。

## 缺 B2 同條件對照

十組全是 B2 branch 加 agent 特徵組；沒有 B2 本身（無 agent 特徵）在
相同擴大空間、相同 100 counted valid、相同 warm start 條件下的對照
study。B2 只有固定參數的 58.7430 / 180.1518。因此「調參進步 1.39」
（55.9466 → 54.5529）無法拆分多少來自擴大搜尋空間／warm start、
多少來自特徵組；也不能宣稱特徵組在同等調參預算下贏 B2 多少。
此對照未實測，屬尚未驗證項。
