from fastapi.testclient import TestClient
import kuzu

from kuzu_proxy import create_app


def cypher(client, query, params=None):
    response = client.post("/cypher", json={"query": query, "params": params})
    assert response.status_code == 200, response.text
    return response.json()


def test_recommended_api_and_database_reopen(tmp_path):
    path = tmp_path / "data" / "graph.kuzu"
    with TestClient(create_app(path)) as client:
        assert client.get("/").json() == {
            "status": "ok", "version": "0.11.3",
            "storageVersion": kuzu.Database.get_storage_version(), "mode": "READ_WRITE",
        }
        assert client.get("/schema").json() == {"nodeTables": [], "relTables": []}
        assert cypher(client, "CREATE NODE TABLE Person (id INT64 PRIMARY KEY, name STRING)")["isSchemaChanged"]
        cypher(client, "CREATE NODE TABLE City (id INT64 PRIMARY KEY)")
        cypher(client, "CREATE REL TABLE GROUP Knows (FROM Person TO Person, FROM Person TO City)")
        cypher(client, "CREATE (:Person {id: $id, name: $name})", {"id": 1, "name": "Ada"})
        cypher(client, "CREATE (:City {id: 2})")
        cypher(client, "MATCH (a:Person), (b:City) CREATE (a)-[:Knows]->(b)")

        schema = client.get("/schema").json()
        person = next(table for table in schema["nodeTables"] if table["name"] == "Person")
        assert person["properties"][0] == {"name": "id", "type": "INT64", "isPrimaryKey": True}
        assert schema["relTables"][0]["connectivity"] == [{"src": "Person", "dst": "Person"}, {"src": "Person", "dst": "City"}]
        result = cypher(client, "MATCH (a:Person)-[r:Knows]->(b:City) RETURN a, r, b")
        row = result["rows"][0]
        assert result["dataTypes"] == {"a": "NODE", "r": "REL", "b": "NODE"}
        assert row["r"]["_src"] == row["a"]["_id"]
        assert row["r"]["_dst"] == row["b"]["_id"]
        assert cypher(client, "RETURN 1 AS n; RETURN 2 AS m")["results"][1]["rows"] == [{"m": 2}]
        assert not cypher(client, "MATCH (n:Person) RETURN n")["isSchemaChanged"]
        assert cypher(client, "RETURN 9007199254740993 AS n")["rows"] == [{"n": "9007199254740993"}]
        assert client.post("/cypher", json={}).status_code == 400
        error = client.post("/cypher", json={"query": "RETURN missing"})
        assert error.status_code == 400
        assert "missing" in error.json()["error"]

    with TestClient(create_app(path, read_only=True)) as client:
        assert client.get("/").json()["mode"] == "READ_ONLY"
        assert cypher(client, "MATCH (n:Person) RETURN n.name AS name")["rows"] == [{"name": "Ada"}]
        assert client.post("/cypher", json={"query": "CREATE (:Person {id: 3})"}).status_code == 400


def test_default_cors_accepts_browser_request_headers(tmp_path):
    with TestClient(create_app(tmp_path / "graph.kuzu")) as client:
        headers = {"Origin": "https://cloud.kineviz.com"}
        requested_headers = "content-type, x-requested-with"
        preflight = client.options("/kuzudb/default", headers={
            **headers,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": requested_headers,
        })
        assert preflight.status_code == 200, preflight.text
        assert preflight.headers["Access-Control-Allow-Origin"] == "*"
        assert preflight.headers["Access-Control-Allow-Headers"] == requested_headers

        response = client.post("/kuzudb/default", headers=headers, json={"query": "RETURN 1"})
        assert response.json()["status"] == 0
        assert response.headers["Access-Control-Allow-Origin"] == "*"


def test_token_auth_and_cors(tmp_path):
    secret = "test-token"
    origin = "https://gxr.example"
    with TestClient(create_app(tmp_path / "graph.kuzu", token=secret, origins=[origin])) as client:
        assert client.get("/health").status_code == 200
        for url in ("/", "/schema"):
            assert client.get(url).status_code == 401
        for url in ("/cypher", "/kuzudb/default"):
            assert client.post(url, json={"query": "RETURN 1"}).status_code == 401
            assert client.post(url, json={"query": "RETURN 1"}, headers={"Authorization": "Bearer wrong"}).status_code == 401
            assert client.post(url, json={"query": "RETURN 1"}, headers={"Authorization": f"Bearer {secret}"}).status_code == 200
        assert client.get("/schema", headers={"X-API-Key": secret}).status_code == 200
        preflight = client.options("/cypher", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization, content-type",
        })
        assert preflight.status_code == 200
        assert preflight.headers["Access-Control-Allow-Origin"] == origin


def test_old_routes_keep_schema_and_result_envelopes(tmp_path):
    with TestClient(create_app(tmp_path / "graph.kuzu")) as client:
        root = "/kuzudb/legacy"
        assert client.post(root, json={}).json()["status"] == 1
        assert client.post(root, json={"query": "CALL TEST"}).json()["data"]["type"] == "GRAPH"
        response = client.post(root, json={"query": "CALL SCHEMA"}).json()
        schema = response["data"]["testdb"]
        assert schema["categories"]["Person"]["keys"] == ["name"]
        assert schema["relationships"]["Person_ActedIn_Movie"]["endCategory"] == "Movie"
        response = client.post("/kuzudb/default", json={"command": "RETURN $n AS n", "params": {"n": 2}}).json()
        assert response["status"] == 0
        assert response["data"]["data"] == [["n"], [2]]
        response = client.post(root, json={"query": "UNWIND [1,2] AS n RETURN n", "queryLimit": 1}).json()
        assert response["data"]["data"] == [["n"], [1]]
