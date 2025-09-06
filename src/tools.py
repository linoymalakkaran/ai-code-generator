import logging
from typing import Dict, List, Any, Tuple
from docker_tools import sandbox_manager

logger = logging.getLogger(__name__)

def create_app_environment():
    """
    Create a new Docker sandbox environment for the user session.
    This creates a new React container where the AI-generated code will run.
    """
    try:
        result = sandbox_manager.create_app_environment()
        logger.info(f"Created Docker sandbox: {result}")
        return result
    except Exception as e:
        logger.error(f"Error creating Docker sandbox: {e}")
        return {
            "status": "error", 
            "message": f"Failed to create sandbox: {str(e)}"
        }

def load_code(sandbox_id: str) -> Tuple[Dict[str, str], str]:
    """
    Load code from the Docker sandbox container.
    """
    try:
        code_map, package_json = sandbox_manager.load_code(sandbox_id)
        logger.info(f"Loaded code from sandbox {sandbox_id}")
        return code_map, package_json
    except Exception as e:
        logger.error(f"Error loading code from sandbox {sandbox_id}: {e}")
        return {}, "{}"

def edit_code(sandbox_id: str, code_map: Dict[str, str]) -> Dict[str, Any]:
    """
    Edit code in the Docker sandbox container with comprehensive error handling.
    """
    print(f"🔧 tools.edit_code called for sandbox {sandbox_id} with {len(code_map)} files")
    
    if not sandbox_id:
        error_msg = "Sandbox ID is required"
        logger.error(error_msg)
        return {"status": "error", "message": error_msg}
    
    if not code_map:
        error_msg = "No code files provided"
        logger.error(error_msg)
        return {"status": "error", "message": error_msg}
    
    # Log files being written
    for path, content in code_map.items():
        logger.info(f"Writing file: {path} ({len(content)} characters)")
        print(f"📄 {path}: {len(content)} chars")
    
    try:
        result = sandbox_manager.edit_code(sandbox_id, code_map)
        
        # Check if all files were written successfully
        if result.get("success_count", 0) == len(code_map):
            logger.info(f"Successfully edited all {len(code_map)} files in sandbox {sandbox_id}")
            return {
                "status": "success",
                "sandbox_id": sandbox_id,
                "files_written": result.get("success_count", 0),
                "details": result
            }
        elif result.get("success_count", 0) > 0:
            logger.warning(f"Partially successful: {result.get('success_count', 0)}/{len(code_map)} files written")
            return {
                "status": "partial_success",
                "sandbox_id": sandbox_id,
                "files_written": result.get("success_count", 0),
                "files_failed": result.get("failure_count", 0),
                "details": result
            }
        else:
            logger.error(f"Failed to write any files to sandbox {sandbox_id}")
            return {
                "status": "error",
                "message": "Failed to write any files to sandbox",
                "details": result
            }
            
    except Exception as e:
        error_msg = f"Error editing code in sandbox {sandbox_id}: {str(e)}"
        logger.error(error_msg)
        print(f"❌ {error_msg}")
        import traceback
        traceback.print_exc()
        return {
            "status": "error",
            "message": error_msg,
            "exception": str(e)
        }

def cleanup_sandbox(sandbox_id: str):
    """
    Clean up the Docker sandbox container.
    """
    try:
        sandbox_manager.cleanup_sandbox(sandbox_id)
        logger.info(f"Cleaned up sandbox {sandbox_id}")
    except Exception as e:
        logger.error(f"Error cleaning up sandbox {sandbox_id}: {e}")

# Additional utility functions for compatibility
def create_file_from_plan(plan: Dict[str, Any], sandbox_id: str) -> Dict[str, Any]:
    """
    Create files in the sandbox based on the AI plan response.
    """
    try:
        code_map = {}
        
        # Process each file in the plan
        if 'files' in plan:
            for file_info in plan['files']:
                file_path = file_info.get('path', '')
                content = file_info.get('content', '')
                
                if not file_path or not content:
                    logger.warning(f"Skipping file with missing path or content: {file_info}")
                    continue
                
                # Add to code map for batch editing
                code_map[file_path] = content
        
        # Edit the files in the sandbox
        if code_map:
            result = edit_code(sandbox_id, code_map)
            
            return {
                "status": "success",
                "message": f"Created {len(code_map)} files in sandbox",
                "files_created": len(code_map),
                "sandbox_id": sandbox_id
            }
        else:
            return {
                "status": "warning",
                "message": "No files to create",
                "files_created": 0,
                "sandbox_id": sandbox_id
            }
            
    except Exception as e:
        logger.error(f"Error creating files from plan in sandbox {sandbox_id}: {e}")
        return {
            "status": "error",
            "message": f"Failed to create files: {str(e)}",
            "sandbox_id": sandbox_id
        }

def get_sandbox_url(sandbox_id: str) -> str:
    """
    Get the URL for accessing the sandbox application.
    """
    try:
        return sandbox_manager.container_urls.get(sandbox_id, "")
    except Exception as e:
        logger.error(f"Error getting sandbox URL for {sandbox_id}: {e}")
        return ""

# Alias for compatibility
def get_container_url(sandbox_id: str) -> str:
    """
    Alias for get_sandbox_url for backward compatibility.
    """
    return get_sandbox_url(sandbox_id)

def list_active_sandboxes() -> List[str]:
    """
    List all active sandbox IDs.
    """
    try:
        return list(sandbox_manager.containers.keys())
    except Exception as e:
        logger.error(f"Error listing active sandboxes: {e}")
        return []

def create_project_zip(sandbox_id: str) -> bytes:
    """
    Create a ZIP file of the project from the Docker container.
    """
    try:
        zip_data = sandbox_manager.create_project_zip(sandbox_id)
        logger.info(f"Created ZIP file for sandbox {sandbox_id} ({len(zip_data)} bytes)")
        return zip_data
    except Exception as e:
        logger.error(f"Error creating ZIP file for sandbox {sandbox_id}: {e}")
        raise
