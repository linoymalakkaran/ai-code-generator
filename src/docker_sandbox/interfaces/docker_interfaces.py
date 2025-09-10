"""
Docker Management Interfaces
Defines abstract interfaces for Docker operations using Strategy Pattern
"""

from abc import ABC, abstractmethod
from typing import Dict, Tuple, Optional, Any


class IDockerClient(ABC):
    """Interface for Docker client operations"""
    
    @abstractmethod
    def get_client(self):
        """Get Docker client instance"""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if Docker is available"""
        pass


class IContainerManager(ABC):
    """Interface for container lifecycle management"""
    
    @abstractmethod
    def get_container_by_id(self, container_id: str) -> Optional[Any]:
        """Get container by ID"""
        pass
    
    @abstractmethod
    def is_container_running(self, container_id: str) -> bool:
        """Check if container is running"""
        pass
    
    @abstractmethod
    def start_container(self, container_id: str) -> Tuple[bool, str]:
        """Start an existing container"""
        pass
    
    @abstractmethod
    def stop_container(self, container_id: str) -> bool:
        """Stop a running container"""
        pass
    
    @abstractmethod
    def cleanup_container(self, container_id: str) -> bool:
        """Clean up container resources"""
        pass


class IImageManager(ABC):
    """Interface for Docker image management"""
    
    @abstractmethod
    def image_exists(self, image_name: str) -> bool:
        """Check if image exists"""
        pass
    
    @abstractmethod
    def build_image(self, dockerfile_content: str, tag: str) -> bool:
        """Build Docker image from Dockerfile content"""
        pass


class IEnvironmentManager(ABC):
    """Interface for environment creation and management"""
    
    @abstractmethod
    def create_environment(self) -> Dict[str, Any]:
        """Create new development environment"""
        pass
    
    @abstractmethod
    def get_environment_url(self, sandbox_id: str) -> Optional[str]:
        """Get environment URL"""
        pass


class ICodeManager(ABC):
    """Interface for code operations within containers"""
    
    @abstractmethod
    def load_code(self, sandbox_id: str) -> Tuple[Dict[str, str], str]:
        """Load code from container"""
        pass
    
    @abstractmethod
    def edit_code(self, sandbox_id: str, code_map: Dict[str, str]) -> Dict[str, Any]:
        """Edit code in container"""
        pass


class IArchiveManager(ABC):
    """Interface for archive operations (TAR/ZIP)"""
    
    @abstractmethod
    def extract_tar_archive(self, tar_data: bytes, exclude_patterns: list) -> Dict[str, str]:
        """Extract files from TAR archive"""
        pass
    
    @abstractmethod
    def create_zip_archive(self, file_map: Dict[str, str]) -> bytes:
        """Create ZIP archive from file map"""
        pass
    
    @abstractmethod
    def create_project_zip(self, sandbox_id: str) -> bytes:
        """Create project ZIP from container"""
        pass


class IPathResolver(ABC):
    """Interface for path resolution within containers"""
    
    @abstractmethod
    def resolve_container_path(self, sandbox_path: str) -> str:
        """Resolve relative path to absolute container path"""
        pass
    
    @abstractmethod
    def get_parent_directory(self, path: str) -> str:
        """Get parent directory of path"""
        pass
    
    @abstractmethod
    def get_filename(self, path: str) -> str:
        """Extract filename from path"""
        pass
