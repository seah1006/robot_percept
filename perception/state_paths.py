"""Prevent pytest from touching the real user's persistent state."""
import os
import pwd
from pathlib import Path


def guard_test_path(value):
    value = Path(value).expanduser().resolve()
    real_state = Path(pwd.getpwuid(os.getuid()).pw_dir) / '.local/state/robot_percept'
    if os.getenv('PYTEST_CURRENT_TEST') and (value == real_state or real_state in value.parents):
        raise RuntimeError('pytest must use temporary robot_percept state paths')
    return value
