# V-F5 검토 (읽기 전용)
판정: 수정 필요 (치명적 정의 불일치는 없음, 운영/무결성 보강 필요)

OK: (1) 부품·100개·right·P-gate·10Hz·train 0-4999 (round3 --end 4999, replay case_for train). 게이트 8/10 (replay_f3.py:80 wins*5>=valid*4, 부품별 10개). (2) require_gate가 convert/cache/train/eval 앞에서 호출, test_f_lab 검증. (3) validate_existing: 손상 NPZ 격리, shape/finite/메타 검사, 테스트 있음. (5) train_act.py 128-129 dtype fp32 하드코딩, 설정 F4와 동일. (6) eval_f3 장면 쌍체(seed,digest), wilson, 쌍체 부트스트랩 10000. (8) dev 10000-10199 vs train 0-4999 비중복.

결함:
- 중간 pipeline_lab.py:104,135 provenance가 HEAD ef486e0만 기록. 작업트리 round3/recorder/collect_targets.py는 수정·미커밋 상태, 그 해시가 기록 안 됨(driver_sha256은 pipeline_lab.py만). 제안: git diff 해시 또는 의존 모듈 SHA256, dirty 플래그 기록.
- 중간 :161 학습 완료 판정이 아무 로그의 '"completed": true' 문자열. 다른 설정/데이터 재생성 이전 로그도 통과. 제안: 로그/정책 폴더의 m2a_run.json 의 steps·batch·chunk·gate 마커 시각과 대조.
- 중간 :57-60 require_gate가 gate_*.summary.json만 확인. 게이트 후 격리·재수집으로 absolute가 바뀌어도 stale, spool 400개/dangling symlink(:117-121) 미검증(개별 단계 실행 시). 제안: gate.json 마커 + absolute 파일 목록 해시 비교.
- 중간 :176 dev 한 장면(IK+ACT+Smol+프로브 4종)을 timeout 285로 제한; 초과 시 exit 124→check=True 로 파이프라인 정지, 재시도해도 동일. 제안: 프로브 장면은 별도 호출/timeout 상향 후 재시도 로직.
- 중간 :156-157 MemoryMax 7G 상향은 M2A_F5_UNIT 환경변수에 의존(.sh 에는 없음). 현재 유닛은 설정돼 있으나 아니면 조용히 건너뜀. 제안: 환경변수 없으면 경고/실패. 또 학습은 rp_measure.lock 미취득(:37) 확인 필요.
- 낮음 :13,:150 갤러리는 robot_percept_rocm 으로 실행(2080 SUPER=CUDA). 해당 env가 CUDA 동작하는지 확인 필요(없으면 gallery 단계 실패).
- 낮음 :63-88 validate_existing 이 raw의 action_encoding·target_part·scene_digest 미검사, 전체 프레임 로드로 느림. migrate(replay_f3.py:24) 는 기존 dest 파일을 재검증 없이 건너뜀(절반 쓰인 건 .tmp라 안전).
- 낮음 :17 CONFIG gate_minimum 은 문서용(미사용). 집PC 비교표는 보고서에 있으나 값 미채움(진행중).
상태: m2a-f5-resume 실행 중, 무결성 단계 완료(5개 정상, P03/00123 격리). 이전 10:48 시도는 allow_pickle ValueError로 종료되어 이후 코드에서 ValueError를 격리하도록 수정됨.
