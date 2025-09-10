"""
Docker Client Service for Container Management
Implements Docker client connection and initialization
"""

import docker as docker_lib
import logging
from typing import Dict, Any
from ..interfaces.container_interfaces import IDockerClient

logger = logging.getLogger(__name__)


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
            logger.info("✅ Docker client initialized successfully")
        except Exception as e:
            logger.error(f"❌ Warning: Could not initialize Docker client: {e}")
            self._client = None
    
    def get_client(self) -> docker_lib.DockerClient:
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
            logger.info("✅ Docker client reconnected successfully")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to reconnect to Docker: {e}")
            return False
    
    def test_connection(self) -> Dict[str, Any]:
        """Test Docker connection and get system info"""
        try:
            if not self.is_available():
                return {"status": "error", "message": "Docker client not available"}
            
            client = self.get_client()
            info = client.info()
            version = client.version()
            
            return {
                "status": "success",
                "docker_version": version.get("Version", "Unknown"),
                "api_version": version.get("ApiVersion", "Unknown"),
                "containers_running": info.get("ContainersRunning", 0),
                "containers_total": info.get("Containers", 0),
                "images_total": info.get("Images", 0)
            }
        except Exception as e:
            logger.error(f"❌ Docker connection test failed: {e}")
            return {"status": "error", "message": str(e)}
