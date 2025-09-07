#!/usr/bin/env python3
"""
Test script for Kuzu Neo4j-Compatible API Server

This script tests all the main endpoints and functionality of the API server.
Make sure the server is running before executing this script.

Usage: python test_api.py
"""

import requests
import json
import time
import sys
import os
import shutil
import subprocess
from typing import Dict, Any

# API Configuration
BASE_URL = "http://localhost:2899"
API_ENDPOINTS = {
    # Only the main kuzudb route is supported in Node.js
    "kuzudb_query": f"{BASE_URL}/kuzudb/testdb"
}

# Database configuration
TEST_DB_PATH = "./kuzu_db"

def cleanup_database():
    """Clean up the test database directory"""
    print("🧹 Cleaning up test database...")
    
    # Kill any running server processes
    try:
        subprocess.run(["pkill", "-f", "kuzu_neo4j_server"], 
                      capture_output=True, check=False)
        time.sleep(1)  # Give time for processes to terminate
    except Exception as e:
        print(f"   Note: Could not kill existing server processes: {e}")
    
    # Remove the database directory if it exists
    if os.path.exists(TEST_DB_PATH):
        try:
            shutil.rmtree(TEST_DB_PATH)
            print(f"   ✅ Removed old database: {TEST_DB_PATH}")
        except Exception as e:
            print(f"   ⚠️  Could not remove database directory: {e}")
    else:
        print(f"   ℹ️  No existing database found at: {TEST_DB_PATH}")

