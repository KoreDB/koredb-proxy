# Kuzu Neo4j-Compatible API Server - Python Implementation

This is a Python implementation of an API server that can service Kuzu as if it's Neo4j, based on the existing Node.js database proxy codebase.

## Overview

The Python implementation provides a simplified API interface that serves a single Kuzu database with Neo4j-compatible endpoints. The server takes a database path as a command line argument and maintains a single connection to that database.

## Features

- **Single Database Support**: One database per server instance
- **Neo4j-Compatible API**: REST endpoints for query execution
- **Cypher Query Support**: Full OpenCypher query language support
- **Schema Information**: Retrieve database schema information
- **Graph and Table Results**: Support for both graph and tabular result formats
- **Error Handling**: Comprehensive error handling and recovery
- **CORS Support**: Cross-origin resource sharing enabled
- **Health Monitoring**: Health check endpoint for monitoring
- **Command Line Interface**: Simple database path configuration
- **uv-based Environment Management**: Fast, modern Python dependency and environment management

## Prerequisites

- Python 3.11 or higher
- Kuzu database engine
- [uv](https://github.com/astral-sh/uv) (install with `pip install uv`)
- Sufficient disk space for database storage

## Installation & Environment Management

This project uses [uv](https://github.com/astral-sh/uv) for dependency and environment management. You do **not** need to manually create a virtual environment or use `requirements.txt`.

1. **Install dependencies and create the environment:**
   ```bash
   uv sync
   ```
   This will create a `.venv` and install all dependencies from `pyproject.toml`.

2. **(Optional) Activate the environment shell:**
   ```bash
   uv venv exec bash
   # or
   uv venv exec zsh
   ```
   You can also use `uv run ...` to run commands directly in the environment without activating it.

## Usage

### Starting the Server

```bash
uv run python kuzu_neo4j_server.py <path_to_kuzu_db>
```

**Arguments:**
- `path_to_kuzu_db`: Path to the Kuzu database directory

**Examples:**
```bash
# Use existing database
uv run python kuzu_neo4j_server.py /data/kuzu/my_database

# Create new database
uv run python kuzu_neo4j_server.py ./my_kuzu_db

# Use relative path
uv run python kuzu_neo4j_server.py ../databases/project_db
```

The server will start on `http://localhost:2899` by default.

### API Endpoints

#### 1. Execute Query
```bash
curl -X POST "http://localhost:2899/api/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "MATCH (n:Person) RETURN n LIMIT 10",
    "params": {},
    "timeout": 60000
  }'
```

#### 2. Get Schema
```bash
curl -X GET "http://localhost:2899/api/schema"
```

#### 3. Health Check
```bash
curl -X GET "http://localhost:2899/health"
```

### Example Queries

#### Create Test Data
```cypher
CALL test()
```

#### Basic Node Query
```cypher
MATCH (n:Person) RETURN n LIMIT 10
```

#### Relationship Query
```cypher
MATCH (p:Person)-[r:ActedIn]->(m:Movie) RETURN p, r, m
```

#### Schema Information
```cypher
CALL schema()
```

#### List All Tables
```cypher
SHOW TABLES
```

## Configuration

### Environment Variables

- `PORT`: Server port (default: `2899`)
- `MAX_QUERY_RESULTS`: Maximum results per query (default: `20000`)
- `QUERY_TIMEOUT`: Query timeout in milliseconds (default: `60000`)

### Server Configuration

The server can be configured by modifying the constants in `kuzu_neo4j_server.py`:

```python
# Constants
MAX_QUERY_RESULTS = 20000
QUERY_TIMEOUT = 60000
KUZU_VERSION = "0.10.0"
KUZU_STORAGE_VERSION = "0.10.0"
```

## Database Storage

Databases are stored in the specified directory structure:
```
/path/to/kuzu/database/
├── catalog.kz
├── metadata.kz
└── data.kz
```

## Response Formats

### Successful Query Response
```json
{
  "status": 0,
  "message": "Query executed successfully",
  "data": {
    "type": "GRAPH",
    "data": {
      "nodes": [
        {
          "id": "0:0",
          "labels": ["Person"],
          "properties": {
            "name": "Al Pacino",
            "birthDate": "1940-04-25"
          }
        }
      ],
      "relationships": [
        {
          "id": "1:0",
          "startNodeId": "0:0",
          "endNodeId": "2:0",
          "type": "ActedIn",
          "properties": {}
        }
      ]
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

### Error Response
```json
{
  "status": 1,
  "message": "Query execution failed",
  "error": "Detailed error message"
}
```

### Health Check Response
```json
{
  "status": "healthy",
  "timestamp": "2024-01-01T12:00:00",
  "database_path": "/path/to/database"
}
```

## Development

### Running Tests

1. **Install dev dependencies:**
   ```bash
   uv pip install -e .[dev]
   ```
2. **Run tests:**
   ```bash
   uv run pytest
   ```

### Code Structure

- `KuzuQueryProcessor`: Processes queries and converts results
- `main()`: Command line interface and server initialization
- FastAPI endpoints: REST API interface

### Adding New Features

1. **New Endpoints**: Add new FastAPI route handlers
2. **Query Processing**: Extend `KuzuQueryProcessor` for new query types
3. **Result Conversion**: Add new result format converters
4. **Error Handling**: Add specific error types and handlers

## Troubleshooting

### Common Issues

1. **Import Error for Kuzu**:
   ```bash
   uv pip install kuzu
   # or
   pip install kuzu
   ```

2. **Permission Denied for Database Directory**:
   ```bash
   sudo mkdir -p /path/to/database
   sudo chown $USER:$USER /path/to/database
   ```

3. **Port Already in Use**:
   ```bash
   # Change port in the script or use a different port
   export PORT=2898
   uv run python kuzu_neo4j_server.py /path/to/database
   ```

4. **Memory Issues with Large Queries**:
   - Reduce `MAX_QUERY_RESULTS`
   - Implement result streaming
   - Add query timeout

5. **Database Path Not Found**:
   ```bash
   # The server will create the directory if it doesn't exist
   uv run python kuzu_neo4j_server.py ./new_database
   ```

### Logging

Enable debug logging by modifying the logging configuration:

```python
logging.basicConfig(level=logging.DEBUG)
```

## Performance Considerations

1. **Single Connection**: One connection per server instance for better performance
2. **Query Caching**: Cache frequently executed queries (future enhancement)
3. **Result Streaming**: Stream large result sets
4. **Memory Management**: Proper cleanup after queries
5. **Timeout Handling**: Implement query timeouts to prevent hanging

## Security

1. **Input Validation**: All inputs are validated using Pydantic
2. **Query Sanitization**: Queries are preprocessed and validated
3. **Error Handling**: Sensitive information is not exposed in error messages
4. **CORS Configuration**: Configure CORS appropriately for production
5. **File System Security**: Ensure proper permissions on database directory

## Migration from Node.js

The Python implementation provides a simplified but compatible API interface. Key differences:

1. **Single Database**: One database per server vs multiple databases
2. **Simplified API**: Fewer endpoints focused on core functionality
3. **Command Line Interface**: Database path as command line argument
4. **Connection Model**: Single connection vs connection pooling

## Example Workflow

### 1. Create and Start Server
```bash
# Create a new database directory
mkdir -p ./my_kuzu_db

# Start the server
uv run python kuzu_neo4j_server.py ./my_kuzu_db
```

### 2. Test the API
```bash
# Create test data
curl -X POST "http://localhost:2899/api/query" \
  -H "Content-Type: application/json" \
  -d '{"query": "CALL test()"}'

# Query the data
curl -X POST "http://localhost:2899/api/query" \
  -H "Content-Type: application/json" \
  -d '{"query": "MATCH (n:Person) RETURN n LIMIT 10"}'

# Get schema
curl -X GET "http://localhost:2899/api/schema"

# Check health
curl -X GET "http://localhost:2899/health"
```

### 3. Stop Server and Cleanup
```bash
# Stop the server (Ctrl+C)
# Remove database if needed
rm -rf ./my_kuzu_db
```

## Contributing

1. Follow the existing code style
2. Add tests for new features
3. Update documentation
4. Ensure backward compatibility

## License

This implementation follows the same license as the original Node.js codebase.

## Support

For issues and questions:
1. Check the troubleshooting section
2. Review the API documentation
3. Check the original Node.js implementation for reference
4. Create an issue with detailed error information 