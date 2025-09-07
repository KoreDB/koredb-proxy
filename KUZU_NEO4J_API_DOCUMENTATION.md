# Kuzu Neo4j-Compatible API Documentation

## Overview

This document provides the API definitions and data structures for creating a Python version of an API server that can service Kuzu as if it's Neo4j. The implementation is based on the existing Node.js database proxy codebase that already supports both Kuzu and Neo4j.

## Architecture Overview

The simplified Python implementation uses:
- **Single Kuzu Database**: One database per server instance
- **Command Line Interface**: Database path specified as command line argument
- **RESTful API**: Simple endpoints for query execution and schema retrieval
- **Neo4j-Compatible Results**: Results formatted to match Neo4j API responses

## Server Usage

### Command Line Interface

```bash
python kuzu_neo4j_server.py <path_to_kuzu_db>
```

**Arguments:**
- `path_to_kuzu_db`: Path to the Kuzu database directory

**Examples:**
```bash
# Use existing database
python kuzu_neo4j_server.py /data/kuzu/my_database

# Create new database
python kuzu_neo4j_server.py ./my_kuzu_db

# Use relative path
python kuzu_neo4j_server.py ../databases/project_db
```

### Server Behavior

1. **Database Initialization**: Creates database directory if it doesn't exist
2. **Connection Management**: Maintains single connection to specified database
3. **Port**: Runs on `http://localhost:2899` by default
4. **Single Session**: One database per server instance

## Core API Endpoints

### 1. Query Execution Endpoint

**Endpoint**: `POST /api/query`

**Purpose**: Execute Cypher queries against the Kuzu database

**Request Body**:
```json
{
  "query": "MATCH (n:Person) RETURN n LIMIT 10",
  "params": {},
  "timeout": 60000
}
```

**Response Structure**:
```json
{
  "status": 0,
  "message": "Query executed successfully",
  "data": {
    "type": "GRAPH|TABLE",
    "data": {
      "nodes": [...],
      "relationships": [...]
    },
    "summary": {
      "version": "0.10.0",
      "storageVersion": "0.10.0",
      "timestamp": "2024-01-01T12:00:00",
      "database_path": "/path/to/database"
    }
  }
}
```

### 2. Schema Information Endpoint

**Endpoint**: `GET /api/schema`

**Purpose**: Retrieve database schema information

**Response**:
```json
{
  "status": 0,
  "message": "Schema retrieved successfully",
  "data": {
    "type": "SCHEMA",
    "data": [
      ["table_name", "table_type", "column_name", "data_type"],
      ["Person", "NODE", "name", "STRING"],
      ["Movie", "NODE", "title", "STRING"],
      ["ActedIn", "REL", "role", "STRING"]
    ],
    "summary": {
      "version": "0.10.0",
      "storageVersion": "0.10.0",
      "timestamp": "2024-01-01T12:00:00",
      "database_path": "/path/to/database"
    }
  }
}
```

### 3. Health Check Endpoint

**Endpoint**: `GET /health`

**Purpose**: Check server and database health

**Response**:
```json
{
  "status": "healthy",
  "timestamp": "2024-01-01T12:00:00",
  "database_path": "/path/to/database"
}
```

## Data Structures

### Node Structure
```python
class Node:
    def __init__(self, id, labels, properties):
        self.id = f"{id['table']}:{id['offset']}"  # Kuzu internal ID format
        self.labels = labels  # List of label strings
        self.properties = properties  # Dictionary of property key-value pairs
```

### Relationship Structure
```python
class Relationship:
    def __init__(self, id, start_node_id, end_node_id, type, properties):
        self.id = f"{id['table']}:{id['offset']}"  # Kuzu internal ID format
        self.startNodeId = f"{start_node_id['table']}:{start_node_id['offset']}"
        self.endNodeId = f"{end_node_id['table']}:{end_node_id['offset']}"
        self.type = type  # Relationship type string
        self.properties = properties  # Dictionary of property key-value pairs
```

### Query Result Structure
```python
class QueryResult:
    def __init__(self, data, result_type, summary):
        self.data = data  # Either graph data or table data
        self.type = result_type  # "GRAPH", "TABLE", or "SCHEMA"
        self.summary = summary  # Metadata about the query execution
```

## Kuzu Query Processing

### Query Transformation Rules

1. **Automatic LIMIT Addition**: If a query contains RETURN but no LIMIT, automatically add `LIMIT 20000`
2. **Special Commands Support**:
   - `CALL schema()` → Returns database schema
   - `CALL test()` → Creates test data
   - `CALL reset()` → Resets database
   - `SHOW DATABASES` → Lists database tables
   - `SHOW TABLES` → Lists database tables

### Query Preprocessing

```python
def preprocess_query(query: str) -> str:
    """
    Preprocess Kuzu query to handle special cases and transformations
    """
    query_lower = query.lower().strip()
    
    # Handle schema requests
    if "call schema" in query_lower:
        return "CALL show_tables() RETURN *"
    
    # Handle test data creation
    if "call test" in query_lower:
        return create_test_data_query()
    
    # Handle database listing
    if any(cmd in query_lower for cmd in ["show databases", "call list", "call dbs", "show tables"]):
        return "CALL show_tables() RETURN *"
    
    # Add automatic LIMIT if missing
    if "return" in query_lower and "limit" not in query_lower:
        query = f"{query.rstrip(';')} LIMIT 20000"
    
    return query
```

### Result Conversion

