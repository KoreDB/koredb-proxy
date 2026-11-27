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
# In terminal 1, start the proxy with a local test token.
$env:KUZU_PROXY_TOKEN = 'local-dev-token'
& .\.venv\Scripts\python.exe kuzu_proxy.py ./data/database.kuzu --host 127.0.0.1 --port 2899

# In terminal 2, after startup, open the generated GraphXR link on this machine.
# The link opens https://cloud.kineviz.com/p/default/koredb and connects to
# http://127.0.0.1:2899/kuzudb/default.
$linkFile = './data/graphxr-links/database.kuzu-2899.txt'
$link = (Get-Content -LiteralPath $linkFile -Raw -ErrorAction Stop).Trim()
Start-Process -FilePath $link
```

The generated link contains the token. For a server running without a token,
copy the full `GraphXR quick-connect URL` from the startup log.

Use `--graphxr-url` to select a different workspace and `--graphxr-proxy-url`
to advertise a reverse proxy endpoint.

## Recommended API

| Method and path | Request and response |
| --- | --- |
| `GET /schema` | [`nodeTables` and `relTables`](#schema-response), with primary keys and relationship connectivity |
| `POST /cypher` | Send `{"query": "...", "params": {...}}`. A single statement returns `rows`, `dataTypes`, `isSchemaChanged`, and `isMultiStatement`. A batch returns an ordered `results` array. Query failures return HTTP 400 with `{"error": "..."}`. |
| `GET /` | Server status, engine version, storage version, and access mode |
| `GET /health` | Process readiness endpoint available without a token |

### Schema response

```powershell
$headers = @{ Authorization = 'Bearer local-dev-token' }
Invoke-RestMethod 'http://127.0.0.1:2899/schema' -Headers $headers |
  ConvertTo-Json -Depth 10
