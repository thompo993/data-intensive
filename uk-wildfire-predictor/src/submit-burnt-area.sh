#!/bin/bash
# ======================
# submit_burnt_area
# ======================
#SBATCH --job-name=bt_gb_wildfire_get_burnt_area
#SBATCH --partition=teach_cpu
#SBATCH --account=phys040684
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=1
#SBATCH --time=00:10:00
#SBATCH --mem=4G
#SBATCH --output=secrets/logs/job_%j_%x.out
#SBATCH --error=secrets/logs/job_%j_%x.err

source ~/initMamba.sh
eval "$(mamba shell hook --shell bash)"
mamba activate uk-wildfire-predictor
cd "$SLURM_SUBMIT_DIR"


echo "Determining Burnt Area:"
python src/percent_burnt.py