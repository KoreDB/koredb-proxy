import logging

from uvicorn.logging import AccessFormatter

from kuzu_proxy_logging import AccessPathFilter, log_config


def test_access_logs_strip_query_strings():
    record = logging.LogRecord(
        "uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1", "GET", "/health?token=private", "1.1", 200), None,
    )
    assert AccessPathFilter().filter(record)
    assert AccessFormatter().format(record) == '127.0.0.1 - "GET /health HTTP/1.1" 200'


def test_log_config_enables_rotation_for_both_loggers(tmp_path):
    config = log_config(tmp_path / "logs" / "proxy.log")
    for name in ("uvicorn", "uvicorn.access"):
        assert "file" in config["loggers"][name]["handlers"]
    assert config["handlers"]["file"]["maxBytes"] == 5 * 1024 * 1024
    assert config["handlers"]["file"]["backupCount"] == 3
    assert "file" not in log_config(None)["handlers"]
