# EXPERIMENTAL: This is a work in progress and is not ready for production use.

# Kuzu Neo4j-Compatible API Server

A Python implementation of an API server that can service Kuzu as if it's Neo4j, based on the existing Node.js database proxy codebase.

## Features

- **Neo4j-compatible API**: RESTful endpoints that mimic Neo4j's HTTP API
- **Cypher Query Support**: Execute Cypher queries against Kuzu database
- **Graph and Table Results**: Support for both graph and tabular query results
- **Error Handling**: Comprehensive error handling and validation
- **Health Monitoring**: Built-in health check endpoint
- **Schema Discovery**: Database schema information endpoint

## Prerequisites

- Python 3.8 or higher
- `uv` package manager (recommended) or pip
- Kuzu database

## Installation

1. **Clone or navigate to the project directory:**
   ```bash
   cd python_kuzu
   ```

2. **Install dependencies using `uv`:**
   ```bash
   uv sync
   ```

   Or using pip:
   ```bash
   pip install -r requirements.txt
   ```

## How `{name}` Works in API Routes

The `{name}` parameter in routes like `/kuzudb/{name}` is a logical database name for API compatibility with the Node.js proxy. **In the Python server, it does not select a different database.**

- You can use any string for `{name}` (e.g., `testdb`, `default`, `mydb`).
- The server always uses the database path you provided at startup.
- This allows clients/tools expecting the Node.js API to work without changes.

**Example:**

If you start the server with:
```bash
uv run python kuzu_neo4j_server.py ./my_kuzu_db
```
Then all of these are equivalent and will use `./my_kuzu_db`:
```bash
curl -X POST http://localhost:2899/kuzudb/testdb ...
curl -X POST http://localhost:2899/kuzudb/default ...
curl -X POST http://localhost:2899/kuzudb/anything ...
```

## Usage

### Starting the Server

Start the server by providing the path to your Kuzu database:

```bash
uv run python kuzu_neo4j_server.py <path_to_kuzu_db>
```

**Examples:**
```bash
# Use an existing database
uv run python kuzu_neo4j_server.py /data/kuzu/my_database

# Create a new database in current directory
uv run python kuzu_neo4j_server.py ./my_kuzu_db
```

The server will start on `http://localhost:2899` by default.

You can now use any `{name}` in your API calls as described above.

## API Endpoints

The Python implementation supports the exact same routes as the Node.js version:

#### 1. Main Query Endpoint
**POST** `/kuzudb/{name}`

Execute queries against a specific Kuzu database instance.

**Request Body:**
```json
{
  "query": "MATCH (p:Person) RETURN p.name as name LIMIT 5"
}
```

**Alternative query parameter names:**
```json
{
  "sql": "SELECT * FROM Person LIMIT 5"
}
```
```json
{
  "cypher": "MATCH (p:Person) RETURN p"
}
```
```json
{
  "command": "CALL show_tables() RETURN *"
}
```

**Response:**
```json
{
  "data": {
    "data": [
      ["name"],
      ["Al Pacino"],
      ["Robert De Nero"]
    ],
    "type": "TABLE",
    "summary": {
      "version": "0.10.0",
      "storageVersion": "0.10.0"
    }
  },
  "status": 0,
  "message": "Successful"
}
```

**Note:** The Node.js API only supports the main `/kuzudb/{name}` endpoint. Sub-routes like `/query`, `/schema`, and `/health` are not supported and will return 404 errors.

## Testing

### Automated Tests

Run the comprehensive test suite:

```bash
uv run python test_api.py
```

This will test all Node.js compatible endpoints including:
- Test data creation
- Graph queries
- Table queries
- Error handling
- Node.js response format
- Missing query parameter handling

### Interactive Testing

Run interactive mode for manual query testing:

```bash
uv run python test_api.py --interactive
```

### Quick Curl Tests

Run quick tests using curl:

```bash
./test_curl.sh
```

**Note:** This requires `jq` to be installed for JSON formatting.

### Manual Testing Examples

#### Test Node.js Compatible Routes
```bash
# Main kuzudb route (only supported endpoint)
curl -X POST http://localhost:2899/kuzudb/testdb \
  -H "Content-Type: application/json" \
  -d '{
    "query": "RETURN 1 as test_value, \"Hello World\" as message"
  }'

# Test different query parameter names
curl -X POST http://localhost:2899/kuzudb/testdb \
  -H "Content-Type: application/json" \
  -d '{
    "cypher": "MATCH (p:Person)-[r:ActedIn]->(m:Movie) RETURN p, r, m LIMIT 2"
  }'

curl -X POST http://localhost:2899/kuzudb/testdb \
  -H "Content-Type: application/json" \
  -d '{
    "command": "CALL show_tables() RETURN *"
  }'

# Test unsupported endpoints (will return 404)
curl -X POST http://localhost:2899/kuzudb/testdb/query \
  -H "Content-Type: application/json" \
  -d '{"query": "RETURN 1"}'

curl -X GET http://localhost:2899/kuzudb/testdb/schema

curl -X GET http://localhost:2899/kuzudb/testdb/health
```

## Query Examples

### Create Test Data
```cypher
CALL test()
```

### Basic Queries
```cypher
RETURN 1 as test_value, 'Hello World' as message
```

### Graph Queries
```cypher
MATCH (p:Person)-[r:ActedIn]->(m:Movie) 
RETURN p, r, m 
LIMIT 5
```

### Table Queries
```cypher
MATCH (p:Person) 
RETURN p.name as name, p.birthDate as birth_date 
LIMIT 10
```

### Parameterized Queries
```cypher
MATCH (p:Person) 
WHERE p.name = $name 
RETURN p
```

## Configuration

### Environment Variables

- `MAX_QUERY_RESULTS`: Maximum number of results (default: 20000)
- `QUERY_TIMEOUT`: Query timeout in milliseconds (default: 60000)

### Server Configuration

The server runs on:
- **Host**: `0.0.0.0` (all interfaces)
- **Port**: `2899`
- **Log Level**: `info`

## Error Handling

The API returns structured error responses:

```json
{
  "status": 1,
  "message": "Query execution failed",
  "error": "Detailed error message"
}
```

Common error scenarios:
- Invalid Cypher syntax
- Database connection issues
- Query timeout
- Missing parameters

## Development

### Project Structure
```
python_kuzu/
├── kuzu_neo4j_server.py    # Main server implementation
├── test_api.py             # Comprehensive test suite
├── test_curl.sh            # Quick curl tests
├── pyproject.toml          # Project configuration
└── README.md               # This file
```

### Adding New Features

1. **New Endpoints**: Add routes to the FastAPI app in `create_app()`
2. **Query Processing**: Extend `