"""Write one ACE2 inference config per warming scenario.

Experiment: AMIP-style SST-warming sensitivity runs. Every scenario uses the
same observed 2001-2010 forcing and the same initial conditions; the only
change is a uniform SST offset over ocean cells (fme's built-in "constant"
perturbation). Ensemble members are initial conditions one day apart, which
chaos decorrelates within weeks, so they sample internal variability.

These are sensitivity experiments, not projections: ACE2 was trained on
1940-2020 ERA5, so +2 C SST sits at the edge of its training range. That
caveat is part of the story (see docs/DESIGN_DECISIONS.md).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import yaml

SCENARIOS = {"base": 0.0, "plus1": 1.0, "plus2": 2.0}


def config(root: Path, name: str, dsst: float, years: int, members: int, out: Path) -> dict:
    cfg = {
        "experiment_dir": str(out / name),
        "n_forward_steps": int(years * 365.25 * 4),
        "forward_steps_in_memory": 50,
        "checkpoint_path": str(root / "ace2_era5_ckpt.tar"),
        "logging": {"log_to_screen": True, "log_to_wandb": False, "log_to_file": True, "project": "ace"},
        "initial_condition": {
            "path": str(root / "initial_conditions" / "ic_2001.nc"),
            "start_indices": {"times": [f"2001-01-{d:02d}T00:00:00" for d in range(1, members + 1)]},
        },
        "forcing_loader": {
            "dataset": {"data_path": str(root / "forcing_data")},
            "num_data_workers": 4,
        },
        "data_writer": {
            "save_prediction_files": True,
            "save_monthly_files": False,
            "names": ["TMP2m", "PRATEsfc"],
        },
    }
    if dsst:
        cfg["forcing_loader"]["perturbations"] = {
            "sst": [{"type": "constant", "config": {"amplitude": dsst}}]
        }
    return cfg


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True, help="local copy of allenai/ACE2-ERA5")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--years", type=float, default=10)
    ap.add_argument("--members", type=int, default=5)
    ap.add_argument("--scenarios", default=",".join(SCENARIOS))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for name in a.scenarios.split(","):
        p = a.out / f"{name}.yaml"
        p.write_text(yaml.safe_dump(config(a.root, name, SCENARIOS[name], a.years, a.members, a.out)))
        print(p)


if __name__ == "__main__":
    main()
