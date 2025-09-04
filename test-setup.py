#!/usr/bin/env python3
"""
Test script for Docker-based Lovable Clone
"""

import sys
import subprocess
import time

def test_docker():
    """Test Docker availability"""
    try:
        result = subprocess.run(['docker', '--version'], capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ Docker is installed:", result.stdout.strip())
            return True
        else:
            print("❌ Docker is not working properly")
            return False
    except FileNotFoundError:
        print("❌ Docker is not installed")
        return False

def test_docker_compose():
    """Test Docker Compose availability"""
    try:
        result = subprocess.run(['docker-compose', '--version'], capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ Docker Compose is installed:", result.stdout.strip())
            return True
        else:
            print("❌ Docker Compose is not working properly")
            return False
    except FileNotFoundError:
        print("❌ Docker Compose is not installed")
        return False

def test_python_deps():
    """Test Python dependencies"""
    missing_deps = []
    
    try:
        import docker
        print("✅ docker-py is available")
    except ImportError:
        missing_deps.append("docker")
    
    try:
        import fastapi
        print("✅ FastAPI is available")
    except ImportError:
        missing_deps.append("fastapi")
    
    try:
        import uvicorn
        print("✅ Uvicorn is available")
    except ImportError:
        missing_deps.append("uvicorn")
    
    try:
        import websockets
        print("✅ WebSockets is available")
    except ImportError:
        missing_deps.append("websockets")
    
    if missing_deps:
        print(f"❌ Missing Python dependencies: {', '.join(missing_deps)}")
        print("Run: pip install -r requirements.txt")
        return False
    
    return True

def test_node():
    """Test Node.js availability"""
    try:
        result = subprocess.run(['node', '--version'], capture_output=True, text=True)
        if result.returncode == 0:
            version = result.stdout.strip()
            print(f"✅ Node.js is installed: {version}")
            
            # Check version (should be 20+)
            version_num = int(version.replace('v', '').split('.')[0])
            if version_num >= 20:
                return True
            else:
                print(f"⚠️  Node.js version {version} is older than recommended (20+)")
                return True
        else:
            print("❌ Node.js is not working properly")
            return False
    except FileNotFoundError:
        print("❌ Node.js is not installed")
        return False

def test_npm():
    """Test npm availability"""
    try:
        result = subprocess.run(['npm', '--version'], capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ npm is installed:", result.stdout.strip())
            return True
        else:
            print("❌ npm is not working properly")
            return False
    except FileNotFoundError:
        print("❌ npm is not installed")
        return False

def main():
    print("🧪 Testing Lovable Clone Docker Setup")
    print("=====================================")
    
    all_good = True
    
    # Test Docker
    if not test_docker():
        all_good = False
    
    # Test Docker Compose
    if not test_docker_compose():
        all_good = False
    
    # Test Python dependencies
    if not test_python_deps():
        all_good = False
    
    # Test Node.js
    if not test_node():
        all_good = False
    
    # Test npm
    if not test_npm():
        all_good = False
    
    print("\n" + "="*40)
    
    if all_good:
        print("🎉 All tests passed! You're ready to run Lovable Clone with Docker.")
        print("\nNext steps:")
        print("1. Set your Google API key in .env file")
        print("2. Run: python run-local.py (for development)")
        print("3. Or run: ./start-docker.sh (for full Docker setup)")
    else:
        print("❌ Some tests failed. Please fix the issues above before proceeding.")
        sys.exit(1)

if __name__ == "__main__":
    main()
