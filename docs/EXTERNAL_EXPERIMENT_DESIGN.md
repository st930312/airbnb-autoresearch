# 外部特徵實驗設計（EXTERNAL_EXPERIMENT_DESIGN）

日期：2026-12-13。**只寫設計，不啟動實驗**（OOF 尚未獲批准開跑）。
前置文件：EXTERNAL_DATA_PROTOCOL.md（逐族類別 A/B/C）、ARTIFACT_INVENTORY.md（產物與缺口）。

## 1. 設計總覽

- **主 base**：G20-06+H1 trial 22（validation 54.5529 / 高價 168.1832，RMSE loss；
  特徵 genome 與參數見 optuna-100/G20-06+H1/summary.json 與 trial-22/metrics.json）。
- **流程**：主 base 先做 train grouped OOF 單家族測試（每族一跑：base vs base+該族）；
  通過篩選規則（§5）的族，再套到另外三個 base 驗證穩健性：
  G20-02 t52（54.7354/166.2293）、G19-02 t80（55.0190/166.0922）、
  G20-06+H1 t82（55.3723/164.8119，Pareto 高價端）。
- **同 split / 同 evaluator / frozen hyperparams**：原 split（train 14,531 / valid 3,111 /
  test 3,111）不重切；evaluator 與既有 protocol 相同（overall MAE、P90–P99 高價 MAE、
  RMSE、R²、bias，門檻由 train 分位數定）；每 base 的超參數凍結為其 trial 參數，
  加外部族時**不重新調參**（調參會把特徵效果與搜尋噪音混在一起，且 validation 已被
  Optuna 100×10 適應性使用，adaptive overfitting 不再加重）。
- **OOF 定義**：train 5 折 grouped OOF，fold 沿用既有 `partition()`
  （lat/lon 4 位 + layout 欄 digest mod 5，近同房源同 fold；見 ARTIFACT_INVENTORY §5）。
  開跑前先產出並凍結 **fold manifest（id→fold）** 補上既有缺口，hash 記入報告。
  每折：schema/operators 與一切由 listing 資料估計的量（填補值等）只用其餘 4 折估計；
  外部特徵值本身為外部列的確定性函數，可預先算好（現有 external_features_train.csv）。
- **族的單位**：以 protocol 的族為單位整族加入（該族全部已連結欄），不逐欄挑選；
  逐欄分析只作事後診斷，不作保留依據。DOF 現況 C 類不進；Ferry B− 擱置；
  B 類族（NYPD、Restaurants、Bus、Zillow、Parks as-built）只作敏感度跑，
  與 A 類主實驗分開報告；alt2023/alt2019 單獨成族、單獨解讀（target proxy）。

## 2. 實驗矩陣（主 base 階段）

| 階段 | 跑法 | 目的 |
|---|---|---|
| 0 | base G20-06+H1 t22 參數下 train grouped OOF（無外部族） | OOF 基準線（注意：t22 參數是 validation 選出的，OOF 基準本身帶選擇偏誤，報告須註明；族間配對差值仍可比） |
| 1 | base + 單一 A 類族，逐族：ACS、Subway、Employment、Landmarks、alt2023、alt2019 | 主篩選 |
| 1S | base + 單一 B 類族，逐族：Zillow、Parks、NYPD、Restaurants、Bus（敏感度） | 敏感度對照，不作主證據 |
| 2 | 通過 §5 的族（或族組合，組合須事先宣告）套 t52 / t80 / t82 三 base 做同法 OOF | 跨 base 穩健性 |
| 3 | 通過 §5 全部條件的最終配置，凍結後跑**一次** validation | 確認，不再回頭挑選 |
| 4 | test：只在最終凍結、使用者批准後由保管角色執行一次（§6） | 最終評估 |

