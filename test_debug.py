#!/usr/bin/env python3
"""
Test script to demonstrate the debug functionality of the Kuzu Neo4j server.

This script will:
1. Start the server
2. Send some test queries (including one that might crash)
3. Check the debug endpoints
4. Show how to monitor crashes
"""

import requests
import time
import json
import subprocess
import sys
import os
from pathlib import Path

def test_server_endpoints(base_url="http://localhost:2899"):
    """Test various server endpoints to demonstrate functionality"""
    
    print(f"Testing server at {base_url}")
    
    # Test health endpoint
    try:
        response = requests.get(f"{base_url}/health")
        print(f"Health check: {response.status_code} - {response.json()}")
    except Exception as e:
        print(f"Health check failed: {e}")
        return False
    
    # Test debug endpoint
    try:
        response = requests.get(f"{base_url}/debug/crashes")
        print(f"Debug info: {response.status_code} - {json.dumps(response.json(), indent=2)}")
    except Exception as e:
        print(f"Debug endpoint failed: {e}")
    
    return True

def send_test_queries(base_url="http://localhost:2899"):
    """Send various test queries to test the server"""
    
    test_queries = [
        # Normal query
        {"query": "CALL show_tables() RETURN *"},
        
        # Schema query
        {"query": "CALL SCHEMA"},
        
        # Test data creation
        {"query": "CALL test"},
        
        # This might cause issues - very long query
        {"query": "MATCH (n) RETURN n LIMIT 1000000"},
        
        # Another potentially problematic query
        {"query": "CALL show_tables() RETURN * UNION CALL show_tables() RETURN * UNION CALL show_tables() RETURN *"},
    ]
    
    for i, query_data in enumerate(test_queries):
        try:
            print(f"\nSending test query {i+1}: {query_data['query'][:50]}...")
            response = requests.post(f"{base_url}/kuzudb/testdb", json=query_data)
            
            if response.status_code == 200:
                result = response.json()
                if result.get("status") == 0:
                    print(f"  ✓ Success: {result.get('message', 'No message')}")
                else:
                    print(f"  ✗ Error: {result.get('message', 'No message')}")
            else:
                print(f"  ✗ HTTP Error: {response.status_code}")
                
        except Exception as e:
            print(f"  ✗ Exception: {e}")
        
        # Small delay between queries
        time.sleep(0.5)

def monitor_crashes(base_url="http://localhost:2899", duration=30):
    """Monitor the server for crashes over a period of time"""
    
    print(f"\nMonitoring server for crashes over {duration} seconds...")
    start_time = time.time()
    
    while time.time() - start_time < duration:
        try:
            # Check debug endpoint
            response = requests.get(f"{base_url}/debug/crashes")
            if response.status_code == 200:
                debug_info = response.json()
                crash_count = debug_info.get("crash_info", {}).get("crash_count", 0)
                
                if crash_count > 0:
                    print(f"⚠️  CRASH DETECTED! Total crashes: {crash_count}")
                    last_crash = debug_info.get("crash_info", {}).get("last_crash_time")
                    if last_crash:
                        print(f"   Last crash: {last_crash}")
                
                # Show current stats
                stats = debug_info.get("processor_stats", {})
                if stats:
                    print(f"   Queries: {stats.get('total_queries', 0)}, "
                          f"Errors: {stats.get('error_count', 0)}, "
                          f"Success rate: {stats.get('success_rate', 0):.1f}%")
            
        except Exception as e:
            print(f"Monitoring error: {e}")
        
        time.sleep(5)  # Check every 5 seconds

def main():
    """Main test function"""
    
    print("Kuzu Neo4j Server Debug Test")
    print("=" * 40)
    
    # Check if server is running
    if not test_server_endpoints():
        print("\nServer is not running. Please start it first with:")
        print("uv run python kuzudb_neo4j_server.py ./test_db")
        print("\nOr if you want to test with a specific database:")
        print("uv run python kuzudb_neo4j_server.py <your_db_path>")
        return
    
    # Send test queries
    print("\n" + "=" * 40)
    print("SENDING TEST QUERIES")
    print("=" * 40)
    send_test_queries()
    
    # Monitor for crashes
    print("\n" + "=" * 40)
    print("MONITORING FOR CRASHES")
    print("=" * 40)
    monitor_crashes(duration=30)
    
    # Final status check
    print("\n" + "=" * 40)
    print("FINAL STATUS CHECK")
    print("=" * 40)
    test_server_endpoints()
    
    print("\nTest completed!")
    print("\nTo view detailed logs, check:")
    print("  - logs/kuzu_server.log (detailed logs)")
    print("  - logs/kuzu_errors.log (error logs only)")
    print("\nTo get real-time debug info:")
    print(f"  curl {base_url}/debug/crashes")
    print(f"  curl {base_url}/health")

if __name__ == "__main__":
    main()
