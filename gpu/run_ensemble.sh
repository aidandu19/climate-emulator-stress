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
nvidia-smi --query-gpu=name,memory.used --format=csv >> "$RED/timings.txt"
ls -la "$RED"
