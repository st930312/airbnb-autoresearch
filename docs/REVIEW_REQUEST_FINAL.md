# REVIEW_REQUEST_FINAL — 正式模型 Trial17 交接最終驗收（2026-12-15）

交接範圍截至正式 Trial17 模型（Test MAE 52.0192）。本文件僅針對正式
模型交接；其他獨立研究不納入交接文件、正式模型及小組共用資料。

## 交接狀態

- 正式模型：GA genome `g8_i12` + inner trial 17，train OOF 選定
  （64.6193 / P90–P99 165.0626）；validation 50.7885 / 158.0209 /
  RMSE 131.78 / R² 0.5459；test 52.0192 / 157.4091 / RMSE 130.59 /
  R² 0.5548（選定後開封、僅報告、未用於選模）。不用同一房源歷史價格。
- 推論入口：`inference/predict.py`（含 blend：matched a=0.10、
  unmatched a=0.30、`pred = 1.01×((1−a)×main + a×base)`），
  `inference/validation_verification.json` 記錄乾淨目錄新 process 對
  validation 全集（3,111 列）精確重現 MAE 50.78852005883141。
- Drive 備份：Airbnb AutoResearch 資料夾 31 檔
  （`inference/BACKUP_MANIFEST_2026-12-15.md`，含模型、特徵 CSV、
  fold manifest、OOF 預測、Optuna study）。
  https://drive.google.com/drive/folders/194Zf0az5YiEWX0vK6aBZ43zSH6yWQZJF
- GitHub：`st930312/airbnb-autoresearch` 分支
  `experiments/review-response-2026-12-13`，交接修正 commit
  `0737ce89381405b6041ce79db721400d883564b1`（本文件 commit 為其後
  分支最新 commit，見分支頁）；main 未動。

## 本次修正結果（Reviewer 最後修正三項）

1. **路徑可攜**：`inference/train_final_model.py`、
   `inference/verify_portable.py`、`scripts/ga_high_autonomy.py`
   移除原 VM 固定路徑，改參數（`--prepared-root`/`--copy-root`/
   `--model-dir`）、環境變數（`AIRBNB_DATA_ROOT`/`AIRBNB_REPO_ROOT`/
   `TRIAL17_MODEL_DIR`）與相對預設（repo 旁 `airbnb-data/`、
   `inference/model/`、repo 根含 `core/`/`scripts/`）。
   已以環境變數在乾淨目錄重跑 `verify_portable.py`，validation
   全集精確重現（上）。
2. **組員接手規格**（`inference/MODEL_CARD.md`）：Drive 下載檔名
   配置表（`trial17_main_model.cbm`→`inference/model/main_model.cbm`
   等 4 檔，缺檔時 predict 直接報錯提示對應）；新房源輸入規格
   （必填 latitude/longitude/room_type、其餘欄型別/範圍/缺值處理、
   detailed 可整組省略走 unmatched、最小範例 CSV）；
   `predict.py` 新增基本輸入驗證（枚舉、數值範圍、rating/bedrooms/
   last_review 格式，逐列一次列出所有問題，exit code 2），
   已實測範例輸入、新房源最小輸入與錯誤輸入。
3. **README ↔ Drive 對應**：README 新增交接修正段；
   MODEL_CARD 新增 Drive 產物 ↔ GitHub 路徑 ↔ 用途對照表
   （模型、程式、文件、特徵 CSV、study/OOF、報告）。
   組員不需原 Agent 環境：git 取程式 + Drive 下載模型改名放入
   `inference/model/` 即可推論（Python ≥3.10、numpy、
   catboost==1.2.10）。

## 復現方式

```bash
# 推論（模型檔依 MODEL_CARD 對照表放入 inference/model/）
cd inference && python predict.py --input example_input.csv
# 重訓（資料根佈局見 MODEL_CARD；或設 AIRBNB_DATA_ROOT/AIRBNB_REPO_ROOT）
python inference/train_final_model.py
python inference/verify_portable.py
```

## 相關連結

- GitHub 分支：https://github.com/st930312/airbnb-autoresearch/tree/experiments/review-response-2026-12-13
- 交接修正 commit：https://github.com/st930312/airbnb-autoresearch/commit/0737ce89381405b6041ce79db721400d883564b1
- Drive：https://drive.google.com/drive/folders/194Zf0az5YiEWX0vK6aBZ43zSH6yWQZJF
- 模型卡/輸入規格/對照表：`inference/MODEL_CARD.md`
- 階段報告：`docs/STAGE_REPORT_2026-12-15.md`

## 尚未解決 / 注意事項

- detailed 欄 vintage 混雜（2019/2026）與存續偏誤；新房源走
  unmatched 路徑，預期誤差與 matched 不同，引用指標須分開。
- 高價房源系統性低估（validation P90–P99 bias 約 −126 USD），
  定價助手應提示不確定性，勿把點估計直接當建議價。
- test 已開封，僅供階段報告，不得用於後續選模；新模型最終確認
  須用新的獨立評估資料。
- 小組共用雲端硬碟由 Reviewer 驗收後統一整理（本交接未更動共用結構）。
