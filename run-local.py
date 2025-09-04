#!/usr/bin/env python3
"""
Local development server for Lovable Clone
Runs without Docker for easier development
"""

import os
import sys
import subprocess
import time
from pathlib import Path

def check_requirements():
    """Check if all requirements are installed"""
    try:
        import docker
        import fastapi
        import uvicorn
        import websockets
        print("✅ All Python requirements are available")
        return True
    except ImportError as e:
        print(f"❌ Missing requirement: {e}")
        print("Please run: pip install -r requirements.txt")
        return False

def check_docker():
    """Check if Docker is available and running"""
    try:
        import docker
        client = docker.from_env()
        client.ping()
        print("✅ Docker is running")
        return True
    except Exception as e:
        print(f"❌ Docker issue: {e}")
        print("Please make sure Docker is installed and running")
        return False

def setup_env():
    """Setup environment variables"""
    if not os.getenv('GOOGLE_API_KEY'):
        api_key = input("Enter your Google API key: ")
        os.environ['GOOGLE_API_KEY'] = api_key
        
        # Save to .env file
        with open('.env', 'w') as f:
            f.write(f"GOOGLE_API_KEY={api_key}\n")
        print("✅ Google API key configured")

def start_server():
    """Start the FastAPI server"""
    print("🚀 Starting Lovable Clone local server...")
    print("📱 Server will be available at: http://localhost:8000")
    print("🔧 WebSocket endpoint: ws://localhost:8000/ws/{session_id}")
    print("")
    print("Note: React sandbox containers will be created dynamically")
    print("Press Ctrl+C to stop the server")
    print("")
    
    # Start the server
    os.system("python -m uvicorn src.server:app --host 0.0.0.0 --port 8000 --reload")

def main():
    print("🏗️  Lovable Clone - Local Development Setup")
    print("==========================================")
    
    # Check requirements
    if not check_requirements():
        sys.exit(1)
    
    # Check Docker
    if not check_docker():
        sys.exit(1)
    
    # Setup environment
    setup_env()
    
    # Start server
    start_server()

if __name__ == "__main__":
    main()
