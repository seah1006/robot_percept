#!/usr/bin/env bash
P=$HOME/miniforge3/envs/m2a_lerobot
export HSA_ENABLE_DXG_DETECTION=1 LD_LIBRARY_PATH="$P/lib" M2A_TORCHVISION_PYTHON_ONLY=1 OMP_NUM_THREADS=2 HF_HUB_OFFLINE=1
exec $P/bin/python "$@"
