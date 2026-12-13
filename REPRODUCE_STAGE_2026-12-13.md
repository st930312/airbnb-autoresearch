# 階段重現說明（2026-12-13）

NYC Airbnb 2024 每晚刊登價預測。本分支 `experiments/stage-2026-12-13` 從
`experiments/h1-bath-privacy`（abd4910）開出，歸檔 H1/H2 operator、Optuna 100×10
driver、最佳參數與重現步驟。`main` 是凍結基準，未更動。validation only，
**test 未開封**，不得用 test 挑選。

## 環境版本（實際跑出結果的環境）

- Python 3.12.3
- catboost 1.2.10、optuna 4.6.0、numpy 2.5.5、scipy 1.18.1
- 注意：`pip install ".[benchmark,tuning]"` 會因 setuptools flat-layout 同時發現
  `core` 與 `configs` 而失敗；實際作法是建 venv 後直接裝
  `catboost==1.2.10` 與 `optuna[benchmark]==4.6.0`。

## 資料與指紋

原始資料 `new_york_listings_2024.csv`（20,758 筆、22 欄）與 `split_ids.csv`
不在 git 內（Drive 保存）。split：train 14,531 / valid 3,111 / test 3,111 /
excluded 5（價格異常）。prepare 後 manifest SHA-256：

- raw: `f36152cb80f24e8ab321f7d66de56d3cee29c5879adeb340237aa0826963fafd`
- split: `be7967f139b97bef8db2e021ea4ab36e8c6cc5299bf3eeecb5df8fafb39bf09e`
- train.csv: `3146d11d4d09d330aa6f98457fee8b50820a393ba49e2b424fc0ea3445f3e1ca`
- valid_X.csv: `53f2cb3c6213ea4d54d31094b3da8759b76595c1cebcaf059a127da1fde48dbd`
- valid_y.csv: `f2c804edfdb16e217ff39602fcb225a7247d1c96a3f67771ad2137eab62b52ad`
- test_X.csv: `f47ea90816dd16b8d5606059bb09a9e10283254f5e4d17ffe5da890e5153744e`
- test_y.csv: `6ac2411e346464b05ed3412d5e515a0d07cb6dcfd4194e21a7d37ba5be50e427`

train 價格門檻 P50/P90/P99 = 125 / 306 / 999 美元。雙目標：validation 整體
MAE 與 P90–P99 高價 MAE（n=286），另報 RMSE、R²。

## 重現步驟

1. checkout 本分支，建 venv 裝上列版本。
2. 用 `core/data.py prepare` 由 raw CSV + split_ids.csv 生成 prepared/
   （注意：輸出目錄不可事先建立，prepare 會自己建，事先 mkdir 會
   FileExistsError）。核對 manifest hash 與上表一致。
3. 單元測試：`python -m unittest discover`（本分支應 31/31 通過）。
4. H1/H2 OOF（train only，不碰 valid/test）：
   `AIRBNB_REPO=<checkout> AIRBNB_PREPARED=<prepared> AIRBNB_WORK=<work> python scripts/h1_h2_oof.py`
5. Optuna 100×10：`python scripts/run_optuna100.py`（路徑同上用環境變數）。
   串行跑、可續跑（sqlite checkpoint）；`OPTUNA100_CHUNK_SECS` 可限制每段
   前景運行時間，段落結束印 CHUNK EXIT，全部完成才印 ALL DONE。
   最佳參數已抽到 `configs/optuna100_best.json`，同候選/資料/loss 可直接
   重用，不必重搜。

## 無沙箱偏差（重要）

原 protocol 用 `core/t4.py` 的 `unshare -Urn bwrap --proc /proc` 隔離 worker。
跑實驗的 VM 因 seccomp 擋住新 user namespace 掛 /proc（驗證三次），使用者
2026-12-11 同意不建立 sandbox 直接跑。因此配對消融、Optuna、E1–E3、H1/H2
validation 與 Optuna 100×10 都是**無沙箱重現，不是符合 protocol 的沙箱重現**：
隔離沒有執行，valid_y/test 在硬碟上讀得到（worker 程式只讀 train 與
valid_X）。本分支的 `core/t4.py` 保持原 protocol 版本未覆蓋；本地 shim 以
patch 形式保存在 `docs/no_sandbox_t4.patch`，僅供本地重現，套用前請理解
上述偏差。在 unshare/bwrap 可用的環境（如原 Colab）應跑原版 sandbox。

其他偏差：原 Optuna 80 次改串行（並行會 timeout 且 /output 路徑打架）；
E2-G05-10/11/12 因機器重開未跑（最佳結果不受影響）；Optuna 100×10 中途改
條件式搜尋空間、後六組 warm start、MAE-loss 為改 protocol 另排，詳見
Drive 上的 OPTUNA_100_REPORT.md 與 STAGE_CONCLUSION_2026-12-13.md。

## 歸檔慣例

GitHub 只放程式碼與設定；報告（Markdown）在 Drive「Airbnb AutoResearch」
資料夾；model.cbm、預測集、study.sqlite、原始 CSV 留在本地，不進 git、
不上傳 Drive。
