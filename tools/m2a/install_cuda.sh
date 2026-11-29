#!/usr/bin/env bash
# m2a 환경을 NVIDIA(CUDA) PC에 새로 만든다. 집 PC(AMD ROCm) 환경과 같은 이름·같은 패키지 버전.
#
#   bash tools/m2a/install_cuda.sh                 # 3개 환경 전부
#   bash tools/m2a/install_cuda.sh --envs sim,lerobot
#   bash tools/m2a/install_cuda.sh --dry-run       # 실행할 명령만 출력
#
# 환경 이름은 코드가 경로를 박아 둔 그대로 쓴다(이름에 rocm이 있어도 내용은 CUDA).
#   sim     -> robot_percept       (시뮬·계획·CPU 인식, torch 없음)   m2a/env/requirements-sim.txt
#   gpu     -> robot_percept_rocm  (DINOv2 임베더 등 GPU 모델)        m2a/env/requirements-gpu-cuda.txt
#   lerobot -> m2a_lerobot         (ACT/SmolVLA 학습, LeRobot)        m2a/env/requirements-lerobot-cuda.txt
# 이미 있는 환경은 건너뛴다(지우거나 덮어쓰지 않음).
set -euo pipefail

CUDA_TAG="${CUDA_TAG:-cu130}"          # notes/constraints/cu130.txt 기준. 다른 태그는 검증 안 됨.
TORCH_VER="2.14.0"
TV_VER="0.29.0"
PY_VER="3.12"
ENVS="sim,gpu,lerobot"
DRY=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --envs) ENVS="$2"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) sed -n 2,13p "$0"; exit 0 ;;
    *) echo "알 수 없는 옵션: $1" >&2; exit 2 ;;
  esac
done

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
REQ="$REPO/m2a/env"

run() { echo "+ $*"; if [[ $DRY -eq 0 ]]; then "$@"; fi; }

# conda 찾기: 이미 켜진 conda > miniforge3 > anaconda3 > miniconda3
CONDA_SH=""
if [[ -n "${CONDA_EXE:-}" ]]; then CONDA_SH="$(dirname "$(dirname "$CONDA_EXE")")/etc/profile.d/conda.sh"; fi
for b in "$HOME/miniforge3" "$HOME/anaconda3" "$HOME/miniconda3"; do
  [[ -f "$CONDA_SH" ]] && break
  CONDA_SH="$b/etc/profile.d/conda.sh"
done
[[ -f "$CONDA_SH" ]] || { echo "conda를 찾지 못했어요. miniforge3를 먼저 설치하세요." >&2; exit 1; }
set +u; source "$CONDA_SH"; set -u
CONDA_BASE="$(conda info --base)"
echo "conda: $CONDA_BASE / CUDA: $CUDA_TAG / torch $TORCH_VER / torchvision $TV_VER"

if command -v nvidia-smi >/dev/null 2>&1; then
  nvidia-smi --query-gpu=name,driver_version --format=csv,noheader || true
elif [[ $DRY -eq 1 ]]; then
  echo "경고: nvidia-smi 없음 (dry-run이라 계속)"
else
  echo "nvidia-smi가 없어요. NVIDIA 드라이버(WSL이면 Windows용 드라이버)를 먼저 설치하세요." >&2; exit 1
fi

install_env() {  # $1=env 이름  $2=requirements 파일  $3=torch 여부(1/0)
  local name="$1" req="$2" with_torch="$3"
  local prefix="$CONDA_BASE/envs/$name" py
  py="$prefix/bin/python"
  echo; echo "=== $name"
  if [[ -x "$py" ]]; then
    echo "이미 있음 -> 건너뜀. 새로 만들려면 직접 'conda env remove -n $name' 후 다시 실행."
    return 0
  fi
  [[ -f "$req" ]] || { echo "파일 없음: $req" >&2; exit 1; }
  # anaconda 기본 채널 약관 문제를 피하려고 conda-forge만 사용
  run conda create -y -n "$name" -c conda-forge --override-channels "python=$PY_VER" pip
  if [[ "$with_torch" == 1 ]]; then
    run "$py" -m pip install --index-url "https://download.pytorch.org/whl/$CUDA_TAG" \
      "torch==$TORCH_VER+$CUDA_TAG" "torchvision==$TV_VER+$CUDA_TAG"
  fi
  # 집 PC freeze 그대로(의존성 재해석 없이). torch 의존성은 위 단계에서 이미 설치됨.
  run "$py" -m pip install --no-deps -r "$req"
  echo "--- pip check (lerobot의 torch 상한 경고는 집 PC와 같은 상태라 무시해도 됨)"
  if [[ $DRY -eq 0 ]]; then "$py" -m pip check || true; fi
}

verify_env() {  # 설치 직후 간단 확인
  local name="$1" code="$2" py="$CONDA_BASE/envs/$1/bin/python"
  [[ $DRY -eq 1 ]] && { echo "+ $py -c <$name 확인>"; return 0; }
  [[ -x "$py" ]] || return 0
  echo "--- $name 확인"; "$py" -c "$code"
}

TORCH_CHECK='import torch; assert torch.version.cuda and torch.cuda.is_available(), "CUDA torch 아님 또는 GPU 안 보임"; print("torch", torch.__version__, "cuda", torch.version.cuda, torch.cuda.get_device_name(0))'

IFS=',' read -ra SEL <<< "$ENVS"
for e in "${SEL[@]}"; do
  case "$e" in
    sim)
      install_env robot_percept "$REQ/requirements-sim.txt" 0
      verify_env robot_percept 'import mujoco, open3d, cv2, numpy; print("mujoco", mujoco.__version__, "numpy", numpy.__version__)' ;;
    gpu)
      install_env robot_percept_rocm "$REQ/requirements-gpu-cuda.txt" 1
      verify_env robot_percept_rocm "$TORCH_CHECK; import transformers; print('transformers', transformers.__version__)" ;;
    lerobot)
      install_env m2a_lerobot "$REQ/requirements-lerobot-cuda.txt" 1
      verify_env m2a_lerobot "$TORCH_CHECK; import torchvision, lerobot, av; print('torchvision', torchvision.__version__, 'av', av.__version__)" ;;
    *) echo "알 수 없는 환경: $e (sim, gpu, lerobot 중에서)" >&2; exit 2 ;;
  esac
done

echo
echo "=== 남은 확인"
if [[ "$CONDA_BASE" != "$HOME/miniforge3" ]]; then
  echo "* 코드가 ~/miniforge3/envs/... 경로를 직접 씀(m2a/run/embed_server.py, m2a/viz/record_episode.py 등)."
  echo "  ~/miniforge3가 없다면 아래처럼 연결하면 됨:"
  echo "    mkdir -p ~/miniforge3/envs && for n in robot_percept robot_percept_rocm m2a_lerobot; do ln -sfn $CONDA_BASE/envs/\$n ~/miniforge3/envs/\$n; done"
fi
echo "* NVIDIA에서는 HSA_ENABLE_DXG_DETECTION, M2A_TORCHVISION_PYTHON_ONLY 설정 필요 없음(AMD 전용 우회)."
echo "* WSL에서 MuJoCo 렌더: sim_test/gl_env.sh의 MESA_D3D12_DEFAULT_ADAPTER_NAME을 NVIDIA로(로컬 전용 파일)."
echo "* 스모크 테스트: cd $REPO && $CONDA_BASE/envs/m2a_lerobot/bin/python -m pytest --import-mode=importlib -p no:cacheprovider -q tests/m2a/test_d_schema.py"
