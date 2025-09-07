#!/bin/bash

# Simple curl-based test script for Kuzu Neo4j API
# Make sure the server is running before executing this script

BASE_URL="http://localhost:2899"

echo "🚀 Testing Kuzu Neo4j API with curl"
echo "📡 API Base URL: $BASE_URL"
echo ""

# Test Node.js compatible routes (only main kuzudb route is supported)
echo "=== Testing Node.js Compatible Routes ==="

echo "--- Main kuzudb route ---"
curl -s -X POST "$BASE_URL/kuzudb/testdb" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "RETURN 1 as test_value, \"Hello World\" as message"
  }' | jq .
echo ""

echo "--- Test different query parameter names ---"
curl -s -X POST "$BASE_URL/kuzudb/testdb" \
  -H "Content-Type: application/json" \
  -d '{
    "sql": "MATCH (p:Person) RETURN p.name as name LIMIT 3"
  }' | jq .
echo ""

curl -s -X POST "$BASE_URL/kuzudb/testdb" \
  -H "Content-Type: application/json" \
  -d '{
    "cypher": "MATCH (p:Person)-[r:ActedIn]->(m:Movie) RETURN p, r, m LIMIT 2"
  }' | jq .
echo ""

curl -s -X POST "$BASE_URL/kuzudb/testdb" \
  -H "Content-Type: application/json" \
  -d '{
    "command": "CALL show_tables() RETURN *"
  }' | jq .
echo ""

echo "--- Test missing query parameter (should return error) ---"
curl -s -X POST "$BASE_URL/kuzudb/testdb" \
  -H "Content-Type: application/json" \
  -d '{}' | jq .
echo ""

echo "--- Test create test data ---"
curl -s -X POST "$BASE_URL/kuzudb/testdb" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "CALL test()"
  }' | jq .
echo ""

echo "--- Test graph query ---"
curl -s -X POST "$BASE_URL/kuzudb/testdb" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "MATCH (p:Person)-[r:ActedIn]->(m:Movie) RETURN p, r, m LIMIT 3"
  }' | jq .
echo ""

echo "--- Test table query ---"
curl -s -X POST "$BASE_URL/kuzudb/testdb" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "MATCH (p:Person) RETURN p.name as name, p.birthDate as birth_date LIMIT 5"
  }' | jq .
echo ""

echo "--- Test unsupported endpoints (should return 404) ---"
echo "Schema endpoint:"
curl -s -X GET "$BASE_URL/kuzudb/testdb/schema"
echo ""

echo "Health endpoint:"
curl -s -X GET "$BASE_URL/kuzudb/testdb/health"
echo ""

echo "Query sub-route:"
curl -s -X POST "$BASE_URL/kuzudb/testdb/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "RETURN 1 as test"
  }'
echo ""

echo "✅ All tests completed!" 