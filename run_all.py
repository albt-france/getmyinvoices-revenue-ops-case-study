"""Re-run the whole case study, in order, and stop at the first error.
    pip install -r requirements.txt
    python run_all.py              # uses data/public/ (derived public tables, in the repository)
    python run_all.py --collect    # also re-collects the public sources (polite, cached in data/raw/http/)

Order: public data (cache) -> simulation (seed 42) -> SQL + tests -> churn model -> comparison with the hidden truth
-> key numbers -> data-quality monitor (main tool) -> dashboard -> PDF -> notebook.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}


def run(args: list[str], expect: int = 0, cwd: Path = ROOT) -> None:
    label = " ".join(a if not a.startswith(str(ROOT)) else Path(a).name for a in args[1:])
    print(f"-> {label}", flush=True)
    code = subprocess.run(args, cwd=cwd, env=ENV).returncode
    if code != expect:
        sys.exit(f"STOP: '{label}' returned {code}, expected {expect}")


def main() -> None:
    collect = "--collect" in sys.argv or (ROOT / "data" / "raw" / "http").exists()
    if collect:
        run([PY, "src/collect_public.py"])
    else:
        print("-> public data: using data/public/ (pass --collect to re-download the sources)")
    run([PY, "src/simulate_revops.py"])
    run([PY, "src/run_sql.py"])
    run([PY, "src/churn_model.py"])
    run([PY, "src/compare_truth.py"])
    run([PY, "src/key_numbers.py"])
    # main tool: the monitor must FAIL on the raw billing export (E3 detected, exit code 1) and PASS after the fix
    run([PY, "src/dq_monitor.py", "--stage", "raw"], expect=1)
    run([PY, "src/dq_monitor.py", "--stage", "fixed"], expect=0)
    run([PY, "src/build_dashboard.py"])
    run([PY, "src/build_pdf.py"])
    run([PY, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute", "--inplace", "getmyinvoices_revops.ipynb"], cwd=ROOT / "notebooks")
    print("done: site/report/, site/dashboard/, data/output/, outputs/dq_status.json, notebooks/ refreshed")


if __name__ == "__main__":
    main()
