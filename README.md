# Airbnb AutoResearch T0–T2

Python 3.12，Linux。Core 僅使用標準函式庫。從此目錄執行：

```bash
uv run --offline --locked python -m unittest discover -s tests -v
uv run --offline --locked python -m core.smoke /tmp/airbnb-synthetic-run
```

合成執行會寫 metrics、SQLite checkpoint、指紋 manifest，並以還原副本驗證成功結果可從快取重用。輸出目錄必須是新目錄。

資料保管者可在獨立可信環境執行 `python -m core.data RAW.csv SPLIT.csv PRIVATE_OUTPUT`。它驗證既有切割，輸出 train、valid_X、valid_y、test_X、test_y 和 SHA-256 manifest。只將 train/valid_X 授權給候選工作環境。valid_y 由 evaluator 保管，test 另行封存。核心函式介面與本機檔案分目錄本身無法限制同一身分的 Drive 權限。詳見 reports/status.md。

## T3 Benchmark

從持有 `train.csv`、`valid_X.csv`、`valid_y.csv` 與原始拆分 manifest 的可信環境執行。Benchmark 不載入 test 檔。命令需要一個全新的輸出目錄。

```bash
uv sync --locked --extra benchmark
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
timeout -k 5 600 .venv/bin/python -m core.benchmark PRIVATE_OUTPUT B0 RUNS/B0
timeout -k 5 600 .venv/bin/python -m core.benchmark PRIVATE_OUTPUT B1 RUNS/B1-run1
timeout -k 5 600 .venv/bin/python -m core.benchmark PRIVATE_OUTPUT B2 RUNS/B2-run1
```

重現性檢查分別用新目錄各重跑 B1 和 B2 一次。使用單 worker，外層排程限制總時間 45 分鐘。輸出包括指標、版本、input/schema/config/prediction fingerprints、量測及 CatBoost 模型。個別驗證列的標籤與預測不寫入檔案。

## G1/T4 固定單因子批次

Linux 執行環境需具備 `unshare`、`bwrap`、`prlimit` 與可用的 user/network namespaces。沿用 T3 鎖定的依賴。從可信評估環境先執行隔離探針，再使用新的輸出目錄執行預先登記的六次候選訓練：

```bash
uv sync --locked --extra benchmark
.venv/bin/python -m core.t4 PRIVATE_OUTPUT
.venv/bin/python -m core.t4 PRIVATE_OUTPUT --baseline T3_RUNS --output T4_RUNS
```

每次派發前保留單 worker 與固定原料，候選 worker 只收到唯讀 train、valid_X、程式與依賴；可信父程序持有評估標籤。候選程式使用封閉的三個已定義方法，輸出模型與對齊的預測。評估及紀錄由父程序執行。此入口限可信、固定程式的 T4 批次，不啟動任意候選程式、自主搜尋代理或 test 評估。

## T5 bounded feature search

```bash
.venv/bin/python -m core.t5 PREPARED T3_RUNS T5_RUNS --previous T4_RUNS --previous PILOT_R1 --previous PILOT_R2
```

The fixed search archives both MAEs, evaluates at most two generations of six
fits, and stops if a generation improves neither global best MAE by at least
USD 0.10. It ranks non-dominated fronts with crowding distance, then fills up
to two within-branch diversity wild cards. The shortlist is a validation-stage
selection for subsequent ablation and tuning. Candidate training uses the same
isolated worker and trusted evaluator as T4.

## Formal Beam search

```bash
.venv/bin/python -m core.formal_search PREPARED T3_RUNS FORMAL_RUN \
  --previous T4_RUNS --previous PILOT_R1 --previous PILOT_R2 \
  --previous T5_RUNS/generation-1
```

The controller runs 8–12 generations of 20 candidates (10 per branch).
Four isolated workers each train with the locked two-thread configuration.
Every generation keeps its proposed candidates, source fingerprints and
checkpoints. Restart with the same inputs and output directory to reuse
completed worker summaries. A partial worker batch is preserved under an
interrupted-directory suffix before retry.

The archive retains both objectives. The beam keeps overall and high-price
anchors per branch, with remaining positions filled by Pareto front rank and
crowding distance. Candidates use add/drop/swap, same-branch crossover, and
exploration. The controller tracks hypervolume using a fixed USD reference of
(100, 400). A gain below 1 USD² counts toward a three-generation stall, with
an exploratory generation before an early stop. Holdout inputs remain outside
the candidate worker.

## Agent-proposed feature iterations

```bash
.venv/bin/python -m core.agent_cycle PREPARED T3_RUNS AGENT_CYCLE_1 --round 1
.venv/bin/python -m core.agent_cycle PREPARED T3_RUNS AGENT_CYCLE_2 --round 2
```

Each reviewed operator declares its allowed raw columns in
`core/agent_features.py`. The operator receives only those columns, fits on
training data and is transformed with leave-one-out statistics for the training
rows. Validation features use the frozen train state. Round 2 incorporates
agent proposals produced after receiving the actual round 1 aggregate results.
The trusted evaluator stays responsible for labels and scoring.

### Adaptive agent trial manifests

The manifests in `configs/agent_generations/` record the proposed feature
sets, parents, prior observations and hypotheses for eight generations.
Replay an individual generation with:

```bash
.venv/bin/python -m core.agent_generation PREPARED T3_RUNS NEW_OUTPUT configs/agent_generations/01.json
```

The controller executes the reviewed manifest and records the original
proposal and the trusted evaluator's output. The next manifest was drafted
after the proposing agents received the measured prior results. Four
candidates per generation were used for this tranche.

## Paired stay ablation and Inner Loop

Install the locked numerical and tuning dependencies with
`uv sync --locked --extra benchmark --extra tuning`. Run:

```bash
.venv/bin/python -m core.inner_loop paired PREPARED T3_RUNS configs/inner_loop.json PAIRED_OUTPUT
.venv/bin/python -m core.inner_loop tune PREPARED T3_RUNS configs/inner_loop.json TUNING_OUTPUT
```

The paired rerun uses the original CatBoost configuration and reports
paired listing-level error summaries without exporting labels or predictions.
The tuning run gives all ten frozen candidates eight new CatBoost fits each
with multi-objective TPE and four startup draws. It minimizes overall MAE and
P90–P99 MAE, both in USD. SQLite studies and model artifacts remain in the
run directory; the source, inputs, and manifest are fingerprinted. The
worker has no test or validation-label mount.
