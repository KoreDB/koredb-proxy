"""Serve a Kuzu database over the Ladybug API Server and legacy proxy protocols."""

import argparse
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from hmac import compare_digest
import json
import logging
import os
from pathlib import Path
import re
from threading import Lock
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.requests import Request
import kuzu
from pydantic import BaseModel, Field, model_validator
import uvicorn
from uvicorn.main import STARTUP_FAILURE

from graphxr_quick_connect import DEFAULT_GRAPHXR_URL, GraphXRServer
from kuzu_proxy_logging import log_config


DEFAULT_DB = Path(__file__).resolve().parents[1] / "GraphXRSupportDB/kuzu-proxy/data/database.kuzu"
LOGGER = logging.getLogger("uvicorn.error")
SCHEMA_STATEMENT = re.compile(
    r"(?:CREATE\s+(?:NODE|REL|TABLE|SEQUENCE|MACRO|TYPE)\b|ALTER\s+TABLE\b|"
    r"DROP\s+(?:TABLE|SEQUENCE|MACRO|TYPE)\b|(?:RENAME|IMPORT|ATTACH|DETACH)\b)",
    re.IGNORECASE,
)
INTERNAL_PROPERTIES = {"_id", "_label", "_src", "_dst"}
LEGACY_SAMPLE = """
CREATE NODE TABLE Movie (name STRING, PRIMARY KEY(name));
CREATE NODE TABLE Person (name STRING, birthDate STRING, PRIMARY KEY(name));
CREATE REL TABLE ActedIn (FROM Person TO Movie);
CREATE (:Person {name: 'Al Pacino', birthDate: '1940-04-25'});
CREATE (:Person {name: 'Robert De Nero', birthDate: '1943-08-17'});
CREATE (:Movie {name: 'The Godfather: Part II'});
MATCH (p:Person), (m:Movie) CREATE (p)-[:ActedIn]->(m);
MATCH (p:Person)-[r:ActedIn]->(m:Movie) RETURN p, r, m LIMIT 10;
"""


class CypherRequest(BaseModel):
    query: str = Field(min_length=1)
    params: dict[str, Any] | None = None


class LegacyRequest(CypherRequest):
    query: str = ""
    query_limit: int | None = Field(default=None, ge=0, validation_alias="queryLimit")

    @model_validator(mode="before")
    @classmethod
    def resolve_query(cls, values: Any) -> Any:
        if isinstance(values, dict):
            query = next((values[name] for name in ("query", "sql", "gql", "cypher", "command") if values.get(name)), "")
            return {**values, "query": query}
        return values


@dataclass
class StatementResult:
    rows: list[dict[str, Any]]
    dataTypes: dict[str, str]


def json_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bytes):
        return value.hex()
    if type(value) is int and abs(value) >= 1 << 53:
        return str(value)
    if isinstance(value, float) and not float("-inf") < value < float("inf"):
        return None
    return value


def database_file(path: Path) -> Path:
    path = path.expanduser().resolve()
    return path / f"{path.name}.kuzu" if path.is_dir() else path


