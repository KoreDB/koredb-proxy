# Deprecated Python proxy implementation

This directory contains the legacy server based on commit `f5082de`, including its
`POST /kuzudb/{name}` and `GET /debug/crashes` behavior and its verbose query logs.
Use the [current API Server](../README.md) for new deployments. It runs Kuzu 0.11.3
and serves both the recommended HTTP API and the legacy query endpoint.

The legacy server runs on Python 3.11 with Kuzu 0.11.3. It serves requests
without authentication and logs query bodies and parameters. Use it on loopback
with a separate development database when reproducing older client behavior.
The archived server expects an existing database file. The first command inside
the working directory creates that file if needed.

```powershell
New-Item -ItemType Directory -Force .local/legacy | Out-Null
Push-Location .local/legacy
uv run --no-project --python 3.11 --with-requirements ../../legacy/requirements.txt python -c "import kuzu; kuzu.Database('legacy.kuzu').close()"
uv run --no-project --python 3.11 --with-requirements ../../legacy/requirements.txt python ../../legacy/kuzu_proxy.py ./legacy.kuzu --host 127.0.0.1 --port 2900
Pop-Location
```

The original server creates a `logs/` directory under its working directory.
For the current server, run the repository-root `kuzu_proxy.py`.

The legacy query response reports the Kuzu package release in both version fields.

```json
{
  "status": 0,
  "message": "Successful",
  "data": {
    "type": "TABLE",
    "data": [["n"], [42]],
    "summary": {"version": "0.11.3", "storageVersion": "0.11.3"}
  }
}
```
