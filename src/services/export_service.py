"""
Project export and ZIP creation service.
"""
import sys
import os
import logging
from typing import Dict, Any

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from docker_tools import sandbox_manager
from utils.common_utils import LoggingUtilities, ValidationUtilities

logger = logging.getLogger(__name__)


class ProjectExportService:
    """Service for exporting and creating ZIP files of projects."""
    
    def __init__(self):
        self.sandbox_manager = sandbox_manager
        self.logger_utils = LoggingUtilities()
        self.validator = ValidationUtilities()

    def create_project_zip(self, sandbox_id: str) -> bytes:
        """Create a ZIP file of the project from the Docker container."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            raise ValueError("Invalid sandbox ID")
        
        self.logger_utils.log_operation_start("Create Project ZIP", sandbox_id)
        
        try:
            zip_data = self.sandbox_manager.create_project_zip(sandbox_id)
            
            self.logger_utils.log_operation_success(
                "Create Project ZIP", 
                sandbox_id, 
                zip_size=len(zip_data)
            )
            
            return zip_data
            
        except Exception as e:
            self.logger_utils.log_operation_failure("Create Project ZIP", sandbox_id, e)
            raise

    def get_project_structure(self, sandbox_id: str) -> Dict[str, Any]:
        """Get the structure of files in a project."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            return {"status": "error", "message": "Invalid sandbox ID"}
        
        try:
            # Import code service to load files
            from services.code_service import CodeManagementService
            code_service = CodeManagementService()
            
            code_map, package_json = code_service.load_code(sandbox_id)
            
            # Organize files by directory
            file_structure = {}
            total_size = 0
            
            for file_path, content in code_map.items():
                dirs = file_path.split('/')
                current_level = file_structure
                
                # Create nested directory structure
                for i, dir_name in enumerate(dirs[:-1]):
                    if dir_name not in current_level:
                        current_level[dir_name] = {"type": "directory", "files": {}}
                    current_level = current_level[dir_name]["files"]
                
                # Add file
                file_name = dirs[-1]
                file_size = len(content.encode('utf-8'))
                total_size += file_size
                
                current_level[file_name] = {
                    "type": "file",
                    "size": file_size,
                    "path": file_path
                }
            
            return {
                "status": "success",
                "sandbox_id": sandbox_id,
                "structure": file_structure,
                "total_files": len(code_map),
                "total_size": total_size,
                "package_json_size": len(package_json)
            }
            
        except Exception as e:
            logger.error(f"Error getting project structure for {sandbox_id}: {e}")
            return {
                "status": "error",
                "message": f"Failed to get project structure: {str(e)}"
            }

    def export_specific_files(self, sandbox_id: str, file_paths: list) -> Dict[str, Any]:
        """Export specific files from a project."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            return {"status": "error", "message": "Invalid sandbox ID"}
        
        if not file_paths or not isinstance(file_paths, list):
            return {"status": "error", "message": "Invalid file paths list"}
        
        try:
            # Import code service to load files
            from services.code_service import CodeManagementService
            code_service = CodeManagementService()
            
            code_map, _ = code_service.load_code(sandbox_id)
            
            exported_files = {}
            missing_files = []
            
            for file_path in file_paths:
                if file_path in code_map:
                    exported_files[file_path] = code_map[file_path]
                else:
                    missing_files.append(file_path)
            
            return {
                "status": "success",
                "sandbox_id": sandbox_id,
                "exported_files": exported_files,
                "missing_files": missing_files,
                "exported_count": len(exported_files),
                "missing_count": len(missing_files)
            }
            
        except Exception as e:
            logger.error(f"Error exporting specific files for {sandbox_id}: {e}")
            return {
                "status": "error",
                "message": f"Failed to export files: {str(e)}"
            }