```

Example response after [loading the sample graph](#run-an-etl-example).

```json
{
  "nodeTables": [
    {
      "id": 0,
      "name": "EtlPerson",
      "database name": "local(kuzu)",
      "comment": "",
      "properties": [
        {"name": "id", "type": "INT64", "isPrimaryKey": true},
        {"name": "name", "type": "STRING", "isPrimaryKey": false}
      ]
    }
  ],
  "relTables": [
    {
      "id": 2,
      "name": "EtlKnows",
      "database name": "local(kuzu)",
      "comment": "",
      "properties": [],
      "connectivity": [{"src": "EtlPerson", "dst": "EtlPerson"}]
    }
  ]
}
```

An empty database returns `{"nodeTables": [], "relTables": []}`.

### Query request and responses

Send a query and its optional parameters to `POST /cypher`.

```json
{
  "query": "MATCH (a:EtlPerson)-[r:EtlKnows]->(b:EtlPerson) WHERE a.id = $id RETURN a, r, b",
  "params": {"id": 1}
}
```

Graph values appear inside each result row. Nodes carry their label and
internal ID. Relationships also carry source and destination IDs.

```json
{
  "rows": [
    {
      "a": {"id": 1, "name": "Ada", "_label": "EtlPerson", "_id": {"table": 0, "offset": 0}},
      "r": {
        "_label": "EtlKnows",
        "_id": {"table": 1, "offset": 0},
        "_src": {"table": 0, "offset": 0},
        "_dst": {"table": 0, "offset": 1}
      },
      "b": {"id": 2, "name": "Grace", "_label": "EtlPerson", "_id": {"table": 0, "offset": 1}}
    }
  ],
  "dataTypes": {"a": "NODE", "r": "REL", "b": "NODE"},
  "isSchemaChanged": false,
  "isMultiStatement": false
}
```

A scalar query such as `RETURN 42 AS value` returns the same envelope.

```json
{
  "rows": [{"value": 42}],
  "dataTypes": {"value": "INT64"},
  "isSchemaChanged": false,
  "isMultiStatement": false
}
```

A batch such as `RETURN 1 AS n; RETURN 2 AS n` returns one entry per statement in
execution order. The schema flag is conservative for batches.

```json
{
  "isSchemaChanged": true,
  "isMultiStatement": true,
  "results": [
    {"rows": [{"n": 1}], "dataTypes": {"n": "INT64"}},
    {"rows": [{"n": 2}], "dataTypes": {"n": "INT64"}}
  ]
}
```

An invalid query returns HTTP 400 with `{"error": "..."}`. A protected endpoint
rejects a missing or invalid token with HTTP 401, a `WWW-Authenticate: Bearer`
header, and `{"detail": "Invalid or missing API token"}`.

The database owns the file format. To move graphs between engines, export the source
data and import it into the destination engine through Cypher or its native loader.
Use a primary key for each node table and declare the endpoint labels of each
relationship table so GraphXR can pull and expand the graph.

### Server status and health

`GET /` returns the engine version, file format version, and access mode.

```json
{"status": "ok", "version": "0.11.3", "storageVersion": 39, "mode": "READ_WRITE"}
```

`GET /health` returns a readiness response with a UTC timestamp.

```json
{"status": "healthy", "database": "connected", "timestamp": "2026-11-28T08:00:00+00:00"}
```

## Run an ETL example

```powershell
$env:GRAPH_API_TOKEN = 'local-dev-token'
uv run --locked python examples/import_example.py http://127.0.0.1:2899
# For the legacy protocol, pass --legacy and the full /kuzudb/default URL.
```

```cypher
MATCH (a:EtlPerson)-[r:EtlKnows]->(b:EtlPerson) RETURN a, r, b
```

## Compatibility for existing apps

The [deprecated implementation](legacy/README.md) is preserved for reproducing
older client behavior. The current server is the recommended way to keep using
the legacy wire contract with Kuzu 0.11.3.

| Existing use | Supported behavior |
| --- | --- |
| `POST /kuzudb/{name}` | Uses the single database selected at startup. The path name is a legacy label. |
| Request fields | Accepts `query`, `sql`, `gql`, `cypher`, or `command`, with optional `params`. |
| `CALL SCHEMA` | Returns the legacy `data.testdb.categories` and `data.testdb.relationships` response. |
| Query result | Returns `{status, message, data}` with the legacy `GRAPH` or `TABLE` payload. The legacy route caps each result at 20,000 rows and accepts a smaller `queryLimit`. |
| Diagnostics | The current server uses rotating logs and `/health`. The deprecated server retains `/debug/crashes`. |

### Legacy response examples

Send `{"query": "RETURN $n AS n", "params": {"n": 42}}` to
`POST /kuzudb/default` to receive a table. The first row contains column names.

```json
{
  "status": 0,
  "message": "Successful",
  "data": {
    "type": "TABLE",
    "data": [["n"], [42]],
    "summary": {"version": "0.11.3", "storageVersion": 39, "rowCount": 1}
  }
}
```

A graph query uses the same envelope with a graph payload and string IDs.

```json
{
  "status": 0,
  "message": "Successful",
  "data": {
    "type": "GRAPH",
    "data": {
      "nodes": [
        {"id": "0:0", "labels": ["EtlPerson"], "properties": {"id": 1, "name": "Ada"}},
        {"id": "0:1", "labels": ["EtlPerson"], "properties": {"id": 2, "name": "Grace"}}
      ],
      "relationships": [
        {"id": "1:0", "startNodeId": "0:0", "endNodeId": "0:1", "type": "EtlKnows", "properties": {}}
      ]
    },
    "summary": {"version": "0.11.3", "storageVersion": 39, "rowCount": 1}
  }
}
```

A legacy query error uses HTTP 200 with application status `1`.

```json
{"status": 1, "message": "query parameter is required.", "data": null}
```

### Legacy schema response

```powershell
$headers = @{ Authorization = 'Bearer local-dev-token' }
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:2899/kuzudb/default' `
  -Headers $headers -ContentType 'application/json' -Body '{"query":"CALL SCHEMA"}' |
  ConvertTo-Json -Depth 10
```

```json
{
  "status": 0,
  "message": "Successful",
  "data": {
    "testdb": {
      "categories": {
        "EtlPerson": {
          "name": "EtlPerson",
          "props": ["id", "name"],
          "propsTypes": {"id": "INT64", "name": "STRING"},
          "keys": ["id"],
          "keysTypes": {"id": "INT64"}
        }
      },
      "relationships": {
        "EtlPerson_EtlKnows_EtlPerson": {
          "name": "EtlKnows",
          "startCategory": "EtlPerson",
          "endCategory": "EtlPerson",
          "props": [],
          "propsTypes": {},
          "keys": [],
          "keysTypes": {}
        }
      }
    }
  }
}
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
