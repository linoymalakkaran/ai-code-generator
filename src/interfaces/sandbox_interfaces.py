"""
Base interface for sandbox operations using Strategy Pattern.
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Tuple, Optional


class SandboxOperationInterface(ABC):
    """Abstract base interface for sandbox operations."""
    
    @abstractmethod
    def execute(self, sandbox_id: str, **kwargs) -> Dict[str, Any]:
        """Execute the sandbox operation."""
        pass

    @abstractmethod
    def validate_inputs(self, sandbox_id: str, **kwargs) -> bool:
        """Validate the inputs for the operation."""
        pass


class CodeOperationInterface(ABC):
    """Abstract base interface for code operations."""
    
    @abstractmethod
    def load_code(self, sandbox_id: str) -> Tuple[Dict[str, str], str]:
        """Load code from sandbox."""
        pass
    
    @abstractmethod
    def save_code(self, sandbox_id: str, code_map: Dict[str, str]) -> Dict[str, Any]:
        """Save code to sandbox."""
        pass

    @abstractmethod
    def verify_code(self, sandbox_id: str, file_path: str) -> Dict[str, Any]:
        """Verify code exists and has expected content."""
        pass


class SandboxManagementInterface(ABC):
    """Abstract base interface for sandbox management."""
    
    @abstractmethod
    def create_environment(self) -> Dict[str, Any]:
        """Create a new sandbox environment."""
        pass
    
    @abstractmethod
    def cleanup_environment(self, sandbox_id: str) -> None:
        """Clean up a sandbox environment."""
        pass
    
    @abstractmethod
    def get_environment_url(self, sandbox_id: str) -> str:
        """Get the URL for accessing the sandbox."""
        pass
