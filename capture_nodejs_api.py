#!/usr/bin/env python3
"""
Script to capture API responses from Node.js Kuzu server and match Python API

This script will:
1. Test all available endpoints on the Node.js server
2. Capture the response formats
3. Generate a comparison report
4. Update the Python API to match Node.js responses
"""

import requests
import json
import time
import sys
from typing import Dict, Any, List
from dataclasses import dataclass

# Node.js server configuration
NODEJS_BASE_URL = "http://localhost:2900"
NODEJS_DB_NAME = "kuzu_db"

# Test queries to capture different response types
TEST_QUERIES = [
    {
        "name": "simple_return",
        "query": "RETURN 1 as test_value, 'Hello World' as message"
    },
    {
        "name": "create_test_data",
        "query": "CALL test()"
    },
    {
        "name": "node_query",
        "query": "MATCH (p:Person) RETURN p.name as name LIMIT 3"
    },
    {
        "name": "graph_query",
        "query": "MATCH (p:Person)-[r:ActedIn]->(m:Movie) RETURN p, r, m LIMIT 2"
    },
    {
        "name": "table_query",
        "query": "MATCH (p:Person) RETURN p.name as name, p.birthDate as birth_date LIMIT 5"
    },
    {
        "name": "schema_query",
        "query": "CALL show_tables() RETURN *"
    },
    {
        "name": "error_query",
        "query": "INVALID CYPHER QUERY"
    }
]

# Different query parameter names to test
QUERY_PARAM_NAMES = ["query", "sql", "cypher", "command"]

@dataclass
class APITestResult:
    """Result of an API test"""
    endpoint: str
    method: str
    request_data: Dict[str, Any]
    response_status: int
    response_data: Dict[str, Any]
    success: bool
    error: str = None

def test_nodejs_server_health():
    """Test if Node.js server is running"""
    try:
        response = requests.get(f"{NODEJS_BASE_URL}/test", timeout=5)
        return response.status_code == 200
    except Exception as e:
        print(f"❌ Node.js server not accessible: {e}")
        return False

def test_endpoint(endpoint: str, method: str = "GET", data: Dict[str, Any] = None) -> APITestResult:
    """Test a specific endpoint and capture the response"""
    url = f"{NODEJS_BASE_URL}{endpoint}"
    
    try:
        if method == "GET":
            response = requests.get(url, timeout=10)
        elif method == "POST":
            response = requests.post(url, json=data, timeout=10)
        else:
            return APITestResult(endpoint, method, data, 0, {}, False, "Unsupported method")
        
        success = response.status_code == 200
        response_data = {}
        
        if success:
            try:
                response_data = response.json()
            except:
                response_data = {"raw_text": response.text}
        
        return APITestResult(
            endpoint=endpoint,
            method=method,
            request_data=data or {},
            response_status=response.status_code,
            response_data=response_data,
            success=success,
            error=None if success else response.text
        )
        
    except Exception as e:
        return APITestResult(
            endpoint=endpoint,
            method=method,
            request_data=data or {},
            response_status=0,
            response_data={},
            success=False,
            error=str(e)
        )

def capture_all_api_responses() -> List[APITestResult]:
    """Capture responses from all Node.js API endpoints"""
    results = []
    
    print("🔍 Capturing Node.js API responses...")
    
    # Test main kuzudb endpoint with different query parameter names
    for param_name in QUERY_PARAM_NAMES:
        for query_test in TEST_QUERIES:
            endpoint = f"/kuzudb/{NODEJS_DB_NAME}"
            data = {param_name: query_test["query"]}
            
            print(f"   Testing {endpoint} with {param_name}: {query_test['name']}")
            result = test_endpoint(endpoint, "POST", data)
            results.append(result)
    
    # Test kuzudb/query endpoint
    for query_test in TEST_QUERIES:
        endpoint = f"/kuzudb/{NODEJS_DB_NAME}/query"
        data = {"query": query_test["query"]}
        
        print(f"   Testing {endpoint}: {query_test['name']}")
        result = test_endpoint(endpoint, "POST", data)
        results.append(result)
    
    # Test kuzudb/query/{kuzu_id} endpoint
    for query_test in TEST_QUERIES:
        endpoint = f"/kuzudb/{NODEJS_DB_NAME}/query/default"
        data = {"query": query_test["query"]}
        
        print(f"   Testing {endpoint}: {query_test['name']}")
        result = test_endpoint(endpoint, "POST", data)
        results.append(result)
    
    # Test schema endpoint
    print(f"   Testing /kuzudb/{NODEJS_DB_NAME}/schema")
    result = test_endpoint(f"/kuzudb/{NODEJS_DB_NAME}/schema", "GET")
    results.append(result)
    
    # Test health endpoint
    print(f"   Testing /kuzudb/{NODEJS_DB_NAME}/health")
    result = test_endpoint(f"/kuzudb/{NODEJS_DB_NAME}/health", "GET")
    results.append(result)
    
    # Test missing query parameter
    print(f"   Testing missing query parameter")
    result = test_endpoint(f"/kuzudb/{NODEJS_DB_NAME}", "POST", {})
    results.append(result)
    
    return results

