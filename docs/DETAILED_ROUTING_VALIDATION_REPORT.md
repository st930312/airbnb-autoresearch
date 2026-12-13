# Detailed 雙模型路由與 Validation 確認報告

日期：2026-12-14。主 base G20-06+H1 t22 凍結參數；detailed 模型為 base 加保留五組
（physical、amenities、host、booking、text，共 149 欄含 detailed_matched 旗標），
缺值以 train 中位數填補。不用 price 做特徵，未碰 test。Validation 只跑一次，
未做挑選迭代。高價定義 306 < price < 999（與原始 evaluator 一致，valid n=286）。

## 1. 路由 OOF（既有逐筆預測，未重跑 fit）

規則：matched（9,206/14,531，63.4%）用 retained_combo OOF 預測，
unmatched 用 base OOF 預測。逐筆預測來自 detailed_oof/retained_combo_fold*.npz
與 oof/base_fold*.npz，fold 對齊經 fold_manifest hash 驗證。

| 版本 | 整體 MAE | 高價 MAE | RMSE | R² | bias | matched MAE | unmatched MAE |
|---|---|---|---|---|---|---|---|
| base | 67.9189 | 177.4234 | 867.49 | 0.0252 | -29.91 | 59.6396 | 82.2324 |
| detailed（不路由） | 65.4422 | 170.1502 | 866.89 | 0.0266 | -29.37 | 55.2210 | 83.1130 |
| routed | **65.1195** | **168.5729** | 866.78 | 0.0268 | -28.81 | 55.2210 | 82.2324 |

配對差（bootstrap 2000 次，seed 201）：

- routed vs base：整體 -2.7994，95% 區間 [-3.210, -2.409]；高價 -8.851 [-11.365, -6.311]。
- routed vs detailed：整體 -0.3227 [-0.504, -0.149]；高價 -1.577 [-2.828, -0.244]。
- 路由在 OOF 上成立：unmatched 子群 detailed 比 base 差 +0.881，路由把這部分全數拿回，
  整體再多降 0.32，高價再多降 1.58，區間皆不跨 0。

註：train 含極端價格（最高 100,000，>999 共 141 筆），OOF RMSE/R² 被極端值主導，
只作記錄，判讀以 MAE 差值為準。OOF 差值不可與 validation 絕對值直接比。

## 2. Validation 一次確認（全 train fit 兩模型）

valid 配對率 1,953/3,111 = 62.8%。base 版本精確重現 t22 的 54.5529 / 168.1832，
證明 fit 管線與凍結參數一致。

| 版本 | 整體 MAE | 高價 MAE | RMSE | R² | bias | matched MAE | unmatched MAE |
|---|---|---|---|---|---|---|---|
| base only | 54.5529 | 168.1832 | 139.39 | 0.4919 | -18.36 | 56.3732 | 51.4830 |
| detailed only（不路由） | **51.1315** | **157.3923** | 132.37 | 0.5418 | -17.40 | 51.1163 | 51.1572 |
| routed | 51.2528 | 160.1027 | 132.33 | 0.5421 | -16.62 | 51.1163 | 51.4830 |

配對差（bootstrap 2000 次，seed 201）：

- detailed vs base：整體 -3.4215 [-4.359, -2.507]；高價 -10.791 [-17.589, -4.082]。
- routed vs base：整體 -3.3002 [-4.178, -2.457]；高價 -8.080 [-14.064, -2.138]。
- routed vs detailed：整體 +0.1213 [-0.282, +0.531]；高價 +2.710 [-0.388, +6.137]，區間跨 0。

## 3. 判讀

- **大幅改善在 validation 成立**：整體 MAE 54.5529 → 51.13（detailed only），
  降 3.42，區間不跨 0；高價降 10.79，區間不跨 0；RMSE 139.39 → 132.37，
  R² 0.4919 → 0.5418。OOF 差值 -2.48（detailed）/-2.80（routed）與 validation
  差值同量級甚至更大，不是 OOF 假象。
- **路由在 validation 沒有再加分**：unmatched 子群 detailed 模型在 validation
  反而略優於 base（51.1572 vs 51.4830，差 -0.326，區間跨 0），與 OOF 的
  +0.881 方向相反。routed 整體比 detailed only 差 0.12，區間跨 0，
  兩者統計上無差異。OOF 證據支持路由、validation 單次結果不支持，
  差異可能來自 unmatched 子群組成（valid unmatched 價格分布與 train 不同）。
  依預設規則本次不做挑選迭代，兩版本數字並列保留；
  後續若要定案，需在新 Outer/Inner Loop 中以 OOF 為主證據決定，
  不應再用 validation 反覆挑。
- matched 子群增量最大：56.3732 → 51.1163（-5.257）。unmatched 幾乎不動，
  與存續偏誤一致：配對到的房源才吃得到 detailed 資訊。

## 4. 邊界

- detailed 資料 vintage 混雜（2026 優先、2019 補缺），依使用者決定不設時間限制，
  重點為特徵求價格；報告數字含未來狀態欄位（booking/host 等）的貢獻，
  不可解讀為嚴格 point-in-time 成績。
- 存續偏誤：matched 為存活至今的房源，unmatched 偏貴且無 detailed 資訊，
  整體增量被配對率 63% 稀釋。
- validation 已被歷次搜尋反覆使用，51.13 含 adaptive overfitting 成分，
  非獨立泛化證明；test 未開封。

## 5. 復現

```sh
cd ~/workspace/airbnb-autoresearch-copy
~/workspace/airbnb-autoresearch-venv/bin/python \
  ~/workspace/airbnb-autoresearch-prepared/external_features/scripts/detailed_routing_validation.py
```

輸入：prepared/train.csv、prepared/valid_X.csv、prepared/valid_y.csv、
external_features/detailed_features_{train,valid}.csv、
external_features/oof/base_fold*.npz、external_features/detailed_oof/retained_combo_fold*.npz。
輸出：external_features/detailed_oof/detailed_routing_validation_results.json、
validation_routing_preds.npz。CatBoost 1.2.10，seed 42，bootstrap seed 201。
