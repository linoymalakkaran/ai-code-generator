#!/usr/bin/env python3
"""
Simple local development server for Lovable Clone
Runs the FastAPI server locally and uses Docker for React sandboxes
"""

import os
import sys
import subprocess
import time
from pathlib import Path

def check_requirements():
    """Check if all requirements are installed"""
    missing = []
    
    try:
        import docker
    except ImportError:
        missing.append("docker")
    
    try:
        import fastapi
    except ImportError:
        missing.append("fastapi")
    
    try:
        import uvicorn
    except ImportError:
        missing.append("uvicorn")
    
    try:
        import websockets
    except ImportError:
        missing.append("websockets")
    
    if missing:
        print(f"❌ Missing requirements: {', '.join(missing)}")
        print("Please run: pip install -r requirements.txt")
        return False
    
    print("✅ All Python requirements are available")
    return True

def check_docker():
    """Check if Docker is available and running"""
    try:
        # Try to run docker command directly first
        result = subprocess.run(['docker', 'info'], 
                              capture_output=True, 
                              text=True, 
                              timeout=10)
        if result.returncode == 0:
            print("✅ Docker is running")
            return True
        else:
            print("❌ Docker is not running or accessible")
            return False
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError, FileNotFoundError):
        print("❌ Docker is not installed or not accessible")
        return False

def check_google_api():
    """Check for Google API key"""
    if os.getenv('GOOGLE_API_KEY'):
        print("✅ Google API key found")
        return True
    
    print("⚠️  Google API key not found")
    api_key = input("Enter your Google API key: ")
    if api_key.strip():
        os.environ['GOOGLE_API_KEY'] = api_key.strip()
        
        # Save to .env file
        with open('.env', 'w') as f:
            f.write(f"GOOGLE_API_KEY={api_key.strip()}\n")
        print("✅ Google API key configured and saved to .env")
        return True
    else:
        print("❌ Google API key is required")
        return False

def setup_frontend_env():
    """Setup frontend environment file"""
    frontend_env_path = Path("frontend/.env")
    if not frontend_env_path.exists():
        with open(frontend_env_path, 'w') as f:
            f.write("VITE_APP_SERVER_URL=http://localhost:8000\n")
        print("✅ Created frontend/.env file")
    else:
        print("✅ Frontend .env file already exists")

def main():
    print("🚀 Lovable Clone - Simple Local Development")
    print("===========================================")
    
    # Check requirements
    if not check_requirements():
        sys.exit(1)
    
    # Check Docker
    if not check_docker():
        sys.exit(1)
    
    # Check Google API key
    if not check_google_api():
        sys.exit(1)
    
    # Setup frontend env
    setup_frontend_env()
    
    print("\n🎯 Starting FastAPI server...")
    print("📱 Backend will be available at: http://localhost:8000")
    print("🔧 WebSocket endpoint: ws://localhost:8000/ws/{session_id}")
    print("📝 Docker containers will be created automatically for React previews")
    print("\n💡 To start the frontend, run in another terminal:")
    print("   cd frontend && npm run dev")
    print("\nPress Ctrl+C to stop the server\n")
    
    # Start the server using subprocess for better control
    try:
        subprocess.run([
            sys.executable, "-m", "uvicorn", 
            "src.server:app", 
            "--host", "0.0.0.0", 
            "--port", "8000", 
            "--reload"
        ], check=True)
    except KeyboardInterrupt:
        print("\n🛑 Server stopped")
    except subprocess.CalledProcessError as e:
        print(f"❌ Server failed to start: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
