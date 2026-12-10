# M2A 발표용 웹 데모

## 시작과 종료

```bash
tools/m2a/demo_start.sh
tools/m2a/demo_stop.sh
```

기본 주소는 `http://127.0.0.1:5091`이다. 포트와 호스트는 `--port`, `--host`로 바꿀 수 있다. `/health`가 200을 반환하면 시작 스크립트가 주소와 로그 경로를 출력한다. PID는 `~/m2a_data/demo.pid`, 서버 로그는 `~/m2a_data/logs/demo_<시각>.log`에 남는다. 종료 스크립트는 PID 파일에 기록된 데모 프로세스만 종료한다.

기본은 **seed 10016 · 1단계만 · R9/B1/O0**이다. 빠른 시연 칩은 성공을 사전 확인한 dev 사례로, 전체 dev 성능을 대표하지 않는다. 화면 조건은 **시뮬레이션 · P-gate(GT 보조 weld 파지 근사) · O0=GT 인식 / O3=렌더 예측 인식**이다.

## 발표 전 점검

```bash
flock -w 900 /tmp/rp_measure.lock tools/m2a/demo_check.sh
flock -w 900 /tmp/rp_measure.lock tools/m2a/demo_check.sh --seed 10011
```

점검은 Flask 없이 같은 워커를 실행한다. 작업 성공과 첫 프레임 10초·완료 60초 이내를 모두 충족하면 종료 코드 0이다(두 시간 기준 임의 지정). HTTP 실행은 한 번에 한 에피소드만 동작한다. 웹 워커 시간 제한 180초와 시뮬레이션 기준 최대 5 fps는 기존 값(임의 지정)이다.

## 지시 비교와 기록

같은 seed의 지시 A/B를 해석한 뒤 초기 장면 정답 좌표를 O0와 같은 함수로 기호화한다. B1 행동열과 독립 검증 결과를 나란히 보여준다. 비교는 시뮬레이션이나 스킬 성공을 검증하지 않는다.

웹 실행은 `~/m2a_data/demo_jobs/<job-id>`, 직접 점검은 `~/m2a_data/demo_checks/<실행-id>`에 기록한다. 최신 `frames/front.jpg`, `frames/head.jpg` 외에 순번이 붙은 `frames/seq/{camera}_{seq:05d}.jpg`, `events.jsonl`, 정상 완료 시 `result.json`이 남는다. 취소·타임아웃·예외의 경우 이벤트 및 완료 시점까지의 프레임만 남을 수 있다.

## 렌더 환경

- `M2A_GL_ENV`에 환경 설정 스크립트 경로를 지정하면 그 파일을 사용한다.
- NVIDIA(`nvidia-smi` 발견)는 `MUJOCO_GL=egl`, AMD/WSL은 `sim_test/gl_env.sh`를 사용한다.
- 포트 충돌이 나면 기존 프로세스의 소유를 확인하거나 `--port`로 포트를 바꾼다.
- O3-knn 첫 호출은 CPU embedder와 갤러리 준비 때문에 느릴 수 있다. 발표 기본값은 O0이다.
- dev 범위(10000~10199) 밖 seed와 test/final_test는 데모에서 허용하지 않는다.
