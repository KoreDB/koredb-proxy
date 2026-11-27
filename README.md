# Python Kuzu API Server

Kuzu 0.11.3 HTTP proxy for GraphXR and ETL tools. Supports the
[Ladybug API Server](https://github.com/LadybugDB/api-server) and
[KoreDB Proxy](https://github.com/KoreDB/koredb-proxy) APIs.
For production deployments, we recommend [kineviz-database-proxy](https://github.com/Kineviz/kineviz-database-proxy).

## Quick start with a token

Install Git and [uv](https://docs.astral.sh/uv/), then run in PowerShell.

```powershell
git clone https://github.com/KoreDB/koredb-proxy.git
Set-Location koredb-proxy
uv sync --locked --python 3.11
$env:KUZU_PROXY_TOKEN = 'local-dev-token'
uv run --locked python kuzu_proxy.py ./data/database.kuzu
```

## GraphXR quick-connect link

```powershell
# Run in a second PowerShell terminal from the repository after startup.
# Opens https://cloud.kineviz.com/p/default/koredb with the proxy settings.
$link = (Get-Content -Raw -ErrorAction Stop ./data/graphxr-links/database.kuzu-2899.txt).Trim()
Start-Process -FilePath $link
```

The link contains the token. If you start the proxy without a token, copy the URL from the startup log.

For manual setup, select **KoreDB / Kuzu / Ladybug API Server**. Enter `http://127.0.0.1:2899` as **Proxy API URL** and `local-dev-token` as **Bearer token**.

## Recommended API

```powershell
# Run in a second PowerShell terminal.
$base = 'http://127.0.0.1:2899'
$headers = @{ Authorization = 'Bearer local-dev-token' }

Invoke-RestMethod "$base/health"
Invoke-RestMethod "$base/" -Headers $headers
Invoke-RestMethod "$base/schema" -Headers $headers

$query = @{
    Method = 'Post'
    Headers = $headers
    ContentType = 'application/json'
    Body = '{"query":"RETURN $n AS n","params":{"n":42}}'
}
(Invoke-RestMethod "$base/cypher" @query).rows
(Invoke-RestMethod "$base/kuzudb/default" @query).data
```

`/cypher` returns `rows` or batch `results`. The legacy `/kuzudb/{name}` route returns `{status, message, data}` and accepts `CALL SCHEMA`. [Deprecated server](legacy/README.md)

## Run an ETL example

```powershell
$env:GRAPH_API_TOKEN = 'local-dev-token'
uv run --locked python examples/import_example.py http://127.0.0.1:2899
# For the legacy protocol, pass --legacy and the full /kuzudb/default URL.
```

```cypher
MATCH (a:EtlPerson)-[r:EtlKnows]->(b:EtlPerson) RETURN a, r, b
```

## Load multiple databases

```powershell
# Run each command in its own terminal.
uv run --locked python kuzu_proxy.py ./data/sales.kuzu --port 2901
uv run --locked python kuzu_proxy.py ./data/inventory.kuzu --port 2902
```

## Local HTTPS

```bash
# Run in Bash from the repository (MSYS2 on Windows).
bash generate_ssl_cert.sh --output .local/tls
export KUZU_PROXY_TOKEN=local-dev-token
uv run --locked python kuzu_proxy.py ./data/database.kuzu \
  --ssl-cert .local/tls/cert.pem --ssl-key .local/tls/key.pem

# In a second Bash terminal.
curl --cacert .local/tls/cert.pem https://localhost:8443/health
```

Trust the development certificate in your browser to connect from GraphXR.

## Options, logs, and tests

| Setting | Use |
| --- | --- |
| `KUZU_DB_PATH` | Database path when the positional argument is omitted |
| `KUZU_PROXY_TOKEN` | Bearer token or `X-API-Key` value, required for non-loopback binds |
| `KUZU_CORS_ORIGINS` | Comma-separated origins. Defaults to `*`. |
| `--read-only` | Serve queries with writes disabled |
| `--graphxr-url` | Override the GraphXR workspace URL |
| `--graphxr-proxy-url` | Advertise the browser-accessible proxy URL |

```powershell
uv run --locked python kuzu_proxy.py --help
uv run --locked python -m pytest
Get-Content ./data/logs/database.kuzu-2899.log -Tail 20
```
