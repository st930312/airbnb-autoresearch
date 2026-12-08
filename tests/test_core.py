import csv
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from core.data import COLUMNS, prepare
from core.evaluate import convert, evaluate, thresholds
from core.pareto import crowding, fronts
from core.pipeline import fit_transform
from core.registry import Operator, Registry, cache_key
from core.runner import Budget, dispatch
from core.smoke import smoke
from core.storage import Archive, verify


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_metrics_and_boundaries(self):
        y = list(zip("abcd", [1, 2, 3, 4]))
        result = evaluate(y, list(reversed(list(zip("abcd", [2, 0, 6, 0])))), (2, 3, 4), "raw", {})
        self.assertEqual(result["overall"], dict(n=4, mae=2.5, rmse=math.sqrt(7.5), r2=-5, bias=-.5))
        self.assertEqual([g["n"] for g in result["groups"].values()], [1, 1, 1, 1])
        self.assertEqual(result["groups"]["p90_p99"]["mae"], 3)
        self.assertEqual(thresholds([0, 100]), (50, 90, 99))
        empty = evaluate([("a", 1)], [("a", 1)], (2, 2, 2), "raw", {})
        self.assertIsNone(empty["overall"]["r2"])
        self.assertIsNone(empty["groups"]["p90_p99"]["mae"])
        self.assertFalse(empty["search_eligible"])

    def test_predictions_and_inverse(self):
        for bad in ([("a", 2), ("a", 2)], [], [("b", 2)], [("a", math.inf)]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                evaluate([("a", 2)], bad, (1, 2, 3), "raw", {})
        self.assertAlmostEqual(convert(convert([42], "log1p"), "log1p", inverse=True)[0], 42)
        with self.assertRaises(ValueError):
            convert([1e4], "log1p", inverse=True)

    def test_split_output_and_reject_duplicates(self):
        def write(path, fields, rows):
            with path.open("w", newline="", encoding="utf-8-sig") as stream:
                writer = csv.writer(stream)
                writer.writerow(fields)
                writer.writerows(rows)

        raw, split = self.root / "raw.csv", self.root / "split.csv"
        parts = ["train", "valid", "test", "excluded"]
        rows = [["0" + str(i)] + ["10" if c == "price" else "" for c in COLUMNS[1:]] for i in range(4)]
        write(raw, COLUMNS, rows)
        write(split, ["id", "split", "note"], [[row[0], part, ""] for row, part in zip(rows, parts)])
        expected = dict.fromkeys(parts, 1)
        prepared = self.root / "prepared"
        self.assertEqual(prepare(raw, split, prepared, expected)["counts"], expected)
        self.assertNotIn("price", (prepared / "valid_X.csv").read_text().splitlines()[0].split(","))
        self.assertEqual((prepared / "valid_y.csv").read_text(), "id,price\n01,10\n")
        write(raw, COLUMNS, rows + rows[:1])
        with self.assertRaises(ValueError):
            prepare(raw, split, self.root / "other", expected)

    def test_registry_and_pipeline(self):
        class Offset:
            def __init__(self, offset):
                self.offset = offset

            def fit(self, train):
                self.center = train["train"]["x"]
                assert list(train) == ["train"]

            def transform(self, rows):
                return {key: {**row, "z": row["x"] - self.center + self.offset} for key, row in rows.items()}

            def state(self):
                return {"center": self.center}

        registry = Registry()
        registry.register(("offset", 1), Operator("scalar", "code", ("x",), ("z",),
                                                   {"offset": (int, 0, 3)}, Offset))
        spec = {"id": "offset", "version": 1, "params": {"offset": 2}}
        genome = {"schema_version": 1, "target": {"type": "raw", "params": {}}, "operators": [spec]}
        resolved = registry.resolve(genome, {"x"})
        train, valid = {"train": {"x": 10}}, {"valid": {"x": 20}}
        self.assertEqual(fit_transform(resolved, train, {"train": 3}, valid)[1]["valid"]["z"], 12)
        for bad in ({"offset": 4}, {"offset": True}, {"offset": None}):
            with self.assertRaises(ValueError):
                registry.resolve({**genome, "operators": [{**spec, "params": bad}]}, {"x"})
        with self.assertRaises(ValueError):
            registry.resolve(genome, {"price"})
        with self.assertRaises(ValueError):
            registry.resolve({**genome, "operators": [spec, spec]}, {"x"})
        with self.assertRaises(ValueError):
            fit_transform(resolved, train, {"valid": 3}, valid)
        with self.assertRaises(ValueError):
            fit_transform(resolved, train, {"train": 3}, train)
        with self.assertRaisesRegex(ValueError, "OOF"):
            fit_transform([(Operator("z", "code", (), (), {}, Offset, needs_y=True), {"offset": 0})],
                          train, {"train": 3}, valid)

    def test_cache_invalidation(self):
        context = dict(genome={}, code_hashes=[], model={}, protocol="p", data="d", split="s",
                       environment="e", seed=42, stage="baseline", fold=None)
        for field, value in context.items():
            with self.subTest(field=field):
                self.assertNotEqual(cache_key(**context), cache_key(**{**context, field: [value]}))
        self.assertEqual(cache_key(**context), cache_key(**dict(reversed(list(context.items())))))

    def test_crowding_tie_and_dominance(self):
        points = {"a": (1, 5), "b": (3, 3), "c": (5, 1), "d": (4, 4), "e": (1, 5)}
        self.assertEqual(fronts(points), [["a", "b", "c", "e"], ["d"]])
        self.assertEqual(crowding({key: points[key] for key in ("a", "b", "c", "e")}), ["a", "c", "e", "b"])
        self.assertEqual(crowding({"b": (1, 1), "a": (1, 1)}), ["a", "b"])

    def test_resume_interrupted_and_checksum(self):
        archive = Archive(self.root / "live.sqlite")
        self.addCleanup(archive.db.close)
        archive.emit("a", "running", {"cache_key": "key"}, state={"queue": ["next"]})
        checkpoint = archive.checkpoint(self.root, "cp", context={"env": "x"})
        self.assertEqual(verify(checkpoint, {"env": "x"})["context"], {"env": "x"})
        shutil.copyfile(checkpoint / "archive.sqlite", self.root / "restored.sqlite")
        restored = Archive(self.root / "restored.sqlite")
        self.addCleanup(restored.db.close)
        self.assertEqual(restored.reconcile(), {"queue": ["next"]})
        self.assertEqual([status for _, status, _ in restored.events()], ["running", "interrupted"])
        self.assertIsNone(restored.cached("key"))
        (checkpoint / "archive.sqlite").write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            verify(checkpoint, {"env": "x"})

    def test_timeout_and_budget(self):
        archive = Archive(self.root / "live.sqlite")
        self.addCleanup(archive.db.close)
        budget = Budget(1, .1, 3, 1, 1, 256 * 1024**2, 1024**2, {"smoke": 1})
        with self.assertRaises(subprocess.TimeoutExpired):
            dispatch(archive, budget, "a", "key", "smoke",
                     [sys.executable, "-c", "import time; time.sleep(10)"], lambda: None, self.root)
        self.assertEqual(archive.events()[-1][1], "timeout")
        self.assertIsNone(archive.cached("key"))
        with self.assertRaises(RuntimeError):
            dispatch(archive, budget, "b", "key", "smoke", [], lambda: None, self.root)

    def test_integrated_restore(self):
        self.assertEqual(smoke(self.root / "run")["restore"], "cache hit")
