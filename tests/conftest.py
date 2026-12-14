"""Isolate only persistence/cloud-related test modules."""
import pytest


@pytest.fixture(autouse=True)
def isolated_perception_state(request, monkeypatch, tmp_path):
    name = request.node.path.name
    if not any(word in name for word in ('gdino15', 'services', 'hybrid', 'memory', 'dds_usage')):
        return
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.setenv('RP_DDS_USAGE_PATH', str(tmp_path / 'dds_usage.jsonl'))
    monkeypatch.setenv('RP_OBJECT_MEMORY_DB', str(tmp_path / 'object_memory.sqlite3'))
    monkeypatch.setenv('DDS_API_TOKEN_FILE', str(tmp_path / 'no-real-token'))
