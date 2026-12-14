# r5 E2E 결과

- 상태: [blocked] N≥100 GT 보조 OFF 주결과 미측정. 정책 동결 전 tune 스모크 진행.
- 출처: [시뮬인식]. 어댑터 GT identity/pose 사용0. 제어 기존 grasp 이웃충돌 checker의 GT 기하 참조는 별도 검토 필요.
- 자기테스트: 신규 E2E + 기존 executor 회귀 **41 passed / 7.34s** (measure lock, robot_percept_g0c).
- 미완: Wilson CI 최종수치, 실패원인 집계, 단계 p50/p95, 잘못 집기 비율, GT ON 참고, PNG 갤러리. 결과 파일에서 확정 전 수치를 만들지 않는다.
- tune 원시결과 예정: bench/e2e_r5/trial_1000.json. 재개 명령 notes/e2e_changes.md 참조.
