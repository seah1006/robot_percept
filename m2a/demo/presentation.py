"""Shared defaults and display labels for the local demo."""

DEFAULT_SEED = 10013
DEFAULT_INSTRUCTION = '1단계만'
DEFAULT_SKILL = 'R9'
DEFAULT_CONFIG = 'B1'
DEFAULT_PERCEPTION = 'O0'
COMPARE_EXAMPLE = (DEFAULT_INSTRUCTION, '왼쪽 트레이 쓰지 마')

REASON_KO = {
    'GRASP_SLIP': '파지 중 미끄러짐',
    'IK_FAIL': '역기구학 해 없음',
    'COLLISION': '충돌',
    'PLAN_VIOLATION': '지시 제약으로 계획 불가',
    'LANG_MISPARSE': '지시 해석 실패',
    'PERCEPT_MISS': '인식 누락',
    'LIFT_SHORT': '들어올림 부족',
    'TIMEOUT': '시간 초과',
    'MISID': '다른 부품으로 오인식',
    'FALSE_COMPLETION': '실제 목표를 충족하지 못했지만 완료로 보고',
    'HANDOVER_UNSUPPORTED': '팔 사이 직접 전달 미지원',
    'WORKER_CRASH': '워커 실행 중 예외 발생',
    'WORKER_EXIT': '워커가 결과 없이 종료됨',
    'OK': '정상 처리',
}
