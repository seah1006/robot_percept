# M2A 발표용 웹 데모

## 시작
```bash
source ~/work/robot_percept/sim_test/gl_env.sh
PYTHONPATH=$PWD ~/miniforge3/envs/robot_percept/bin/python -m m2a.demo.app --port 5091
```
브라우저에서 `http://127.0.0.1:5091`을 연다. 기본은 로컬 바인드이며 필요한 경우만 `--host 0.0.0.0`을 추가한다. 한 번에 한 에피소드만 실행된다. 시간 제한 180초와 프레임 최대 5 fps는 **임의 지정**이다.

## 중지
포그라운드에서는 `Ctrl+C`, 백그라운드에서는 자신이 시작한 서버 PID에만 `kill <PID>`를 사용한다.

## 문제 해결
- EGL/렌더 오류: 같은 셸에서 `source ~/work/robot_percept/sim_test/gl_env.sh` 후 다시 시작한다.
- 포트 사용 중: `ss -ltnp | grep 5091`로 확인하고 자신이 시작한 서버만 종료한다.
- O3-knn 첫 호출: CPU embedder와 갤러리 준비 때문에 느릴 수 있다. 발표 기본값은 O0이다.
- test seed(90000~90099), dev 범위 밖 seed, `final_test`는 서버와 워커에서 거부한다.

화면 조건: `시뮬레이션 · P-gate(GT 보조 weld 파지 근사) · O0=GT 인식 / O3=렌더 예측 인식`.
