"""Load a small graph through a Kuzu/Ladybug API Server or KoreDB Proxy."""

import argparse
import json
import os
import ssl
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def execute(
    url: str,
    query: str,
    params: dict | None,
    token: str,
    legacy_fields: dict | None,
    tls_context: ssl.SSLContext | None,
) -> dict:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = {"query": query, "params": params or {}}
    if legacy_fields is not None:
        body.update(legacy_fields, command=query)
    request = Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urlopen(request, timeout=30, context=tls_context) as response:
            result = json.load(response)
    except HTTPError as error:
        raise RuntimeError(f"HTTP {error.code}: {error.read().decode(errors='replace')}") from error
    if result.get("error") or (legacy_fields is not None and result.get("status") != 0):
        raise RuntimeError(result.get("error") or result.get("message") or "The API rejected the query")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="API Server base URL or, with --legacy, the full KoreDB Proxy query endpoint")
    parser.add_argument("--legacy", action="store_true")
    parser.add_argument("--project-id", help="Project ID for a KoreDB Proxy endpoint that requires one")
    parser.add_argument("--database", help="Database name for a KoreDB Proxy endpoint that supports selection")
    parser.add_argument("--ca-file", help="PEM file for the CA or self-signed development certificate to trust")
    args = parser.parse_args()
    if not args.legacy and (args.project_id or args.database):
        parser.error("--project-id and --database require --legacy")
    root = args.url.rstrip("/")
    url = root if args.legacy else f"{root}/cypher"
    token = os.getenv("GRAPH_API_TOKEN", "").strip()
    fields = {"projectId": args.project_id, "database": args.database}
    legacy_fields = {key: value for key, value in fields.items() if value} if args.legacy else None
    tls_context = ssl.create_default_context(cafile=args.ca_file) if args.ca_file else None

    def run(query: str, params: dict | None = None) -> dict:
        return execute(url, query, params, token, legacy_fields, tls_context)

    run("CREATE NODE TABLE IF NOT EXISTS EtlPerson (id INT64 PRIMARY KEY, name STRING)")
    run("CREATE REL TABLE IF NOT EXISTS EtlKnows (FROM EtlPerson TO EtlPerson)")
    for person in [{"id": 1, "name": "Ada"}, {"id": 2, "name": "Grace"}]:
        run("MERGE (n:EtlPerson {id: $id}) SET n.name = $name", person)
    run("MATCH (a:EtlPerson {id: $source}), (b:EtlPerson {id: $target}) MERGE (a)-[:EtlKnows]->(b)",
        {"source": 1, "target": 2})
    result = run("MATCH (a:EtlPerson)-[r:EtlKnows]->(b:EtlPerson) RETURN a, r, b")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
