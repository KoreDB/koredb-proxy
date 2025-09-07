# Debug Guide for Kuzu Neo4j Server

This guide explains the comprehensive debugging features added to the Kuzu Neo4j server to help track and diagnose crashes.

## New Features Added

### 1. Enhanced Logging System
- **File-based logging**: All logs are saved to `logs/` directory
- **Separate error logs**: Critical errors are logged to `logs/kuzu_errors.log`
- **Detailed logging**: Function names, line numbers, and timestamps
- **Performance tracking**: Query execution times and performance metrics

### 2. Crash Tracker
- **Automatic crash detection**: Records all exceptions with full context
- **Query history**: Tracks recent queries for debugging
- **System monitoring**: CPU, memory, and process information during crashes
- **Thread-safe**: Handles concurrent requests safely

### 3. Debug Endpoints
- **`/debug/crashes`**: Get crash statistics and debugging information
- **`/health`**: Check server and database health status

### 4. Query Validation
- **Input sanitization**: Prevents dangerous queries
- **Length limits**: Prevents extremely long queries
- **Pattern detection**: Identifies potentially problematic queries

### 5. Performance Monitoring
- **Query timing**: Tracks execution time for each query
- **Success rates**: Monitors error vs. success ratios
- **Resource usage**: Tracks memory and CPU usage

## How to Use

### Starting the Server with Debug Mode

```bash
# Basic startup
uv run python kuzu_neo4j_server.py ./test_db

# With debug logging enabled
uv run python kuzu_neo4j_server.py ./test_db --debug

# Custom port
uv run python kuzu_neo4j_server.py ./test_db --port 3000
```

### Monitoring Crashes in Real-Time

#### 1. Check Debug Information
```bash
curl http://localhost:2899/debug/crashes
```

This returns:
```json
{
  "crash_info": {
    "crash_count": 2,
    "last_crash_time": "2024-01-15T10:30:45.123456",
    "last_crash_query": "MATCH (n) RETURN n LIMIT 1000000",
    "recent_queries": [...],
    "system_info": {
      "pid": 12345,
      "memory_mb": 256.5,
      "cpu_percent": 15.2,
      "thread_count": 8,
      "system_memory_percent": 65.3
    }
  },
  "processor_stats": {
    "uptime_seconds": 3600.5,
    "uptime_formatted": "1h 0m 0s",
    "total_queries": 150,
    "error_count": 2,
    "success_rate": 98.7,
    "database_path": "./test_db"
  }
}
```

#### 2. Health Check
```bash
curl http://localhost:2899/health
```

Returns:
```json
{
  "status": "healthy",
  "database": "connected",
  "timestamp": "2024-01-15T10:30:45.123456"
}
```

### Viewing Logs

#### Console Logs
The server shows INFO level logs in the console by default.

#### Detailed Logs
```bash
# View all logs
tail -f logs/kuzu_server.log

# View only errors
tail -f logs/kuzu_errors.log

# Search for specific queries
grep "MATCH (n)" logs/kuzu_server.log

# Search for crashes
grep "CRASH" logs/kuzu_errors.log
```

### Testing the Debug Features

Use the provided test script:
```bash
uv run python test_debug.py
```

This script will:
1. Test server endpoints
2. Send various queries (including potentially problematic ones)
3. Monitor for crashes
4. Show real-time statistics

## Debug Information Explained

### Crash Information
- **crash_count**: Total number of crashes since server start
- **last_crash_time**: Timestamp of the most recent crash
- **last_crash_query**: The query that caused the last crash
- **recent_queries**: Last 10 queries executed (for context)

### System Information
- **pid**: Process ID
- **memory_mb**: Current memory usage in MB
- **cpu_percent**: Current CPU usage percentage
- **thread_count**: Number of active threads
- **system_memory_percent**: Overall system memory usage

### Processor Statistics
- **uptime**: How long the server has been running
- **total_queries**: Total queries processed
- **error_count**: Total errors encountered
- **success_rate**: Percentage of successful queries

## Common Crash Scenarios and Solutions

### 1. Memory Issues
**Symptoms**: Server becomes unresponsive, high memory usage
**Debug Info**: Check `system_info.memory_mb` and `system_memory_percent`
**Solutions**: 
- Add query limits
- Implement pagination
- Monitor for memory leaks

### 2. Long-Running Queries
**Symptoms**: Queries hang, server becomes slow
**Debug Info**: Check query execution times in logs
**Solutions**:
- Add timeouts
- Optimize complex queries
- Use appropriate indexes

### 3. Database Connection Issues
**Symptoms**: Health check fails, database errors
**Debug Info**: Check `/health` endpoint
**Solutions**:
- Verify database path
- Check file permissions
- Restart database connection

### 4. Invalid Queries
**Symptoms**: Query validation errors
**Debug Info**: Check `last_crash_query` and validation messages
**Solutions**:
- Review query syntax
- Check for unsupported operations
- Validate input parameters

## Advanced Debugging

### Custom Logging
You can modify the logging level in the code:
```python
# In setup_logging()
console_handler.setLevel(logging.DEBUG)  # Show all logs
```

### Adding Custom Debug Points
```python
# Add custom debug logging
logger.debug(f"Processing item: {item}")
logger.info(f"Query completed: {query[:100]}...")
logger.warning(f"Potential issue: {warning}")
logger.error(f"Error occurred: {error}")
```

### Monitoring Specific Queries
```bash
# Monitor specific query patterns
grep "MATCH.*RETURN" logs/kuzu_server.log

# Monitor performance
grep "Query completed.*s" logs/kuzu_server.log

# Monitor errors
grep "Error executing query" logs/kuzu_errors.log
```

## Troubleshooting

### Server Won't Start
1. Check database path permissions
2. Verify Python dependencies: `uv sync`
3. Check logs for initialization errors

### No Logs Generated
1. Ensure `logs/` directory exists
2. Check file permissions
3. Verify logging configuration

### Debug Endpoints Not Working
1. Ensure server is running
2. Check endpoint URLs
3. Verify FastAPI routing

### Performance Issues
1. Monitor `/debug/crashes` endpoint
2. Check query execution times
3. Review system resource usage

## Best Practices

1. **Always run with debug mode** in development
2. **Monitor logs regularly** for patterns
3. **Use health checks** in production monitoring
4. **Set up log rotation** for production
5. **Monitor crash statistics** over time
6. **Document problematic queries** for future reference

## Example Debug Session

```bash
# 1. Start server with debug
uv run python kuzu_neo4j_server.py ./test_db --debug

# 2. In another terminal, monitor crashes
watch -n 5 'curl -s http://localhost:2899/debug/crashes | jq'

# 3. Send test queries
curl -X POST http://localhost:2899/kuzudb/testdb \
  -H "Content-Type: application/json" \
  -d '{"query": "MATCH (n) RETURN n LIMIT 1000000"}'

# 4. Check for crashes
curl http://localhost:2899/debug/crashes

# 5. View detailed logs
tail -f logs/kuzu_errors.log
```

This debug system will help you quickly identify and resolve issues that cause your server to crash, providing comprehensive information about what went wrong and when.