def start_server():
    """Start the Kuzu server in the background"""
    print("🚀 Starting Kuzu server...")
    
    try:
        # Start server in background
        process = subprocess.Popen(
            ["uv", "run", "python", "kuzu_neo4j_server.py", TEST_DB_PATH],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        # Wait for server to start
        print("   ⏳ Waiting for server to start...")
        time.sleep(3)
        
        # Check if server is running
        try:
            response = requests.post(f"{BASE_URL}/kuzudb/testdb", 
                                   json={"query": "RETURN 1 as test"}, 
                                   timeout=5)
            if response.status_code == 200:
                print("   ✅ Server started successfully")
                return process
            else:
                print(f"   ❌ Server health check failed: {response.status_code}")
                return None
        except requests.exceptions.RequestException:
            print("   ❌ Server not responding")
            return None
            
    except Exception as e:
        print(f"   ❌ Failed to start server: {e}")
        return None

def stop_server(process):
    """Stop the server process"""
    if process:
        print("🛑 Stopping server...")
        try:
            process.terminate()
            process.wait(timeout=5)
            print("   ✅ Server stopped")
        except subprocess.TimeoutExpired:
            process.kill()
            print("   ⚠️  Server forcefully killed")
        except Exception as e:
            print(f"   ⚠️  Error stopping server: {e}")

def print_separator(title: str):
    """Print a formatted separator with title"""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")

def print_result(test_name: str, success: bool, response: requests.Response = None, data: Dict[str, Any] = None):
    """Print formatted test result"""
    status_icon = "✅" if success else "❌"
    print(f"{status_icon} {test_name}")
    
    if response:
        print(f"   Status Code: {response.status_code}")
        
        if data:
            print(f"   Response: {json.dumps(data, indent=2)}")
        
        if not success:
            print(f"   Error: {response.text}")
    else:
        # For tests that don't have a single response (like batch tests)
        if success:
            print(f"   Status: All tests passed")
        else:
            print(f"   Status: Some tests failed")

def test_nodejs_compatible_routes():
    """Test Node.js compatible routes - only main kuzudb endpoint"""
    print_separator("Testing Node.js Compatible Routes")
    
    # Test data for all routes
    test_queries = [
        {"query": "RETURN 1 as test_value, 'Hello World' as message"},
        {"query": "MATCH (p:Person) RETURN p.name as name LIMIT 3"},
        {"cypher": "MATCH (p:Person)-[r:ActedIn]->(m:Movie) RETURN p, r, m LIMIT 2"},
        {"command": "CALL show_tables() RETURN *"}
    ]
    
    endpoint = API_ENDPOINTS["kuzudb_query"]
    all_success = True
    
    print(f"\n🔗 Testing main kuzudb route: {endpoint}")
    
    for i, query_data in enumerate(test_queries):
        try:
            response = requests.post(endpoint, json=query_data)
            data = response.json()
            
            # Check Node.js response format
            success = (response.status_code == 200 and 
                      data.get("status") == 0 and 
                      "data" in data and 
                      "data" in data["data"])
            
            print(f"   Query {i+1}: {'✅' if success else '❌'} - {list(query_data.keys())[0]}")
            
            if not success:
                all_success = False
                print(f"      Error: {data.get('message', 'Unknown error')}")
            
        except Exception as e:
            print(f"   Query {i+1}: ❌ - Error: {e}")
            all_success = False
    
    print_result("Node.js Compatible Routes", all_success, None, None)
    return all_success

def test_nodejs_response_format():
    """Test that Node.js compatible routes return the exact same format as Node.js"""
    print_separator("Testing Node.js Response Format")
    
    query_data = {"query": "RETURN 1 as test_value, 'Hello World' as message"}
    
    try:
        # Test the Node.js compatible route
        response = requests.post(API_ENDPOINTS["kuzudb_query"], json=query_data)
        data = response.json()
        
        # Check if response has the exact Node.js format
        has_correct_format = (
            response.status_code == 200 and
            "data" in data and
            "status" in data and
            "message" in data and
            isinstance(data["status"], int)
        )
        
        print_result("Node.js Response Format", has_correct_format, response, data)
        
        if has_correct_format:
            print(f"   ✅ Status: {data['status']}")
            print(f"   ✅ Message: {data['message']}")
            print(f"   ✅ Data type: {data.get('data', {}).get('type', 'N/A')}")
        
        return has_correct_format
    except Exception as e:
        print(f"❌ Node.js Response Format - Error: {e}")
        return False

def test_missing_query_parameter():
    """Test error handling when query parameter is missing (Node.js behavior)"""
    print_separator("Testing Missing Query Parameter")
    
    # Test with empty body
    try:
        response = requests.post(API_ENDPOINTS["kuzudb_query"], json={})
        data = response.json()
        
        # Should return error status 1 with specific message
        success = (
            response.status_code == 200 and 
            data.get("status") == 1 and 
            "query parameter is required" in data.get("message", "")
        )
        
        print_result("Missing Query Parameter", success, response, data)
        return success
    except Exception as e:
        print(f"❌ Missing Query Parameter - Error: {e}")
        return False

def test_create_test_data():
    """Test creating test data using Node.js compatible route"""
    print_separator("Testing Test Data Creation")
    
    query_data = {"query": "CALL test()"}
    
    try:
        response = requests.post(API_ENDPOINTS["kuzudb_query"], json=query_data)
        data = response.json()
        
        success = response.status_code == 200 and data.get("status") == 0
        print_result("Create Test Data", success, response, data)
        
        return success
    except Exception as e:
        print(f"❌ Create Test Data - Error: {e}")
        return False

def test_graph_query():
    """Test graph query that returns nodes and relationships"""
    print_separator("Testing Graph Query")
    
    query_data = {"query": "MATCH (p:Person)-[r:ActedIn]->(m:Movie) RETURN p, r, m LIMIT 5"}
    
    try:
        response = requests.post(API_ENDPOINTS["kuzudb_query"], json=query_data)
        data = response.json()
        
        success = response.status_code == 200 and data.get("status") == 0
        print_result("Graph Query", success, response, data)
        
        # Check if we got graph data
        if success and data.get("data", {}).get("type") == "GRAPH":
            graph_data = data["data"]["data"]
            nodes_count = len(graph_data.get("nodes", []))
            rels_count = len(graph_data.get("relationships", []))
            print(f"   📊 Graph Data: {nodes_count} nodes, {rels_count} relationships")
        
        return success
    except Exception as e:
        print(f"❌ Graph Query - Error: {e}")
        return False

def test_table_query():
    """Test table query that returns tabular data"""
    print_separator("Testing Table Query")
    
    query_data = {"query": "MATCH (p:Person) RETURN p.name as name, p.birthDate as birth_date LIMIT 3"}
    
    try:
        response = requests.post(API_ENDPOINTS["kuzudb_query"], json=query_data)
        data = response.json()
        
        success = response.status_code == 200 and data.get("status") == 0
        print_result("Table Query", success, response, data)
        
        # Check if we got table data
        if success and data.get("data", {}).get("type") == "TABLE":
            table_data = data["data"]["data"]
            if table_data:
                print(f"   📊 Table Data: {len(table_data)-1} rows, {len(table_data[0])} columns")
                print(f"   📋 Headers: {table_data[0]}")
        
        return success
    except Exception as e:
        print(f"❌ Table Query - Error: {e}")
        return False

def test_error_handling():
    """Test error handling with invalid queries"""
    print_separator("Testing Error Handling")
    
    # Test invalid Cypher syntax
    invalid_query = {"query": "MATCH (p:Person RETURN p"}  # Missing closing parenthesis
    
    try:
        response = requests.post(API_ENDPOINTS["kuzudb_query"], json=invalid_query)
        data = response.json()
        
        # Should return error status
        success = response.status_code == 200 and data.get("status") == 1
        print_result("Invalid Syntax Query", success, response, data)
        
        return success
    except Exception as e:
        print(f"❌ Invalid Syntax Query - Error: {e}")
        return False

def test_schema_endpoint():
    """Test schema endpoint - NOT SUPPORTED in Node.js"""
    print_separator("Testing Schema Endpoint")
    
    try:
        # This endpoint doesn't exist in Node.js, so we expect a 404
        response = requests.get(f"{BASE_URL}/kuzudb/testdb/schema")
        
        # Should return 404 since this endpoint doesn't exist in Node.js
        success = response.status_code == 404
        print(f"   Schema endpoint: {'✅' if success else '❌'} - Expected 404, got {response.status_code}")
        
        print_result("Schema Endpoint", success, None, None)
        return success
        
    except Exception as e:
        print(f"   Schema endpoint: ❌ - Error: {e}")
        print_result("Schema Endpoint", False, None, None)
        return False

def test_health_endpoint():
    """Test health endpoint - NOT SUPPORTED in Node.js"""
    print_separator("Testing Health Endpoint")
    
    try:
        # This endpoint doesn't exist in Node.js, so we expect a 404
        response = requests.get(f"{BASE_URL}/kuzudb/testdb/health")
        
        # Should return 404 since this endpoint doesn't exist in Node.js
        success = response.status_code == 404
        print(f"   Health endpoint: {'✅' if success else '❌'} - Expected 404, got {response.status_code}")
        
        print_result("Health Endpoint", success, None, None)
        return success
        
    except Exception as e:
        print(f"   Health endpoint: ❌ - Error: {e}")
        print_result("Health Endpoint", False, None, None)
        return False

def run_all_tests():
    """Run all tests and provide summary"""
    print("🚀 Starting Kuzu Neo4j API Tests")
    print(f"📡 Testing API at: {BASE_URL}")
    
    # Clean up and start fresh
    cleanup_database()
    server_process = start_server()
    
    if not server_process:
        print("❌ Failed to start server. Exiting tests.")
        return False
    
    tests = [
        ("Create Test Data", test_create_test_data),
        ("Graph Query", test_graph_query),
        ("Table Query", test_table_query),
        ("Error Handling", test_error_handling),
        ("Node.js Compatible Routes", test_nodejs_compatible_routes),
        ("Node.js Response Format", test_nodejs_response_format),
        ("Missing Query Parameter", test_missing_query_parameter),
        ("Schema Endpoint (404)", test_schema_endpoint),
        ("Health Endpoint (404)", test_health_endpoint),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} - Test function error: {e}")
            results.append((test_name, False))
    
    # Print summary
    print_separator("Test Summary")
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    print(f"📊 Results: {passed}/{total} tests passed")
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {status} - {test_name}")
    
    if passed == total:
        print("\n🎉 All tests passed! The API is working correctly.")
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Check the output above for details.")
    
    # Clean up
    stop_server(server_process)
    
    return passed == total

def interactive_test():
    """Interactive test mode for manual query testing"""
    print_separator("Interactive Test Mode")
    print("Enter Cypher queries to test (type 'quit' to exit):")
    
    while True:
        try:
            query = input("\n🔍 Enter query: ").strip()
            
            if query.lower() in ['quit', 'exit', 'q']:
                break
            
            if not query:
                continue
            
            query_data = {"query": query}
            
            print("⏳ Executing query...")
            response = requests.post(API_ENDPOINTS["kuzudb_query"], json=query_data)
            data = response.json()
            
            if response.status_code == 200 and data.get("status") == 0:
                print("✅ Query executed successfully")
                print(f"📊 Result type: {data.get('data', {}).get('type', 'Unknown')}")
                print(f"📋 Response: {json.dumps(data, indent=2)}")
            else:
                print("❌ Query failed")
                print(f"📋 Error: {json.dumps(data, indent=2)}")
                
        except KeyboardInterrupt:
            print("\n👋 Exiting interactive mode...")
            break
        except Exception as e:
            print(f"❌ Error: {e}")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--interactive":
        interactive_test()
    else:
        success = run_all_tests()
        sys.exit(0 if success else 1) 