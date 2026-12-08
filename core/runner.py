import os
import resource
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Budget:
    max_trials: int
    trial_timeout: float
    total_walltime: float
    max_cpu_threads: int
    max_workers: int
    memory_bytes: int
    disk_bytes: int
    phase_allocation: dict

    def __post_init__(self):
        from math import isfinite

        limits = (self.max_trials, self.trial_timeout, self.total_walltime,
                  self.max_cpu_threads, self.max_workers, self.memory_bytes, self.disk_bytes)
        if not all(isfinite(limit) and limit > 0 for limit in limits) or self.max_workers != 1:
            raise ValueError("finite positive limits and serial execution required")
        if not self.phase_allocation or any(type(n) is not int or n <= 0 for n in self.phase_allocation.values()):
            raise ValueError("positive phase allocations required")


def run_command(command, budget, *, workdir, remaining):
    # Only invoked for trusted, fixed worker commands. Resource limits here
    # constrain one process, and do not provide operator isolation.
    def limit_resources():
        resource.setrlimit(resource.RLIMIT_AS, (budget.memory_bytes, budget.memory_bytes))
        resource.setrlimit(resource.RLIMIT_FSIZE, (budget.disk_bytes, budget.disk_bytes))

    env = dict(os.environ)
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        env[key] = str(budget.max_cpu_threads)
    with subprocess.Popen(command, cwd=workdir, env=env, preexec_fn=limit_resources,
                          start_new_session=True, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL) as process:
        try:
            return process.wait(timeout=min(remaining, budget.trial_timeout))
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise


def dispatch(archive, budget, trial, key, phase, command, collect, workdir, *, metadata=None):
    if not isinstance(budget, Budget):
        raise ValueError("explicit budget required")
    events = archive.events()
    attempts = [payload for _, status, payload in events if status == "running"]
    if any(existing == trial for existing, _, _ in events):
        raise ValueError("trial attempt ID already used")
    payload = {**(metadata or {}), "cache_key": key, "phase": phase}
    if cached := archive.cached(key):
        archive.emit(trial, "cache_hit", {**payload, "source": cached[0]})
        return cached[1]
    start = min((entry["started"] for entry in attempts), default=time.time())
    remaining = budget.total_walltime - (time.time() - start)
    usage = sum(path.stat().st_size for path in Path(workdir).rglob("*") if path.is_file())
    if (len(attempts) >= budget.max_trials or remaining <= 0 or usage >= budget.disk_bytes
            or sum(entry["phase"] == phase for entry in attempts) >= budget.phase_allocation.get(phase, 0)):
        raise RuntimeError("dispatch budget exhausted or phase unavailable")
    started = time.time()
    archive.emit(trial, "running", {**payload, "started": started})
    status = "failed"
    try:
        if run_command(command, budget, workdir=workdir, remaining=remaining):
            raise RuntimeError("worker returned a nonzero exit code")
        metrics = collect()
        if not metrics.get("search_eligible"):
            raise ValueError("second objective undefined")
        payload["metrics"] = metrics
        status = "completed"
        return metrics
    except subprocess.TimeoutExpired:
        status = "timeout"
        raise
    except Exception as error:
        payload["error"] = type(error).__name__
        raise
    finally:
        archive.emit(trial, status, {**payload, "duration": time.time() - started})
