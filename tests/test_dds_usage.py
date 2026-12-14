import json
import stat
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from unittest.mock import Mock
import pytest
from perception.dds_usage import DDSUsage, DailyCapExceeded
from perception.gdino15_api import MODEL

@pytest.fixture
def ledger(tmp_path, monkeypatch):
    for key in ('RP_DDS_COST_PER_CALL', 'RP_DDS_START_BALANCE', 'RP_DDS_DAILY_CAP'):
        monkeypatch.delenv(key, raising=False)
    return DDSUsage(tmp_path/'private'/'usage.jsonl', clock=lambda: datetime(2026, 11, 16, tzinfo=timezone.utc))

def test_record_summary_permissions_and_no_token(ledger, monkeypatch):
    monkeypatch.setenv('DDS_API_TOKEN', 'never-record-this-token')
    monkeypatch.setenv('RP_DDS_COST_PER_CALL', '.02')
    monkeypatch.setenv('RP_DDS_START_BALANCE', '20')
    assert ledger.execute(MODEL, lambda: {'ok': True}) == {'ok': True}
    with pytest.raises(RuntimeError):
        ledger.execute(MODEL, lambda: (_ for _ in ()).throw(RuntimeError('never-record-this-token')))
    summary = ledger.summary()
    assert (summary['today_calls'], summary['total_calls']) == (2, 2)
    assert (summary['successful_calls'], summary['failed_calls']) == (1, 1)
    assert summary['estimated_total_cost'] == '0.04'
    assert summary['estimated_balance'] == '19.96'
    assert stat.S_IMODE(ledger.path.stat().st_mode) == 0o600
    text = ledger.path.read_text()
    assert 'never-record-this-token' not in text
    assert all('timestamp' in json.loads(line) for line in text.splitlines())
    assert ledger.fetch_balance()['status'] == '대시보드에서 확인'

def test_unset_price_day_and_pending(ledger):
    ledger.reserve()
    ledger.clock = lambda: datetime(2026, 11, 17, tzinfo=timezone.utc)
    result = ledger.summary()
    assert result['today_calls'] == 0 and result['total_calls'] == 1
    assert result['pending_calls'] == 1
    assert result['cost_status'] == '단가 미설정'
    assert result['estimated_balance'] is None

def test_concurrent_daily_cap(ledger, monkeypatch):
    monkeypatch.setenv('RP_DDS_DAILY_CAP', '1')
    def attempt(_):
        try:
            ledger.execute(MODEL, lambda: None)
            return True
        except DailyCapExceeded:
            return False
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(attempt, range(12))) == 1
    assert ledger.summary()['total_calls'] == 1

def test_cap_zero_and_bad_config(ledger, monkeypatch):
    monkeypatch.setenv('RP_DDS_DAILY_CAP', '0')
    operation = Mock()
    with pytest.raises(DailyCapExceeded):
        ledger.execute(MODEL, operation)
    operation.assert_not_called()
    monkeypatch.setenv('RP_DDS_DAILY_CAP', '-1')
    with pytest.raises(ValueError): ledger.reserve()

def test_balance_hook(ledger):
    ledger.balance_fetcher = Mock(return_value={'balance': '20', 'official': True})
    assert ledger.fetch_balance()['official']

def test_permissions_repaired_and_model_rejected(ledger):
    ledger.summary()
    ledger.path.chmod(0o644)
    ledger.summary()
    assert stat.S_IMODE(ledger.path.stat().st_mode) == 0o600
    with pytest.raises(ValueError): ledger.reserve('secret-token')
    assert 'secret-token' not in ledger.path.read_text()

def test_invalid_edge_config_does_not_break_pro(ledger, monkeypatch):
    monkeypatch.setenv('RP_GDINO15_EDGE_MODEL', 'invalid')
    ledger.execute(MODEL, lambda: None)
    assert ledger.summary()['successful_calls'] == 1

def test_corrupt_ledger_fails_closed(ledger):
    ledger.summary()
    ledger.path.write_text('not-json\n')
    operation = Mock()
    with pytest.raises(ValueError): ledger.execute(MODEL, operation)
    operation.assert_not_called()

def test_default_safe_cap_and_status(ledger):
    assert ledger.summary()['daily_cap'] == 50
    assert '기본 상한' in ledger.summary()['daily_cap_status']
    for _ in range(50):
        ledger.reserve()
    operation = Mock()
    with pytest.raises(DailyCapExceeded):
        ledger.execute(MODEL, operation)
    operation.assert_not_called()
    assert ledger.summary()['today_calls'] == 50


def test_explicit_cap_status(ledger, monkeypatch):
    monkeypatch.setenv('RP_DDS_DAILY_CAP', '2')
    assert ledger.summary()['daily_cap'] == 2
    assert '기본 상한' not in ledger.summary()['daily_cap_status']


def test_blank_daily_cap_uses_safe_default(ledger, monkeypatch):
    monkeypatch.setenv('RP_DDS_DAILY_CAP', '  ')
    assert ledger.daily_cap() == 50
    assert '기본 상한' in ledger.summary()['daily_cap_status']