```python
def convert_cypher_result_to_graph(results: list) -> dict:
    """
    Convert Kuzu query results to Neo4j-compatible graph format
    """
    nodes = []
    relationships = []
    tables = []
    
    for row in results:
        is_table = False
        for key, item in row.items():
            if hasattr(item, '_nodes'):
                # Handle node collections
                for node in item._nodes:
                    nodes.append(create_node(node))
            elif hasattr(item, '_rels'):
                # Handle relationship collections
                for rel in item._rels:
                    relationships.append(create_relationship(rel))
            elif hasattr(item, '_src') and hasattr(item, '_dst'):
                # Handle single relationship
                relationships.append(create_relationship(item))
            elif hasattr(item, '_label'):
                # Handle single node
                nodes.append(create_node(item))
            else:
                is_table = True
        
        if is_table:
            tables.append(row)
    
    if tables and not (nodes or relationships):
        return {
            "data": convert_to_table_format(tables),
            "type": "TABLE",
            "summary": get_kuzu_summary()
        }
    
    return {
        "data": {
            "nodes": nodes,
            "relationships": relationships
        },
        "type": "GRAPH",
        "summary": get_kuzu_summary()
    }
```

## Database Management

### Database Path Structure
```
/path/to/kuzu/database/
├── catalog.kz
├── metadata.kz
└── data.kz
```

### Database Operations

The simplified server focuses on query execution rather than database management. Database creation and deletion should be handled at the file system level:

```bash
# Create new database directory
mkdir -p /path/to/new_database

# Start server with new database
python kuzu_neo4j_server.py /path/to/new_database

# Remove database directory (when server is stopped)
rm -rf /path/to/database
```

## Error Handling

### Error Response Format
```json
{
  "status": 1,
  "message": "Error description",
  "error": "Detailed error message"
}
```

### Common Error Types
1. **Query Syntax Error**: Invalid Cypher syntax
2. **Database Connection Error**: Unable to connect to Kuzu database
3. **Permission Error**: Insufficient permissions for database directory
4. **Timeout Error**: Query execution exceeded timeout limit
5. **File System Error**: Database directory issues

## Configuration

### Server Configuration
```python
class KuzuServerConfig:
    def __init__(self):
        self.port = 2899
        self.max_query_results = 20000
        self.query_timeout = 60000
        self.kuzu_version = "0.10.0"
        self.kuzu_storage_version = "0.10.0"
```

### Environment Variables
- `PORT`: Server port (default: 2899)
- `MAX_QUERY_RESULTS`: Maximum results per query (default: 20000)
- `QUERY_TIMEOUT`: Query timeout in milliseconds (default: 60000)

## Implementation Notes

### Python Dependencies
```python
# Required packages for Python implementation
requirements = [
    "fastapi>=0.68.0",
    "uvicorn>=0.15.0",
    "pydantic>=1.8.0",
    "python-multipart>=0.0.5",
    "kuzu>=0.10.0",  # Kuzu Python client
    "asyncio",
    "python-dotenv>=0.19.0"
]
```

### Key Implementation Considerations

1. **Single Connection**: Maintains one connection to the specified database
2. **Connection Management**: Proper connection initialization and cleanup
3. **Error Recovery**: Implement proper error handling and recovery mechanisms
4. **CORS Support**: Enable CORS for web client access
5. **Logging**: Comprehensive logging for debugging and monitoring
6. **Health Monitoring**: Health check endpoint for monitoring

### Performance Optimizations

1. **Connection Reuse**: Single connection per server instance
2. **Result Streaming**: Stream large result sets
3. **Memory Management**: Proper memory cleanup after queries
4. **Timeout Handling**: Implement query timeouts to prevent hanging
5. **Query Caching**: Cache frequently executed queries (future enhancement)

## Migration from Node.js

### Key Differences

1. **Single Database**: One database per server vs multiple databases
2. **Simplified API**: Fewer endpoints focused on core functionality
3. **Command Line Interface**: Database path as command line argument
4. **Connection Model**: Single connection vs connection pooling

### Compatibility Layer

The Python implementation provides a simplified but compatible API interface that can be used as a drop-in replacement for basic Neo4j operations.

## Testing

### Test Cases

1. **Basic Query Execution**: Simple MATCH queries
2. **Complex Queries**: Multi-hop traversals and aggregations
3. **Schema Operations**: Retrieving database schema
4. **Error Handling**: Invalid queries and edge cases
5. **Performance**: Large dataset queries
6. **Health Monitoring**: Health check functionality

### Test Data

Use the built-in test data generation:
```cypher
CALL test()
```

This creates a simple movie database with:
- Person nodes (Al Pacino, Robert De Niro)
- Movie nodes (The Godfather: Part II)
- ActedIn relationships

### Example Usage

```bash
# Start server with test database
python kuzu_neo4j_server.py ./test_db

# In another terminal, test the API
curl -X POST "http://localhost:2899/api/query" \
  -H "Content-Type: application/json" \
  -d '{"query": "CALL test()"}'

curl -X POST "http://localhost:2899/api/query" \
  -H "Content-Type: application/json" \
  -d '{"query": "MATCH (n:Person) RETURN n LIMIT 10"}'

curl -X GET "http://localhost:2899/api/schema"

curl -X GET "http://localhost:2899/health"
```

## Conclusion

This simplified documentation provides a comprehensive guide for implementing a Python API server that can service Kuzu as if it's Neo4j. The implementation focuses on core functionality with a single database per server instance, making it easier to deploy and manage.

The key benefits of this simplified approach:
- **Easier Deployment**: Single database path configuration
- **Simplified Management**: No complex database routing
- **Better Performance**: Single connection model
- **Reduced Complexity**: Fewer endpoints and configurations
- **Clear Separation**: One server instance per database

This approach is ideal for scenarios where you need to serve a specific Kuzu database with Neo4j-compatible API access. 