每跑保存：OOF 逐筆預測（id、fold、y、pred）、逐 fold metrics、config 與
effective_config、特徵欄清單與 external snapshot hash、prediction_hash。
（補上既有 Optuna 跑缺逐筆預測的教訓。）

## 3. 每族報告項目清單（缺一不可）

1. **定義與假設**：族類別（A/B）、source snapshot hash、特徵欄定義、
   事前假設（預期方向、預期受益子群，如 Private room / 高價段）、已知誤差尺度
   （座標偏移、邊界錯判、survivorship、修訂 vintage）。
2. **Coverage**：train 缺值率逐欄、配對率（alt 族）、缺值是否與房型/價格區間相關
   （只用 train 檢查）；填補方式（CatBoost 原生 NaN 或 train 估計填補，事先宣告）。
3. **EDA（只用 train）**：特徵分布、與 log price 的單變量關係（分箱中位數或相關）、
   與既有 base 特徵的共線性提示；EDA 不得用來事後改定義而不揭露。
4. **OOF 主結果**：overall MAE、P90–P99 高價 MAE（門檻同 evaluator）、RMSE、R²、bias，
   base 與 base+族並列，逐 fold 值一併給（看折間穩定性，不只看 pooled）。
5. **配對差值不確定性**：同一批 OOF 逐筆絕對誤差差值的配對 bootstrap 95% 區間
   （overall 與高價段各一），重抽單位為 fold group 而非逐筆（grouped 結構）；
   報告差值點估計、區間、是否跨 0。單看 MAE 差小數點不算證據。
6. **子群**：房型（Entire / Private / Shared）、價格區間（below P50、P50–P90、P90–P99、
   P99+，同 evaluator 分組）、alt 族另報配對/未配對子群；子群 n 太小者只報 n 不解讀。
7. **互補性**：該族與已通過族的訊號重疊判斷（相關性、加入順序敏感度）；
   組合跑法須事先宣告順序，不得事後挑最佳組合而不計多重比較。
8. **保留/淘汰理由**：對照 §5 規則逐條判定，寫明通過/未通過哪一條；
   B 類族即使數字好也只記敏感度，不升級為主證據。
9. **成本**：fit 時間、特徵產製時間（供排程；VM 1.5 CPU、串行、前景分段規則不變）。

## 4. 多重比較與效度註記

- 階段 1 共約 11 族（A 6 + B 5）逐族測試，屬多重比較：報告須列全部族結果
  （含陰性），不得只報通過者；篩選門檻（§5）事先定死即為此故。
- base 參數與 genome 皆經 validation 適應性挑選，OOF 差值是「在此 base 條件下
  的增量」而非無偏泛化估計；最終效度靠凍結後一次 validation 與 test。
- 高價段（P90–P99）train n 約 1,300 量級、validation n=286，區間寬；
  高價改善宣稱須同時看 overall 不惡化與區間不跨 0，避免挑噪音。

## 5. OOF 篩選後進 validation 的預設規則（事先定死）

一族（或事先宣告的組合）須**同時**滿足以下條件，才進階段 2/3：

1. **主效應**：主 base OOF overall MAE 配對差值 < 0，且 group bootstrap 95% 區間不跨 0；
   或 overall 差值區間跨 0 但高價 MAE 差值 < 0 且區間不跨 0、且 overall 點估計不惡化
   超過 +0.05（高價專長型保留，須標明）。
2. **量級**：overall 改善點估計至少 0.10 MAE（低於此視為噪音量級，不進 validation；
   參照 H1 的 validation -0.18 為「真實但小」的先例）。
3. **折間穩定**：5 折中至少 4 折 overall 差值 ≤ 0（不靠單折驅動）。
4. **子群不崩**：任一房型子群 MAE 惡化不超過 +0.30，且 P99+ 段 bias 不顯著惡化
   （點估計惡化 > 5% 須說明）。
