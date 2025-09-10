"""
Path Resolver Utility
Handles path resolution and manipulation for container operations
"""

from pathlib import Path
from ..interfaces.docker_interfaces import IPathResolver


class PathResolver(IPathResolver):
    """Utility class for resolving paths within Docker containers"""
    
    DEFAULT_PROJECT_ROOT = "/app"
    DEFAULT_CODE_PATH = "/app/src"
    
    def resolve_container_path(self, sandbox_path: str) -> str:
        """Resolve relative path to absolute container path"""
        parent_dir = self.get_parent_directory(sandbox_path)
        
        # Convert relative paths to absolute container paths
        if parent_dir == '.' or parent_dir == '':
            # File is in root, default to /app/src
            return self.DEFAULT_CODE_PATH
        elif not parent_dir.startswith('/'):
            # Relative path, prepend /app/
            return f'{self.DEFAULT_PROJECT_ROOT}/{parent_dir}'
        elif parent_dir.startswith('/') and not parent_dir.startswith(self.DEFAULT_PROJECT_ROOT):
            # Absolute path but not in /app/, prepend /app
            return f'{self.DEFAULT_PROJECT_ROOT}{parent_dir}'
        else:
            # Already absolute path within /app/
            return parent_dir
    
    def get_parent_directory(self, path: str) -> str:
        """Get parent directory of path"""
        return str(Path(path).parent)
    
    def get_filename(self, path: str) -> str:
        """Extract filename from path"""
        return Path(path).name
    
    def is_valid_path(self, path: str) -> bool:
        """Check if path is valid"""
        return bool(path and path.strip())
    
    def normalize_path(self, path: str) -> str:
        """Normalize path by removing redundant separators and dots"""
        return str(Path(path).resolve().as_posix())
    
    def is_excluded_path(self, path: str, exclude_patterns: list) -> bool:
        """Check if path should be excluded based on patterns"""
        return any(pattern in path for pattern in exclude_patterns)
