"""Private, append-only DDS call ledger. Costs are estimates, not billing data.

A reserved call counts immediately, including failures/crashes. Completion is a
second event for that call. No request text, images, exception text or tokens
are accepted by the ledger. POSIX flock makes daily reservations process-safe.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal, InvalidOperation
import fcntl
import json
import math
import os
from pathlib import Path
import time
import uuid

from perception.gdino15_api import MODEL, resolve_model
from perception.state_paths import guard_test_path


DEFAULT_DAILY_CAP = 50


class DailyCapExceeded(RuntimeError):
    pass


def _money(name):
    value = os.getenv(name, '').strip()
    if not value:
        return None
    try:
        result = Decimal(value)
        if not result.is_finite() or result < 0:
            raise ValueError(name)
        return result
    except InvalidOperation:
        raise ValueError(name) from None


class DDSUsage:
    def __init__(self, path=None, *, clock=None, fetch_balance=None):
        self.path = guard_test_path(path or os.getenv('RP_DDS_USAGE_PATH') or '~/.local/state/robot_percept/dds_usage.jsonl')
        self.clock = clock or (lambda: datetime.now().astimezone())
        self.balance_fetcher = fetch_balance

    @contextmanager
    def _locked(self):
        guard_test_path(self.path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'a+', encoding='utf-8') as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            os.fchmod(stream.fileno(), 0o600)
            try:
                yield stream
            finally:
                fcntl.flock(stream, fcntl.LOCK_UN)

    @staticmethod
    def _rows(stream):
        stream.seek(0)
        return [json.loads(line) for line in stream if line.strip()]

    @staticmethod
    def _append(stream, row):
        stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())

    @staticmethod
    def daily_cap():
        raw = os.getenv('RP_DDS_DAILY_CAP', '').strip()
        if not raw:
            return DEFAULT_DAILY_CAP
        if not raw.isascii() or not raw.isdigit():
            raise ValueError('RP_DDS_DAILY_CAP')
        return int(raw)

    def reserve(self, model=MODEL):
        # Allowlist model labels; never store arbitrary caller strings/secrets.
        if model != MODEL and model != resolve_model('edge'):
            raise ValueError('model')
        now = self.clock()
        with self._locked() as stream:
            calls = [r for r in self._rows(stream) if r['event'] == 'call']
            count = sum(r['day'] == now.date().isoformat() for r in calls)
            cap = self.daily_cap()
            if cap is not None and count >= cap:
                raise DailyCapExceeded('DAILY_CAP_EXCEEDED')
            call_id = uuid.uuid4().hex
            self._append(stream, dict(event='call', call_id=call_id,
                                      timestamp=now.isoformat(), day=now.date().isoformat(),
                                      model=model, success=None, latency_ms=None))
        return call_id

    def complete(self, call_id, success, latency_ms):
        if type(success) is not bool or type(latency_ms) not in (int, float) or not math.isfinite(latency_ms) or latency_ms < 0:
            raise ValueError('completion')
        with self._locked() as stream:
            rows = self._rows(stream)
            calls = {r['call_id'] for r in rows if r['event'] == 'call'}
            finished = {r['call_id'] for r in rows if r['event'] == 'completion'}
            if call_id not in calls or call_id in finished:
                raise ValueError('call_id')
            self._append(stream, dict(event='completion', call_id=call_id,
                                      timestamp=self.clock().isoformat(), success=success,
                                      latency_ms=float(latency_ms)))

    def execute(self, model, operation):
        call_id = self.reserve(model)
        start = time.perf_counter()
        success = False
        try:
            result = operation()
            success = not isinstance(result, dict) or result.get('ok', True) is True
            return result
        finally:
            self.complete(call_id, success, (time.perf_counter() - start) * 1000)

    def fetch_balance(self):
        """Optional official balance provider; default never performs network IO."""
        return self.balance_fetcher() if self.balance_fetcher else {'status': '대시보드에서 확인', 'official': False}

    def summary(self):
        with self._locked() as stream:
            rows = self._rows(stream)
        calls = [r for r in rows if r['event'] == 'call']
        completions = {r['call_id']: r for r in rows if r['event'] == 'completion'}
        today = self.clock().date().isoformat()
        daily = sum(r['day'] == today for r in calls)
        cost, balance = _money('RP_DDS_COST_PER_CALL'), _money('RP_DDS_START_BALANCE')
        total_cost = cost * len(calls) if cost is not None else None
        return dict(cost_hint='이번 탐지 약 0.1위안(캐시면 0원)', cap_warning='오늘 DDS 일일 상한의 80% 이상 사용했습니다' if self.daily_cap() and daily >= self.daily_cap()*.8 else '', today_calls=daily, total_calls=len(calls),
                    successful_calls=sum(r['success'] is True for r in completions.values()),
                    failed_calls=sum(r['success'] is False for r in completions.values()),
                    pending_calls=len(calls)-len(completions), daily_cap=self.daily_cap(),
                    daily_cap_status='기본 상한 (50회/일)' if not os.getenv('RP_DDS_DAILY_CAP', '').strip() else '사용자 설정 상한',
                    cost_status='단가 미설정' if cost is None else '추정치 (공식 청구액 아님)',
                    cost_per_call=str(cost) if cost is not None else None,
                    estimated_today_cost=str(cost*daily) if cost is not None else None,
                    estimated_total_cost=str(total_cost) if total_cost is not None else None,
                    estimated_balance=str(balance-total_cost) if balance is not None and total_cost is not None else None,
                    balance_status='대시보드에서 확인')
