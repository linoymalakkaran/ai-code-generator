"""
Docker Client Service
Implements Docker client connection and initialization
"""

import docker as docker_lib
from ..interfaces.docker_interfaces import IDockerClient


class DockerClientService(IDockerClient):
    """Singleton service for Docker client management"""
    
    _instance = None
    _client = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize_client()
        return cls._instance
    
    def _initialize_client(self):
        """Initialize Docker client connection"""
        try:
            self._client = docker_lib.from_env()
            print("✅ Docker client initialized successfully")
        except Exception as e:
            print(f"❌ Warning: Could not initialize Docker client: {e}")
            self._client = None
    
    def get_client(self):
        """Get Docker client instance"""
        if self._client is None:
            raise RuntimeError("Docker client is not available. Please check Docker installation.")
        return self._client
    
    def is_available(self) -> bool:
        """Check if Docker is available"""
        return self._client is not None
    
    def reconnect(self) -> bool:
        """Attempt to reconnect to Docker"""
        try:
            self._client = docker_lib.from_env()
            return True
        except Exception as e:
            print(f"❌ Failed to reconnect to Docker: {e}")
            return False
