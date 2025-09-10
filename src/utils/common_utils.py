"""
Utility functions for path normalization and common operations.
"""
import logging
from typing import List

logger = logging.getLogger(__name__)


class PathUtilities:
    """Utility class for path operations."""
    
    @staticmethod
    def normalize_file_path(file_path: str) -> str:
        """
        Normalize file paths for the sandbox environment.
        Removes leading slashes and ensures consistent path format.
        """
        # Remove leading slash if present
        if file_path.startswith('/'):
            file_path = file_path[1:]
        
        # Normalize path separators
        file_path = file_path.replace('\\', '/')
        
        logger.debug(f"Path normalized: {file_path}")
        return file_path

    @staticmethod
    def validate_file_path(file_path: str) -> bool:
        """
        Validate that a file path is safe and acceptable.
        """
        if not file_path:
            return False
        
        # Check for dangerous patterns
        dangerous_patterns = ['../', '..\\', '/etc/', '/root/', '/usr/bin/']
        for pattern in dangerous_patterns:
            if pattern in file_path:
                logger.warning(f"Dangerous pattern detected in path: {file_path}")
                return False
        
        return True

    @staticmethod
    def get_file_extension(file_path: str) -> str:
        """Get the file extension from a file path."""
        return file_path.split('.')[-1] if '.' in file_path else ''

    @staticmethod
    def is_code_file(file_path: str) -> bool:
        """Check if the file is a code file based on extension."""
        code_extensions = {
            'ts', 'tsx', 'js', 'jsx', 'py', 'html', 'css', 'scss', 'sass',
            'json', 'xml', 'yaml', 'yml', 'md', 'txt', 'sh', 'bat'
        }
        extension = PathUtilities.get_file_extension(file_path).lower()
        return extension in code_extensions


class LoggingUtilities:
    """Utility class for enhanced logging operations."""
    
    @staticmethod
    def log_operation_start(operation_name: str, sandbox_id: str, **kwargs):
        """Log the start of an operation with details."""
        details = ', '.join([f"{k}={v}" for k, v in kwargs.items()])
        logger.info(f"🚀 Starting {operation_name} for sandbox {sandbox_id}" + 
                   (f" with {details}" if details else ""))

    @staticmethod
    def log_operation_success(operation_name: str, sandbox_id: str, **kwargs):
        """Log successful completion of an operation."""
        details = ', '.join([f"{k}={v}" for k, v in kwargs.items()])
        logger.info(f"✅ {operation_name} completed successfully for sandbox {sandbox_id}" + 
                   (f": {details}" if details else ""))

    @staticmethod
    def log_operation_failure(operation_name: str, sandbox_id: str, error: Exception, **kwargs):
        """Log failure of an operation with error details."""
        details = ', '.join([f"{k}={v}" for k, v in kwargs.items()])
        logger.error(f"❌ {operation_name} failed for sandbox {sandbox_id}: {str(error)}" + 
                    (f" (details: {details})" if details else ""))

    @staticmethod
    def log_file_operation(operation: str, file_path: str, content_length: int = None):
        """Log file operations with content details."""
        content_info = f" ({content_length} chars)" if content_length is not None else ""
        logger.info(f"📄 {operation}: {file_path}{content_info}")


class ValidationUtilities:
    """Utility class for input validation."""
    
    @staticmethod
    def validate_sandbox_id(sandbox_id: str) -> bool:
        """Validate that a sandbox ID is valid."""
        if not sandbox_id or not isinstance(sandbox_id, str):
            return False
        
        # Basic validation - alphanumeric and hyphens only
        import re
        return bool(re.match(r'^[a-zA-Z0-9\-_]+$', sandbox_id))

    @staticmethod
    def validate_code_map(code_map: dict) -> bool:
        """Validate that a code map has valid structure."""
        if not isinstance(code_map, dict):
            return False
        
        if not code_map:  # Empty dict is valid
            return True
        
        for path, content in code_map.items():
            if not isinstance(path, str) or not isinstance(content, str):
                return False
            if not PathUtilities.validate_file_path(path):
                return False
        
        return True

    @staticmethod
    def validate_file_content(content: str, max_size: int = 10 * 1024 * 1024) -> bool:
        """Validate file content size and type."""
        if not isinstance(content, str):
            return False
        
        if len(content.encode('utf-8')) > max_size:
            logger.warning(f"File content exceeds maximum size: {len(content)} bytes")
            return False
        
        return True
