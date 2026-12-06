#!/usr/bin/env bash
# Run on the rented GPU box. Usage: bash gpu/run_ensemble.sh [years] [members]
# Smoke test first:  bash gpu/run_ensemble.sh 0.1 2
set -euo pipefail
YEARS=${1:-10}; MEMBERS=${2:-5}
ROOT=${ACE_ROOT:-/workspace/ace2}; OUT=${OUT:-/workspace/runs}; RED=${RED:-/workspace/reduced}
cd "$(dirname "$0")/.."
mkdir -p "$OUT" "$RED"

pip install -q "fme==2026.10.0" huggingface_hub pyyaml netcdf4
# Only the years we need: 2001..2001+YEARS (+1 for the tail), plus the 2001 IC.
LAST=$(python -c "import math;print(2001+math.ceil($YEARS))")
INC=( "ace2_era5_ckpt.tar" "inference_config.yaml" "initial_conditions/ic_2001.nc" )
for y in $(seq 2001 "$LAST"); do INC+=( "forcing_data/forcing_${y}.nc" ); done
python - "$ROOT" "${INC[@]}" <<'PY'
import sys
from huggingface_hub import snapshot_download
snapshot_download("allenai/ACE2-ERA5", local_dir=sys.argv[1], allow_patterns=sys.argv[2:])
PY

python gpu/make_configs.py --root "$ROOT" --out "$OUT" --years "$YEARS" --members "$MEMBERS"
for s in base plus1 plus2; do
  start=$(date +%s)
  python -m fme.ace.inference "$OUT/$s.yaml"
  echo "$s inference seconds: $(( $(date +%s) - start ))" | tee -a "$RED/timings.txt"
  python gpu/reduce.py "$OUT/$s" --scenario "$s" --out "$RED"
  rm -f "$OUT/$s"/*predictions*.nc
done
python - "$ROOT" "$RED" <<'PY'
import sys, numpy as np, xarray as xr
ds = xr.open_dataset(f"{sys.argv[1]}/forcing_data/forcing_2001.nc")
name = next(n for n in ("land_fraction", "land_sea_mask", "LAND") if n in ds)
lf = ds[name]
if "time" in lf.dims: lf = lf.isel(time=0)
np.savez_compressed(f"{sys.argv[2]}/land.npz", land=(lf.values > 0.5).astype("uint8"), lat=ds["lat"].values, lon=ds["lon"].values)
PY
nvidia-smi --query-gpu=name,memory.used --format=csv >> "$RED/timings.txt"
ls -la "$RED"
