"""
Facade service that provides a simplified interface to all tool operations.
This replaces the original tools.py file with a clean, organized structure.
"""
import sys
import os
import logging
from typing import Dict, List, Any, Tuple, Optional

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from services.sandbox_service import SandboxEnvironmentService
from services.code_service import CodeManagementService
from services.export_service import ProjectExportService
from services.diagnostic_service import DiagnosticService
from utils.common_utils import PathUtilities

logger = logging.getLogger(__name__)


class ToolsFacade:
    """
    Facade class that provides a simplified interface to all tool operations.
    This maintains backward compatibility with the original tools.py interface.
    """
    
    def __init__(self):
        self.sandbox_service = SandboxEnvironmentService()
        self.code_service = CodeManagementService()
        self.export_service = ProjectExportService()
        self.diagnostic_service = DiagnosticService()
        self.path_utils = PathUtilities()

    # Environment Management Operations
    def create_app_environment(self) -> Dict[str, Any]:
        """Create a new Docker sandbox environment for the user session."""
        return self.sandbox_service.create_environment()

    def cleanup_sandbox(self, sandbox_id: str) -> None:
        """Clean up the Docker sandbox container."""
        self.sandbox_service.cleanup_environment(sandbox_id)

    def get_sandbox_url(self, sandbox_id: str) -> str:
        """Get the URL for accessing the sandbox application."""
        return self.sandbox_service.get_environment_url(sandbox_id)

    def list_active_sandboxes(self) -> List[str]:
        """List all active sandbox IDs."""
        return self.sandbox_service.list_active_environments()

    # Code Management Operations
    def load_code(self, sandbox_id: str) -> Tuple[Dict[str, str], str]:
        """Load code from the Docker sandbox container."""
        return self.code_service.load_code(sandbox_id)

    async def edit_code(self, sandbox_id: str, code_map: Dict[str, str]) -> Dict[str, Any]:
        """Edit code in the Docker sandbox container."""
        return await self.code_service.save_code(sandbox_id, code_map)

    def create_file_from_plan(self, plan: Dict[str, Any], sandbox_id: str) -> Dict[str, Any]:
        """Create files in the sandbox based on the AI plan response."""
        return self.code_service.create_files_from_plan(plan, sandbox_id)

    def verify_file_in_container(self, sandbox_id: str, file_path: str) -> Dict[str, Any]:
        """Verify that a file exists and has the expected content in the container."""
        return self.code_service.verify_code(sandbox_id, file_path)

    # Project Export Operations
    def create_project_zip(self, sandbox_id: str) -> bytes:
        """Create a ZIP file of the project from the Docker container."""
        return self.export_service.create_project_zip(sandbox_id)

    def get_project_structure(self, sandbox_id: str) -> Dict[str, Any]:
        """Get the structure of files in a project."""
        return self.export_service.get_project_structure(sandbox_id)

    # Diagnostic Operations
    def debug_sandbox_state(self, sandbox_id: str) -> Dict[str, Any]:
        """Get comprehensive information about sandbox state for debugging."""
        return self.diagnostic_service.debug_sandbox_state(sandbox_id)

    def inspect_container_filesystem(self, sandbox_id: str) -> Dict[str, Any]:
        """Inspect the container's filesystem to understand file persistence issues."""
        return self.diagnostic_service.inspect_container_filesystem(sandbox_id)

    def run_comprehensive_diagnostics(self, sandbox_id: str) -> Dict[str, Any]:
        """Run a comprehensive set of diagnostic tests on a sandbox."""
        return self.diagnostic_service.run_comprehensive_diagnostics(sandbox_id)

    # Enhanced Operations with Retry Logic
    def edit_react_app_with_retry(self, sandbox_id: str, app_content: str, max_retries: int = 3) -> Dict[str, Any]:
        """Update React App.tsx with retry mechanism for better reliability."""
        return self.code_service.update_specific_file_with_retry(
            sandbox_id, "src/App.tsx", app_content, max_retries
        )

    def quick_test_app_tsx_update(self, sandbox_id: str) -> Dict[str, Any]:
        """Quick test function to update App.tsx with a test message."""
        test_content = '''import React from 'react';
import './App.css';

function App() {
  return (
    <div className="App">
      <main className="text-center text-4xl font-bold pt-10">
        <h1>Amr Arnous</h1>
        <p>Refactored tools are working!</p>
      </main>
    </div>
  );
}

export default App;
'''
        
        logger.info(f"Testing App.tsx update for sandbox {sandbox_id}")
        
        try:
            # Check current state
            current_verification = self.verify_file_in_container(sandbox_id, "src/App.tsx")
            logger.info(f"Current App.tsx state: {current_verification.get('status', 'unknown')}")
            
            # Try the update with retry mechanism
            result = self.edit_react_app_with_retry(sandbox_id, test_content)
            
            if result.get("status") == "success":
                # Final verification
                final_verification = self.verify_file_in_container(sandbox_id, "src/App.tsx")
                if final_verification.get("status") == "found":
                    final_content = final_verification.get("content", "")
                    has_test_message = "Amr Arnous" in final_content and "Refactored tools are working!" in final_content
                    
                    return {
                        "status": "success",
                        "message": "App.tsx test update completed",
                        "test_message_present": has_test_message,
                        "content_length": len(final_content),
                        "update_result": result
                    }
            
            return {
                "status": "failed",
                "message": "App.tsx test update failed",
                "update_result": result
            }
            
        except Exception as e:
            error_msg = f"Error in test update: {str(e)}"
            logger.error(error_msg)
            return {
                "status": "error",
                "message": error_msg,
                "exception": str(e)
            }

    # Utility Operations
    def normalize_file_path(self, file_path: str) -> str:
        """Normalize file paths for the sandbox environment."""
        return self.path_utils.normalize_file_path(file_path)

    # Compatibility Aliases
    def get_container_url(self, sandbox_id: str) -> str:
        """Alias for get_sandbox_url for backward compatibility."""
        return self.get_sandbox_url(sandbox_id)