def analyze_responses(results: List[APITestResult]) -> Dict[str, Any]:
    """Analyze the captured responses to understand patterns"""
    analysis = {
        "successful_endpoints": [],
        "failed_endpoints": [],
        "response_patterns": {},
        "error_patterns": {},
        "query_parameter_support": {},
        "status_codes": {},
        "response_structure": {}
    }
    
    for result in results:
        # Track status codes
        status = result.response_status
        analysis["status_codes"][status] = analysis["status_codes"].get(status, 0) + 1
        
        if result.success:
            analysis["successful_endpoints"].append(result)
            
            # Analyze response structure
            if "data" in result.response_data:
                data_type = result.response_data["data"].get("type", "unknown")
                if data_type not in analysis["response_structure"]:
                    analysis["response_structure"][data_type] = []
                analysis["response_structure"][data_type].append(result)
            
            # Track query parameter support
            if result.request_data:
                for param_name in QUERY_PARAM_NAMES:
                    if param_name in result.request_data:
                        if param_name not in analysis["query_parameter_support"]:
                            analysis["query_parameter_support"][param_name] = 0
                        analysis["query_parameter_support"][param_name] += 1
        else:
            analysis["failed_endpoints"].append(result)
            
            # Track error patterns
            error_msg = result.error or str(result.response_data)
            if error_msg not in analysis["error_patterns"]:
                analysis["error_patterns"][error_msg] = 0
            analysis["error_patterns"][error_msg] += 1
    
    return analysis

def generate_report(analysis: Dict[str, Any], results: List[APITestResult]):
    """Generate a comprehensive report of the API analysis"""
    print("\n" + "="*80)
    print("📊 NODE.JS API ANALYSIS REPORT")
    print("="*80)
    
    # Summary
    total_tests = len(results)
    successful_tests = len(analysis["successful_endpoints"])
    failed_tests = len(analysis["failed_endpoints"])
    
    print(f"\n📈 SUMMARY:")
    print(f"   Total tests: {total_tests}")
    print(f"   Successful: {successful_tests}")
    print(f"   Failed: {failed_tests}")
    print(f"   Success rate: {(successful_tests/total_tests)*100:.1f}%")
    
    # Status codes
    print(f"\n📋 STATUS CODES:")
    for status, count in analysis["status_codes"].items():
        print(f"   {status}: {count} requests")
    
    # Query parameter support
    print(f"\n🔧 QUERY PARAMETER SUPPORT:")
    for param, count in analysis["query_parameter_support"].items():
        print(f"   {param}: {count} successful requests")
    
    # Response structure types
    print(f"\n📄 RESPONSE STRUCTURE TYPES:")
    for data_type, type_results in analysis["response_structure"].items():
        print(f"   {data_type}: {len(type_results)} responses")
    
    # Sample successful responses
    print(f"\n✅ SAMPLE SUCCESSFUL RESPONSES:")
    for i, result in enumerate(analysis["successful_endpoints"][:3]):
        print(f"\n   Sample {i+1}:")
        print(f"   Endpoint: {result.endpoint}")
        print(f"   Method: {result.method}")
        print(f"   Request: {result.request_data}")
        print(f"   Response: {json.dumps(result.response_data, indent=2)}")
    
    # Error patterns
    if analysis["error_patterns"]:
        print(f"\n❌ ERROR PATTERNS:")
        for error, count in analysis["error_patterns"].items():
            print(f"   {error}: {count} occurrences")
    
    # Save detailed results
    with open("nodejs_api_responses.json", "w") as f:
        json.dump({
            "analysis": {
                "successful_endpoints_count": len(analysis["successful_endpoints"]),
                "failed_endpoints_count": len(analysis["failed_endpoints"]),
                "status_codes": analysis["status_codes"],
                "query_parameter_support": analysis["query_parameter_support"],
                "response_structure": {k: len(v) for k, v in analysis["response_structure"].items()},
                "error_patterns": analysis["error_patterns"]
            },
            "all_results": [
                {
                    "endpoint": r.endpoint,
                    "method": r.method,
                    "request_data": r.request_data,
                    "response_status": r.response_status,
                    "response_data": r.response_data,
                    "success": r.success,
                    "error": r.error
                }
                for r in results
            ]
        }, f, indent=2)
    
    print(f"\n💾 Detailed results saved to: nodejs_api_responses.json")

def main():
    """Main function to capture and analyze Node.js API responses"""
    print("🚀 Node.js Kuzu API Response Capture Tool")
    print(f"📡 Target: {NODEJS_BASE_URL}")
    print(f"🗄️  Database: {NODEJS_DB_NAME}")
    
    # Check if Node.js server is running
    if not test_nodejs_server_health():
        print("❌ Node.js server is not accessible. Please ensure it's running on port 2900.")
        sys.exit(1)
    
    print("✅ Node.js server is accessible")
    
    # Capture all API responses
    results = capture_all_api_responses()
    
    # Analyze the responses
    analysis = analyze_responses(results)
    
    # Generate report
    generate_report(analysis, results)
    
    print("\n🎯 NEXT STEPS:")
    print("1. Review the analysis report above")
    print("2. Check nodejs_api_responses.json for detailed results")
    print("3. Update Python API to match Node.js response patterns")
    print("4. Run tests to verify compatibility")

if __name__ == "__main__":
    main() 