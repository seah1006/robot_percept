source /home/user/anaconda3/etc/profile.d/conda.sh; conda activate robot_percept_g0c
cd /home/user/work/robot_percept; source sim_test/gl_env.sh; export PYTHONPATH=/home/user/work/robot_percept; export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}
flock -w 900 /tmp/rp_measure.lock flock -w 900 /tmp/rp_gpu.lock timeout 110 python -u bench/verify_msaa/v_replay_static.py > /tmp/v_replay.log 2>&1
echo exit $? >> /tmp/v_replay.log