class KuzuDatabase:
    def __init__(self, path: Path, read_only: bool, query_timeout_ms: int):
        self.path = path = database_file(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.database = kuzu.Database(str(path), read_only=read_only)
        try:
            self.connection = kuzu.Connection(self.database)
            self.connection.set_query_timeout(query_timeout_ms)
        except Exception:
            self.database.close()
            raise
        self.lock = Lock()

    def close(self) -> None:
        self.connection.close()
        self.database.close()

    def query(self, query: str, params: dict[str, Any] | None = None, limit: int | None = None) -> list[StatementResult]:
        with self.lock:
            return self._query(query, params, limit)

    def _query(self, query: str, params: dict[str, Any] | None = None, limit: int | None = None) -> list[StatementResult]:
        result = self.connection.execute(query, params or {})
        results = result if isinstance(result, list) else [result]
        try:
            statements = []
            for current in results:
                rows = []
                while current.has_next() and (limit is None or len(rows) < limit):
                    rows.append(json_value(current.get_next()))
                columns = current.get_column_names()
                types = dict(zip(columns, current.get_column_data_types()))
                statements.append(StatementResult([dict(zip(columns, row)) for row in rows], types))
            return statements
        finally:
            for current in results:
                current.close()

    def schema(self) -> dict:
        with self.lock:
            schema = {"nodeTables": [], "relTables": []}
            for row in self._query("CALL SHOW_TABLES() RETURN *")[0].rows:
                table_type = row["type"]
                if table_type not in {"NODE", "REL"}:
                    continue
                table = {key: row[key] for key in ("id", "name", "database name", "comment")}
                # These catalog procedures require a string literal.
                name = json.dumps(table["name"], ensure_ascii=False)
                properties = self._query(f"CALL TABLE_INFO({name}) RETURN *")[0].rows
                table["properties"] = [
                    {
                        "name": prop["name"],
                        "type": prop["type"],
                        **({"isPrimaryKey": prop["primary key"]} if table_type == "NODE" else {}),
                    }
                    for prop in properties
                ]
                if table_type == "NODE":
                    schema["nodeTables"].append(table)
                else:
                    pairs = self._query(f"CALL SHOW_CONNECTION({name}) RETURN *")[0].rows
                    table["connectivity"] = [
                        {"src": pair["source table name"], "dst": pair["destination table name"]}
                        for pair in pairs
                    ]
                    schema["relTables"].append(table)
            return schema


def legacy_schema(schema: dict) -> dict:
    def metadata(table: dict) -> dict:
        types = {prop["name"]: prop["type"] for prop in table["properties"]}
        keys = {prop["name"]: prop["type"] for prop in table["properties"] if prop.get("isPrimaryKey")}
        return {"name": table["name"], "props": list(types), "propsTypes": types, "keys": list(keys), "keysTypes": keys}

    return {"testdb": {
        "categories": {table["name"]: metadata(table) for table in schema["nodeTables"]},
        "relationships": {
            f"{pair['src']}_{table['name']}_{pair['dst']}": {
                **metadata(table), "startCategory": pair["src"], "endCategory": pair["dst"],
            }
            for table in schema["relTables"] for pair in table["connectivity"]
        },
    }}


def legacy_result(result: StatementResult) -> dict:
    nodes, relationships = {}, {}

    def internal_id(value: dict) -> str:
        return f"{value['table']}:{value['offset']}"

    def collect(value: Any) -> None:
        if isinstance(value, list):
            for item in value:
                collect(item)
        elif isinstance(value, dict):
            if "_nodes" in value and "_rels" in value:
                collect(value["_nodes"])
                collect(value["_rels"])
            elif "_id" in value and "_label" in value:
                element_id = internal_id(value["_id"])
                properties = {key: item for key, item in value.items() if key not in INTERNAL_PROPERTIES and item is not None}
                if "_src" in value and "_dst" in value:
                    relationships[element_id] = {
                        "id": element_id, "type": value["_label"], "properties": properties,
                        "startNodeId": internal_id(value["_src"]), "endNodeId": internal_id(value["_dst"]),
                    }
                else:
                    nodes[element_id] = {"id": element_id, "labels": [value["_label"]], "properties": properties}

    for row in result.rows:
        for key, value in row.items():
            if result.dataTypes[key].split("[", 1)[0] in {"NODE", "REL", "RECURSIVE_REL"}:
                collect(value)
    if nodes or relationships:
        data = {"nodes": list(nodes.values()), "relationships": list(relationships.values())}
        result_type = "GRAPH"
    else:
        columns = list(result.dataTypes)
        data = [columns, *([row[key] for key in columns] for row in result.rows)] if columns else []
        result_type = "TABLE"
    return {
        "type": result_type,
        "data": data,
        "summary": {"version": kuzu.__version__, "storageVersion": kuzu.Database.get_storage_version(), "rowCount": len(result.rows)},
    }


def create_app(
    path: Path,
    *,
    token: str = "",
    origins: list[str] | None = None,
    read_only: bool = False,
    query_timeout_ms: int = 60000,
) -> FastAPI:
    token_bytes = token.encode()

    def authorize(
        authorization: Annotated[str | None, Header()] = None,
        x_api_key: Annotated[str | None, Header()] = None,
    ) -> None:
        scheme, _, value = (authorization or "").partition(" ")
        provided = value if scheme.lower() == "bearer" else x_api_key or ""
        if token_bytes and not compare_digest(provided.encode(), token_bytes):
            raise HTTPException(401, "Invalid or missing API token", headers={"WWW-Authenticate": "Bearer"})

    protected = [Depends(authorize)]

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.database = KuzuDatabase(path, read_only, query_timeout_ms)
        LOGGER.info(
            "Opened Kuzu %s database %s (%s)",
            kuzu.__version__, app.state.database.path, "read-only" if read_only else "read-write",
        )
        try:
            yield
        finally:
            app.state.database.close()

    app = FastAPI(title="Kuzu API Server", version="0.2.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware, allow_origins=origins if origins is not None else ["*"],
        allow_methods=["GET", "POST"], allow_headers=["*"],
    )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        message = "Expected a query string and an optional params object."
        if request.url.path.startswith("/kuzudb/"):
            return JSONResponse({"status": 1, "message": message, "data": None})
        return JSONResponse({"error": message}, status_code=400)

    @app.get("/health")
    def health() -> dict:
        return {"status": "healthy", "database": "connected", "timestamp": datetime.now(timezone.utc).isoformat()}

    @app.get("/", dependencies=protected)
    def status() -> dict:
        return {
            "status": "ok", "version": kuzu.__version__, "storageVersion": kuzu.Database.get_storage_version(),
            "mode": "READ_ONLY" if read_only else "READ_WRITE",
        }

    @app.get("/schema", dependencies=protected)
    def schema():
        try:
            return app.state.database.schema()
        except RuntimeError as error:
            LOGGER.warning("Schema request failed")
            return JSONResponse({"error": str(error)}, status_code=500)

    @app.post("/cypher", dependencies=protected)
    def cypher(body: CypherRequest):
        try:
            results = app.state.database.query(body.query, body.params)
        except RuntimeError as error:
            LOGGER.warning("Cypher request failed")
            return JSONResponse({"error": str(error)}, status_code=400)
        schema_changed = len(results) > 1 or bool(SCHEMA_STATEMENT.match(body.query.lstrip()))
        if len(results) > 1:
            return {"isSchemaChanged": schema_changed, "isMultiStatement": True, "results": results}
        return {"isSchemaChanged": schema_changed, "isMultiStatement": False, **vars(results[0])}

    @app.post("/kuzudb/{name}", dependencies=protected)
    def legacy_query(name: str, body: LegacyRequest) -> dict:
        query = body.query.strip()
        legacy_command = query.rstrip(";").strip().upper()
        try:
            if not query:
                raise ValueError("query parameter is required.")
            if legacy_command in {"CALL SCHEMA", "CALL SCHEMA()"}:
                data = legacy_schema(app.state.database.schema())
            else:
                if legacy_command in {"SHOW DATABASES", "SHOW TABLES", "CALL LIST", "CALL DBS"}:
                    query = "CALL SHOW_TABLES() RETURN *"
                elif legacy_command in {"CALL TEST", "CALL TEST()"}:
                    query = LEGACY_SAMPLE
                results = app.state.database.query(query, body.params, min(body.query_limit or 20000, 20000))
                data = legacy_result(results[-1])
        except (ValueError, RuntimeError) as error:
            LOGGER.warning("Legacy query request failed")
            return {"status": 1, "message": str(error), "data": None}
        return {"status": 0, "message": "Successful", "data": data}

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db_path", nargs="?", type=Path, default=os.getenv("KUZU_DB_PATH") or DEFAULT_DB)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int)
    parser.add_argument("--read-only", action="store_true")
    parser.add_argument("--ssl-cert", type=Path)
    parser.add_argument("--ssl-key", type=Path)
    parser.add_argument("--ssl-password", default=os.getenv("KUZU_PROXY_SSL_KEY_PASSWORD"))
    parser.add_argument("--log-file", type=Path, default=os.getenv("KUZU_PROXY_LOG_FILE"),
                        help="Override the rotating log file under the database directory")
    parser.add_argument("--no-file-log", action="store_true", help="Log only to the console")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--graphxr-url", default=os.getenv("KUZU_PROXY_GRAPHXR_URL") or DEFAULT_GRAPHXR_URL,
                        help="GraphXR workspace URL for the quick-connect link")
    parser.add_argument("--graphxr-proxy-url", default=os.getenv("KUZU_PROXY_GRAPHXR_PROXY_URL") or None,
                        help="Browser-accessible proxy URL to advertise behind a reverse proxy")
    args = parser.parse_args()
    for option, address in (("--graphxr-url", args.graphxr_url), ("--graphxr-proxy-url", args.graphxr_proxy_url)):
        if address is None:
            continue
        try:
            url = urlsplit(address)
            valid_url = (
                url.scheme in {"http", "https"} and bool(url.hostname) and url.username is None
                and (url.port is None or url.port > 0)
            )
        except ValueError:
            valid_url = False
        if not valid_url:
            parser.error(f"{option} must be an absolute HTTP or HTTPS URL without URL credentials")
    if bool(args.ssl_cert) != bool(args.ssl_key):
        parser.error("--ssl-cert and --ssl-key are required together")
    if args.ssl_cert:
        args.ssl_cert = args.ssl_cert.expanduser()
        args.ssl_key = args.ssl_key.expanduser()
        if not args.ssl_cert.is_file() or not args.ssl_key.is_file():
            parser.error("The TLS certificate and private key must be existing files")

    token = os.getenv("KUZU_PROXY_TOKEN", "").strip()
    if not token and args.host not in {"localhost", "127.0.0.1", "::1"}:
        parser.error("Set KUZU_PROXY_TOKEN before binding to a non-loopback address")
    origins = [origin.strip() for origin in os.getenv("KUZU_CORS_ORIGINS", "*").split(",") if origin.strip()]
    path = database_file(args.db_path)
    port = args.port if args.port is not None else (8443 if args.ssl_cert else 2899)
    log_file = None if args.no_file_log else args.log_file or path.parent / "logs" / f"{path.name}-{port}.log"
    app = create_app(args.db_path, token=token, origins=origins, read_only=args.read_only)
    config = uvicorn.Config(
        app, host=args.host, port=port, log_config=log_config(log_file),
        log_level="debug" if args.debug else "info",
        ssl_certfile=args.ssl_cert, ssl_keyfile=args.ssl_key, ssl_keyfile_password=args.ssl_password,
    )
    server = GraphXRServer(config, args.graphxr_url, args.graphxr_proxy_url, token, path)
    try:
        server.run()
    except KeyboardInterrupt:
        pass
    if not server.started:
        raise SystemExit(STARTUP_FAILURE)


if __name__ == "__main__":
    main()
