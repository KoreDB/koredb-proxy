#!/usr/bin/env python3
"""
Simple script to compare CALL schema responses between Node.js and Python APIs
"""

import requests
import json

def test_schema_comparison():
    """Compare CALL schema responses between Node.js and Python APIs"""
    
    # Test both APIs
    try:
        # Node.js API
        nodejs_response = requests.post(
            "http://localhost:2900/kuzudb/kuzu_db",
            json={"query": "CALL schema"},
            timeout=10
        )
        nodejs_data = nodejs_response.json()
        
        # Python API
        python_response = requests.post(
            "http://localhost:2899/kuzudb/testdb",
            json={"query": "CALL schema"},
            timeout=10
        )
        python_data = python_response.json()
        
        print("=== NODE.JS SCHEMA ===")
        print(json.dumps(nodejs_data, indent=2))
        print("\n=== PYTHON SCHEMA ===")
        print(json.dumps(python_data, indent=2))
        
        # Compare key fields
        print("\n=== COMPARISON ===")
        
        # Check if both have the same structure
        if "data" in nodejs_data and "data" in python_data:
            nodejs_schema = nodejs_data["data"]
            python_schema = python_data["data"]
            
            # Compare categories (nodes)
            if "kuzu_db" in nodejs_schema and "kuzu_db" in python_schema:
                nodejs_categories = nodejs_schema["kuzu_db"].get("categories", {})
                python_categories = python_schema["kuzu_db"].get("categories", {})
                
                print(f"Node.js categories: {list(nodejs_categories.keys())}")
                print(f"Python categories: {list(python_categories.keys())}")
                
                # Check Person node
                if "Person" in nodejs_categories and "Person" in python_categories:
                    nodejs_person = nodejs_categories["Person"]
                    python_person = python_categories["Person"]
                    
                    print(f"\nPerson node comparison:")
                    print(f"  Node.js props: {nodejs_person.get('props', [])}")
                    print(f"  Python props: {python_person.get('props', [])}")
                    print(f"  Node.js keys: {nodejs_person.get('keys', [])}")
                    print(f"  Python keys: {python_person.get('keys', [])}")
                
                # Check Movie node
                if "Movie" in nodejs_categories and "Movie" in python_categories:
                    nodejs_movie = nodejs_categories["Movie"]
                    python_movie = python_categories["Movie"]
                    
                    print(f"\nMovie node comparison:")
                    print(f"  Node.js props: {nodejs_movie.get('props', [])}")
                    print(f"  Python props: {python_movie.get('props', [])}")
                    print(f"  Node.js keys: {nodejs_movie.get('keys', [])}")
                    print(f"  Python keys: {python_movie.get('keys', [])}")
                
                # Compare relationships
                nodejs_rels = nodejs_schema["kuzu_db"].get("relationships", {})
                python_rels = python_schema["kuzu_db"].get("relationships", {})
                
                print(f"\nRelationship comparison:")
                print(f"  Node.js relationships: {list(nodejs_rels.keys())}")
                print(f"  Python relationships: {list(python_rels.keys())}")
                
                if "ActedIn" in nodejs_rels and "ActedIn" in python_rels:
                    nodejs_actedin = nodejs_rels["ActedIn"]
                    python_actedin = python_rels["ActedIn"]
                    
                    print(f"\nActedIn relationship comparison:")
                    print(f"  Node.js startCategory: {nodejs_actedin.get('startCategory', '')}")
                    print(f"  Python startCategory: {python_actedin.get('startCategory', '')}")
                    print(f"  Node.js endCategory: {nodejs_actedin.get('endCategory', '')}")
                    print(f"  Python endCategory: {python_actedin.get('endCategory', '')}")
        
        print(f"\n=== STATUS COMPARISON ===")
        print(f"Node.js status: {nodejs_data.get('status')}")
        print(f"Python status: {python_data.get('status')}")
        
    except Exception as e:
        print(f"Error during comparison: {e}")

if __name__ == "__main__":
    test_schema_comparison() 