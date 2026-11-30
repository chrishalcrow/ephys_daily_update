#!/bin/bash

#SBATCH -J plot_data
#SBATCH -p cpu_backfill
#SBATCH --account=aeon_prep_ac
#SBATCH -N 1
#SBATCH --mem 32G
#SBATCH -n 1
#SBATCH -t 0-12:0 
#SBATCH -o logs/plotdata_%j.out
#SBATCH -e logs/plotdata_%j.err

SORTER_NAME="lupin"
PROBE="ProbeB"

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Options:
  --sorter-name NAME    Name of the sorter (default: lupin)
  --probe-name NAME     Name of the probe (default: ProbeB)
  -h, --help            Show this help message and exit
EOF
    exit 0
}

# Parse command-line arguments
while [[ $# -gt 0 ]]; do
    case "$1" in
        --sorter-name)
            SORTER_NAME="$2"
            shift 2
            ;;
        --probe)
            PROBE="$2"
            shift 2
            ;;
        -h|--help)
            usage
            ;;
        *)
            echo "Error: Unknown argument: $1" >&2
            usage
            exit 1
            ;;
    esac
done


set -e

module load uv

cd /ceph/scratch/chalcrow/fromgit/ephys_daily_update
uv run scripts/make_plotting_data.py  --probe $PROBE --sorter_name $SORTER_NAME
