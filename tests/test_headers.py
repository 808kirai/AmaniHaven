import importlib
import re

from fastapi.testclient import TestClient

from app import headers


def test_every_response_carries_the_security_headers():
    from app.main import app

    with TestClient(app) as client:
        res = client.get("/health")
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in res.headers["content-security-policy"]


def test_the_policy_allows_each_inline_script_by_its_hash():
    policy = headers.build_headers(False)["content-security-policy"]
    pages = list(headers.static_dir.glob("*.html"))
    inline = sum(len(re.findall(r"<script>", p.read_text(encoding="utf-8"))) for p in pages)
    assert policy.count("'sha256-") == inline
    assert "'unsafe-inline'" not in policy.split("script-src")[1].split(";")[0]


def test_https_adds_hsts_only_in_production():
    assert "strict-transport-security" in headers.build_headers(True)
    assert "strict-transport-security" not in headers.build_headers(False)


def test_api_pages_are_off_in_production(monkeypatch):
    import app.main

    monkeypatch.setenv("APP_ENV", "production")
    prod = importlib.reload(app.main)
    try:
        assert prod.app.docs_url is None and prod.app.openapi_url is None
    finally:
        monkeypatch.setenv("APP_ENV", "test")
        importlib.reload(app.main)
