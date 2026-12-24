"""Build the dbt tables and read them back."""

import json
import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pandas as pd

PROJECT = Path(__file__).resolve().parents[2] / "warehouse"


def build(store: Path) -> list[str]:
    """Run every seed, model, snapshot and test. Returns the tests that warned.

    Raises if any test fails.
    """
    store = Path(store).resolve()
    env = {**os.environ, "LABEL_TRUST_DB": (store / "warehouse.duckdb").as_posix()}
    dbt = Path(sys.executable).with_name("dbt.exe" if os.name == "nt" else "dbt")
    result = subprocess.run(
        [str(dbt), "build", "--profiles-dir", ".", "--vars",
         f"{{store: '{store.as_posix()}'}}"],
        cwd=PROJECT, env=env, capture_output=True, text=True, encoding="utf-8",
        errors="replace")
    (store / "dbt.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise RuntimeError("dbt build failed:\n" + result.stdout[-3000:])
    outcome = json.loads((PROJECT / "target" / "run_results.json").read_text(encoding="utf-8"))
    return [test["unique_id"] for test in outcome["results"] if test["status"] == "warn"]


def read(store: Path, query: str) -> pd.DataFrame:
    with duckdb.connect(str(Path(store) / "warehouse.duckdb"), read_only=True) as db:
        return db.execute(query).df()


if __name__ == "__main__":
    for test in build(Path("data/store")):
        # GitHub shows lines that start like this on the run's front page.
        print(f"::warning::{test} found something new, see dbt.log")
    print(read(Path("data/store"), """
        select kind, outcome, count(*) as objects, median(nights) as median_nights
        from mart_object_history group by all order by all""").to_string(index=False))
