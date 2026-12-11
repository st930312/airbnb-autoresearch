# Q16 exploration-first experiment

Use a trusted preparer to supply the original fingerprinted train.csv, valid_X.csv,
valid_y.csv and baseline B1.json / B2.json in a directory outside the repository.
The isolated worker receives only read-only train.csv and valid_X.csv. The fixed
trusted evaluator is the only process that scores against validation labels.
The final test is outside this protocol. Use the G20 benchmark lockfile and
`uv sync --locked --extra benchmark`.

```sh
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m core.exploration_run PREPARED WORK/run WORK/diagnostic.json
.venv/bin/python -m core.exploration_driver PREPARED WORK
```

The diagnostic plan specifies each fold of B2, G20-06 and G01-02. At the pilot
stage the driver creates and preserves an OOF diagnostic summary and the
subsequent trial manifests. Existing manifests remain authoritative on resume.
The event stream counts an allocation when a trial starts, including failures;
the one-time diagnostic-to-pilot context transition preserves the original
fingerprints. Trial IDs and events are append-only. Each terminal attempt writes
a SQLite backup verified against its manifest. For delivery exclude prepared
inputs and per-row worker payloads; use aggregate metrics, versioned plans,
and the verified aggregate checkpoint files.

Fixed evaluator: `core/evaluate.py`. CatBoost configuration, full data
fingerprint, two validation objectives and the threshold protocol are unchanged.
Q16 target modes inverse-map each prediction to USD before evaluation.