5. **類別資格**：A 類（alt 族另加配對子群檢查：改善不得只來自 matched 子群的
   存續選擇而 unmatched 子群惡化）；B 類永遠不單獨進 validation 主宣稱，
   只能附在 A 類通過配置後作敏感度附錄。
6. **跨 base 穩健（進 validation 前）**：在 t52/t80/t82 至少兩個 base 上
   OOF overall 差值點估計 < 0（區間可跨 0），無一 base 惡化超過 +0.10。

通過後進 validation 的規則：

- 配置（base、族集合、參數、填補方式）凍結並記錄 hash 後，**只跑一次** validation；
  結果無論好壞都報告，不因 validation 結果回頭換族/換參數再跑（那會使 validation
  變成第二個搜尋集）。若 validation 與 OOF 方向相反，結論記為未確認，不追加跑法。
- validation 報告同 §3 項目（配對 bootstrap 對 base 的 validation 逐筆預測——
  注意既有 t22 無逐筆預測檔，須以保存的 model.cbm 對 valid_X 推論重建並以
  prediction_hash 驗證後才可配對；此重建屬推論非訓練，執行前記錄）。
- test 不參與任何篩選；見 §6。

## 6. Test 隔離方案（不依賴 OS sandbox）

背景：本 VM 的 user-namespace sandbox 已驗證不可用（seccomp 擋 /proc 掛載），
且 main 上已有使用者同意上傳的 CSV（含 test）——隔離靠**角色與流程**，不靠 OS 機制：

1. **獨立可信保管角色**：test 標籤（test_y）與完整原始資料由保管角色持有
   （使用者本人或其指定的獨立 agent/帳號），搜尋與實驗環境**不存放 test_y**；
   現況 prepared/prepared/test_y.csv 與 main 上 CSV 的處置由使用者決定，
   方案要求至少實驗工作副本中移除 test_y、實驗腳本不開啟該路徑。
2. **搜尋環境內容**：只含 train.csv、valid_X/valid_y（validation 階段才用）、
   external_features（train/valid）、程式碼與設定；test_X 特徵表亦不進搜尋環境，
   最終推論時由保管角色提供或在保管環境執行。
3. **保留既有 split**：split_ids.csv 為唯一切分依據，hash 凍結
   （`be7967f1…bf09e`）；不重切、不以任何理由把 test 列移入 train/valid。
4. **凍結與一次性執行**：最終配置（genome、參數、特徵 snapshot、程式 commit）
   凍結並記錄 hash 後，保管角色執行一次 test 評估，輸出彙總 metrics 與
   prediction_hash；逐筆 test 預測不回流搜尋環境。結果不如預期也不重跑改配置
   （改了就是新一輪研究，須重新宣告且 test 已開封的事實永久註明）。
5. **稽核軌跡**：每次 validation/test 執行記錄日期、執行者、config hash、
   input hash、prediction_hash；實驗日誌明示 test 開封狀態（目前：未開封）。
6. **誠實邊界**：此方案防的是流程性誤用與適應性挑選，防不了持有完整資料者
   刻意查看——這正是需要獨立保管角色而非同環境自律的原因；報告中如實說明此限制，
   不宣稱有 sandbox 等級的技術隔離。

## 7. 開跑前檢查清單（待使用者批准 OOF 後執行）

- [ ] fold manifest 產出並凍結 hash
- [ ] Parks 是否以 ≤2024-01-05 重篩重建（protocol §1）；DOF 是否補 PLUTO 解除 C
- [ ] 每族假設與填補方式事先寫定（§3.1/3.2）
- [ ] 排程：串行、前景分段（維持每 20 分鐘跑 18 分鐘，未經同意不改）；
      每跑預估 fit 次數 = 5 折 ×（1 base + 11 族）≈ 60 次主 base 階段，
      通過族再 × 3 base × 5 折；中斷 trial 原參數重跑規則適用
- [ ] 產物保存路徑依 ARTIFACT_INVENTORY §9；逐筆 OOF 預測必存
