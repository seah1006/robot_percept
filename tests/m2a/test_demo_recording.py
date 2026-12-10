import pytest
from m2a.demo.worker import recording_options


def test_defaults_keep_web_demo_behaviour():
    assert recording_options({}) == (0.2, None)


def test_recording_opt_in():
    interval, size = recording_options({'frame_interval_s': 1 / 30, 'record_size': [1280, 960]})
    assert abs(interval - 1 / 30) < 1e-12 and size == (1280, 960)


@pytest.mark.parametrize('payload', [{'frame_interval_s': 0.001}, {'frame_interval_s': 2}, {'record_size': [4000, 3000]}, {'record_size': [10, 10]}])
def test_recording_bounds(payload):
    with pytest.raises(ValueError):
        recording_options(payload)
