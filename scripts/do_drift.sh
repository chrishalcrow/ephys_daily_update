#!/bin/bash
#SBATCH -J plot_data
#SBATCH -p cpu_backfill
#SBATCH --account=aeon_prep_ac
#SBATCH -N 1
#SBATCH --mem 32G
#SBATCH -n 8
#SBATCH -t 0-12:0 
#SBATCH -o logs/plotdata_%j.out
#SBATCH -e logs/plotdata_%j.err

set -e

module load uv

cd /ceph/scratch/chalcrow/fromgit/ephys_daily_update
uv run scripts/rokas_drift_maps.py
