from base64 import b64decode
import json
from urllib.parse import parse_qs, urlsplit

from graphxr_quick_connect import DEFAULT_GRAPHXR_URL, graphxr_connection_url, listener_proxy_url, write_connection_link


def decoded_db_info(url):
    query = parse_qs(urlsplit(url).query)
    return json.loads(b64decode(query["dbInfo"][0]))


def test_local_link_uses_legacy_proxy_route_and_loader_fields():
    endpoint = listener_proxy_url("0.0.0.0", 2899, False)
    link = graphxr_connection_url(DEFAULT_GRAPHXR_URL, endpoint)

    assert link.startswith("https://cloud.kineviz.com/p/default/koredb?dbInfo=")
    assert decoded_db_info(link) == {
        "fromProxyAPI": True,
        "databaseType": "kuzuProxy",
        "hostname": "http://127.0.0.1:2899/kuzudb/default",
        "isLocal": True,
        "username": "unused",
        "password": "unused",
    }
    assert listener_proxy_url("::", 8443, True) == "https://[::1]:8443/kuzudb/default"


def test_token_link_file_replaces_previous_link(tmp_path):
    page = "https://cloud.kineviz.com/p/default/本地数据库?theme=dark"
    endpoint = "https://proxy.example.com/kuzudb/default"
    private_file = tmp_path / "graphxr-links" / "demo.txt"
    token = "example+/=汉"
    link = graphxr_connection_url(page, endpoint, token)
    write_connection_link(private_file, link)

    stored_url = private_file.read_text(encoding="utf-8").strip()
    assert decoded_db_info(stored_url)["databaseProxyApiKey"] == token
    assert decoded_db_info(stored_url)["hostname"] == endpoint
    assert parse_qs(urlsplit(stored_url).query)["theme"] == ["dark"]

    write_connection_link(private_file, graphxr_connection_url(page, endpoint))
    assert "databaseProxyApiKey" not in decoded_db_info(private_file.read_text(encoding="utf-8").strip())
