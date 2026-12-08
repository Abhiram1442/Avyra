from backend.service import log_path


def test_log_path_is_under_localappdata(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert log_path() == tmp_path / "AVYRA" / "service.log"