# Create a global instance for backward compatibility
_tools_facade = ToolsFacade()

# Export all functions at module level for backward compatibility
create_app_environment = _tools_facade.create_app_environment
load_code = _tools_facade.load_code
edit_code = _tools_facade.edit_code
cleanup_sandbox = _tools_facade.cleanup_sandbox
create_file_from_plan = _tools_facade.create_file_from_plan
get_sandbox_url = _tools_facade.get_sandbox_url
get_container_url = _tools_facade.get_container_url
list_active_sandboxes = _tools_facade.list_active_sandboxes
create_project_zip = _tools_facade.create_project_zip
verify_file_in_container = _tools_facade.verify_file_in_container
debug_sandbox_state = _tools_facade.debug_sandbox_state
inspect_container_filesystem = _tools_facade.inspect_container_filesystem
edit_react_app_with_retry = _tools_facade.edit_react_app_with_retry
quick_test_app_tsx_update = _tools_facade.quick_test_app_tsx_update
normalize_file_path = _tools_facade.normalize_file_path

# Additional utility functions for enhanced functionality
def run_diagnostics(sandbox_id: str) -> Dict[str, Any]:
    """Run comprehensive diagnostics on a sandbox."""
    return _tools_facade.run_comprehensive_diagnostics(sandbox_id)

def test_file_operations(sandbox_id: str) -> Dict[str, Any]:
    """Test file operations to identify potential issues."""
    return _tools_facade.diagnostic_service.test_file_operations(sandbox_id)

def get_project_structure(sandbox_id: str) -> Dict[str, Any]:
    """Get the structure of files in a project."""
    return _tools_facade.get_project_structure(sandbox_id)

def export_specific_files(sandbox_id: str, file_paths: List[str]) -> Dict[str, Any]:
    """Export specific files from a project."""
    return _tools_facade.export_service.export_specific_files(sandbox_id, file_paths)

def get_environment_status(sandbox_id: str) -> Dict[str, Any]:
    """Get detailed status information about a sandbox environment."""
    return _tools_facade.sandbox_service.get_environment_status(sandbox_id)

def verify_environment_health(sandbox_id: str) -> Dict[str, Any]:
    """Verify that a sandbox environment is healthy and responsive."""
    return _tools_facade.sandbox_service.verify_environment_health(sandbox_id)
