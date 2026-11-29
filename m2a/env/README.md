# m2a 환경 목록

집 PC(AMD RX 7600, ROCm)에서 쓰던 conda 환경 3개를 NVIDIA PC에서 똑같이 만들기 위한 파일이다.
버전은 2026-11-29 집 PC `pip freeze` 그대로 고정했다.

| 환경 이름 | 용도 | 파일 |
|---|---|---|
| `robot_percept` | 시뮬·계획·CPU 인식 (torch 없음, AMD/NVIDIA 공통) | `requirements-sim.txt` |
| `robot_percept_rocm` | GPU 모델 (DINOv2 임베더 등) | `requirements-gpu-cuda.txt` |
| `m2a_lerobot` | ACT/SmolVLA 학습, LeRobot 데이터, PyAV 인코딩 | `requirements-lerobot-cuda.txt` |

## NVIDIA PC에서 설치

```bash
cd ~/work/robot_percept
bash tools/m2a/install_cuda.sh --dry-run   # 실행할 명령 미리 보기
bash tools/m2a/install_cuda.sh             # 3개 전부 (이미 있는 환경은 건너뜀)
bash tools/m2a/install_cuda.sh --envs lerobot
```

- torch는 `2.14.0+cu130`, torchvision은 `0.29.0+cu130` (`notes/constraints/cu130.txt`와 같은 버전). 다른 CUDA는 `CUDA_TAG=cu128 bash ...`처럼 바꿀 수 있지만 검증 안 됨.
- 환경 이름은 코드가 `~/miniforge3/envs/<이름>` 경로를 직접 쓰기 때문에 집 PC와 같게 둔다. `robot_percept_rocm`도 내용은 CUDA다.
- 집 PC와 다른 점: ROCm 패키지와 CPU용 `torchvision==0.25.0+cpu`(ROCm ABI 우회)를 뺐다. NVIDIA에서는 `HSA_ENABLE_DXG_DETECTION`, `LD_LIBRARY_PATH`, `M2A_TORCHVISION_PYTHON_ONLY` 설정이 필요 없다.
- `lerobot==0.4.4`는 더 낮은 torch 상한을 선언해서 `--no-deps`로 설치한다(집 PC와 같은 방식). `pip check` 경고는 그 때문이다.
- 아직 NVIDIA PC에서 실제로 돌려 보지 않았다. 처음 설치할 때 스크립트 끝의 확인 출력(`torch ... cuda ...`)과 스모크 테스트 결과를 확인할 것.
