"""Build and publish GraphXR links once the proxy is listening."""

from base64 import b64encode
import json
import logging
from pathlib import Path
from socket import socket
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qsl, urlencode, urlsplit

import uvicorn


DEFAULT_GRAPHXR_URL = "https://cloud.kineviz.com/p/default/koredb"
LOGGER = logging.getLogger("uvicorn.error")


def graphxr_connection_url(page_url: str, proxy_url: str, token: str = "") -> str:
    config = {
        "databaseType": "kuzuProxy",
        "fromProxyAPI": True,
        "hostname": proxy_url,
        "isLocal": True,
        # The existing URL loader uses these placeholders to activate the connection.
        "username": "unused",
        "password": "unused",
    }
    if token:
        config["databaseProxyApiKey"] = token
    payload = json.dumps(config, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    page = urlsplit(page_url)
    params = dict(parse_qsl(page.query, keep_blank_values=True))
    params["dbInfo"] = b64encode(payload).decode("ascii")
    return page._replace(query=urlencode(params)).geturl()


def listener_proxy_url(host: str, port: int, ssl_enabled: bool) -> str:
    host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(host, host)
    authority = f"[{host}]" if ":" in host else host
    scheme = "https" if ssl_enabled else "http"
    return f"{scheme}://{authority}:{port}/kuzudb/default"


def write_connection_link(path: Path, url: str) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp_path = None
    try:
        with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as output:
            temp_path = Path(output.name)
            output.write(url + "\n")
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


class GraphXRServer(uvicorn.Server):
    def __init__(self, config: uvicorn.Config, page_url: str, proxy_url: str | None, token: str, database_path: Path):
        super().__init__(config)
        self.page_url = page_url
        self.proxy_url = proxy_url
        self.token = token
        self.database_path = database_path

    async def startup(self, sockets: list[socket] | None = None) -> None:
        await super().startup(sockets)
        if not self.started:
            return

        port = self.config.port or self.servers[0].sockets[0].getsockname()[1]
        proxy_url = self.proxy_url or listener_proxy_url(self.config.host, port, self.config.is_ssl)
        link_file = self.database_path.parent / "graphxr-links" / f"{self.database_path.name}-{port}.txt"
        url = graphxr_connection_url(self.page_url, proxy_url, self.token)

        if not self.token:
            LOGGER.info("GraphXR quick-connect URL: %s", url)
            if not link_file.is_file():
                return

        try:
            write_connection_link(link_file, url)
        except OSError:
            LOGGER.warning("Could not write the GraphXR quick-connect link to %s", link_file)
            return
        LOGGER.info("GraphXR quick-connect URL file: %s", link_file)
