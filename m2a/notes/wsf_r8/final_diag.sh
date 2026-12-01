#!/usr/bin/env bash
cd $HOME/work/rp_m2a_f5; source $HOME/work/robot_percept/sim_test/gl_env.sh
export PYTHONPATH=$PWD OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
P=$HOME/miniforge3/envs/robot_percept/bin/python
$P $HOME/m2a_tmp/diag_policy.py /home/my/m2a_data/f6_home/act_30k/policy_30000 $HOME/m2a_data/f6_home/dev40_act30k.json --device cpu --episodes-per-part 3 --dev-per-part 10
$P $HOME/m2a_tmp/diag_vision.py /home/my/m2a_data/f6_home/act_30k/policy_30000 $HOME/m2a_data/f6_home/vision_act30k.json
$P $HOME/m2a_tmp/diag_codec.py /home/my/m2a_data/f6_home/act_30k/policy_30000 $HOME/m2a_data/f6_home/codec_act30k.json
cd $HOME/work/robot_percept; $HOME/m2a_tmp/lerobot_py.sh $HOME/m2a_tmp/diag_latent.py /home/my/m2a_data/f6_home/act_30k/policy_30000 $HOME/m2a_data/f6_home/latent_act30k.json 20
echo "### FINAL DIAG DONE"
