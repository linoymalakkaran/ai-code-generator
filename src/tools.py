import logging
from typing import Dict, List, Any, Tuple
from docker_tools import sandbox_manager

# DEBUG: Let's add more detailed logging to understand the issue
import inspect
import os

logger = logging.getLogger(__name__)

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
    
    print(f"🔧 Path normalized: {file_path}")
    return file_path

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
    print(f"🔧 tools.load_code called for sandbox {sandbox_id}")
    
    try:
        # DEBUG: Check if sandbox exists
        if hasattr(sandbox_manager, 'containers'):
            print(f"🔍 DEBUG: Active containers: {list(sandbox_manager.containers.keys())}")
            if sandbox_id not in sandbox_manager.containers:
                error_msg = f"Sandbox {sandbox_id} not found in active containers"
                logger.error(error_msg)
                print(f"❌ {error_msg}")
                return {}, "{}"
        
        code_map, package_json = sandbox_manager.load_code(sandbox_id)
        logger.info(f"Loaded code from sandbox {sandbox_id}")
        
        # DEBUG: Log what was loaded
        print(f"🔍 DEBUG: Loaded {len(code_map)} files from sandbox")
        for path, content in code_map.items():
            print(f"📄 Loaded {path}: {len(content)} chars")
            
        print(f"🔍 DEBUG: Package.json length: {len(package_json)} chars")
        
        return code_map, package_json
    except Exception as e:
        logger.error(f"Error loading code from sandbox {sandbox_id}: {e}")
        print(f"❌ Error loading code: {e}")
        import traceback
        traceback.print_exc()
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
    
    # DEBUG: Log the current state of sandbox_manager
    print(f"🔍 DEBUG: sandbox_manager type: {type(sandbox_manager)}")
    print(f"🔍 DEBUG: sandbox_manager available methods: {dir(sandbox_manager)}")
    
    # Check if sandbox exists
    if hasattr(sandbox_manager, 'containers'):
        print(f"🔍 DEBUG: Active containers: {list(sandbox_manager.containers.keys())}")
        if sandbox_id not in sandbox_manager.containers:
            error_msg = f"Sandbox {sandbox_id} not found in active containers"
            logger.error(error_msg)
            print(f"❌ {error_msg}")
            return {"status": "error", "message": error_msg}
    
    # Log files being written with more detail
    for path, content in code_map.items():
        logger.info(f"Writing file: {path} ({len(content)} characters)")
        print(f"📄 {path}: {len(content)} chars")
        print(f"📝 Content preview: {content[:100]}..." if len(content) > 100 else f"📝 Content: {content}")
    
    try:
        # DEBUG: Log before calling sandbox_manager.edit_code
        print(f"🔍 DEBUG: About to call sandbox_manager.edit_code with sandbox_id={sandbox_id}")
        
        result = sandbox_manager.edit_code(sandbox_id, code_map)
        
        # DEBUG: Log the detailed result
        print(f"🔍 DEBUG: sandbox_manager.edit_code returned: {result}")
        
        # Additional verification step - wait a moment and check if files were actually written
        import time
        time.sleep(0.5)  # Give container time to persist files
        
        # Check if all files were written successfully
        if result.get("success_count", 0) == len(code_map):
            logger.info(f"Successfully edited all {len(code_map)} files in sandbox {sandbox_id}")
            
            # DEBUG: Verify files were actually written by trying to load them back
            if hasattr(sandbox_manager, 'load_code'):
                try:
                    print(f"🔍 DEBUG: Verifying files were actually written...")
                    verification_code_map, _ = sandbox_manager.load_code(sandbox_id)
                    print(f"🔍 DEBUG: Verification - loaded {len(verification_code_map)} files back from sandbox")
                    
                    verification_failed = False
                    for path in code_map.keys():
                        if path in verification_code_map:
                            is_match = verification_code_map[path] == code_map[path]
                            print(f"🔍 DEBUG: File {path} verification: {'✅ MATCH' if is_match else '❌ MISMATCH'}")
                            if not is_match:
                                verification_failed = True
                                print(f"🔍 DEBUG: Expected length: {len(code_map[path])}, Got length: {len(verification_code_map[path])}")
                                print(f"🔍 DEBUG: Expected content start: {code_map[path][:100]}")
                                print(f"🔍 DEBUG: Actual content start: {verification_code_map[path][:100]}")
                        else:
                            verification_failed = True
                            print(f"🔍 DEBUG: File {path} NOT FOUND in loaded files")
                            print(f"🔍 DEBUG: Available files: {list(verification_code_map.keys())}")
                    
                    if verification_failed:
                        logger.warning("File verification failed - files may not have been persisted correctly")
                        return {
                            "status": "warning",
                            "message": "Files written but verification failed",
                            "sandbox_id": sandbox_id,
                            "files_written": result.get("success_count", 0),
                            "verification_failed": True,
                            "details": result
                        }
                        
                except Exception as verify_e:
                    print(f"🔍 DEBUG: Verification failed: {verify_e}")
                    logger.warning(f"Could not verify file persistence: {verify_e}")
            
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

def verify_file_in_container(sandbox_id: str, file_path: str) -> Dict[str, Any]:
    """
    Verify that a file exists and has the expected content in the container.
    This function helps debug file writing issues.
    """
    try:
        print(f"🔍 Verifying file {file_path} in sandbox {sandbox_id}")
        
        # Try to load the specific file from the container
        code_map, _ = sandbox_manager.load_code(sandbox_id)
        
        if file_path in code_map:
            content = code_map[file_path]
            print(f"✅ File {file_path} found with {len(content)} characters")
            print(f"📝 Content preview: {content[:200]}..." if len(content) > 200 else f"📝 Full content: {content}")
            return {
                "status": "found",
                "file_path": file_path,
                "content_length": len(content),
                "content": content
            }
        else:
            print(f"❌ File {file_path} NOT FOUND in container")
            print(f"📋 Available files: {list(code_map.keys())}")
            return {
                "status": "not_found",
                "file_path": file_path,
                "available_files": list(code_map.keys())
            }
            
    except Exception as e:
        error_msg = f"Error verifying file {file_path} in sandbox {sandbox_id}: {str(e)}"
        logger.error(error_msg)
        print(f"❌ {error_msg}")
        return {
            "status": "error",
            "message": error_msg,
            "exception": str(e)
        }

def debug_sandbox_state(sandbox_id: str) -> Dict[str, Any]:
    """
    Debug function to get comprehensive information about sandbox state.
    """
    try:
        print(f"🔍 DEBUG: Analyzing sandbox {sandbox_id}")
        
        debug_info = {
            "sandbox_id": sandbox_id,
            "timestamp": __import__('datetime').datetime.now().isoformat()
        }
        
        # Check if sandbox exists
        if hasattr(sandbox_manager, 'containers'):
            debug_info["active_containers"] = list(sandbox_manager.containers.keys())
            debug_info["sandbox_exists"] = sandbox_id in sandbox_manager.containers
            
            if sandbox_id in sandbox_manager.containers:
                container = sandbox_manager.containers[sandbox_id]
                debug_info["container_info"] = {
                    "id": getattr(container, 'id', 'N/A'),
                    "status": getattr(container, 'status', 'N/A'),
                    "name": getattr(container, 'name', 'N/A')
                }
        
        # Try to load code and get file listing
        try:
            code_map, package_json = sandbox_manager.load_code(sandbox_id)
            debug_info["loaded_files"] = {
                "count": len(code_map),
                "files": list(code_map.keys()),
                "file_sizes": {path: len(content) for path, content in code_map.items()}
            }
            debug_info["package_json_size"] = len(package_json)
        except Exception as load_e:
            debug_info["load_error"] = str(load_e)
        
        # Check sandbox URL
        try:
            url = get_sandbox_url(sandbox_id)
            debug_info["sandbox_url"] = url
        except Exception as url_e:
            debug_info["url_error"] = str(url_e)
        
        print(f"🔍 DEBUG INFO: {debug_info}")
        return debug_info
        
    except Exception as e:
        error_msg = f"Error debugging sandbox {sandbox_id}: {str(e)}"
        logger.error(error_msg)
        print(f"❌ {error_msg}")
        return {
            "status": "error",
            "message": error_msg,
            "exception": str(e)
        }

def edit_react_app_with_retry(sandbox_id: str, app_content: str, max_retries: int = 3) -> Dict[str, Any]:
    """
    Specialized function to edit React App.tsx with retry mechanism.
    This addresses the specific issue where App.tsx updates don't persist.
    """
    file_path = "src/App.tsx"
    
    for attempt in range(max_retries):
        print(f"🔄 Attempt {attempt + 1}/{max_retries} to update {file_path}")
        
        try:
            # Step 1: Write the file
            result = edit_code(sandbox_id, {file_path: app_content})
            
            if result.get("status") != "success":
                print(f"⚠️ Write attempt {attempt + 1} failed: {result}")
                continue
            
            # Step 2: Verify the file was written correctly
            import time
            time.sleep(1)  # Give more time for persistence
            
            verification = verify_file_in_container(sandbox_id, file_path)
            
            if verification.get("status") == "found":
                if verification.get("content") == app_content:
                    print(f"✅ App.tsx successfully updated and verified on attempt {attempt + 1}")
                    return {
                        "status": "success",
                        "message": f"App.tsx updated successfully on attempt {attempt + 1}",
                        "sandbox_id": sandbox_id,
                        "file_path": file_path,
                        "attempts": attempt + 1
                    }
                else:
                    print(f"⚠️ Content mismatch on attempt {attempt + 1}")
                    print(f"Expected length: {len(app_content)}")
                    print(f"Actual length: {len(verification.get('content', ''))}")
            else:
                print(f"⚠️ File not found after write on attempt {attempt + 1}")
            
            if attempt < max_retries - 1:
                print(f"🔄 Retrying in 2 seconds...")
                time.sleep(2)
                
        except Exception as e:
            print(f"❌ Exception on attempt {attempt + 1}: {e}")
            if attempt < max_retries - 1:
                time.sleep(2)
    
    # All attempts failed
    logger.error(f"Failed to update {file_path} after {max_retries} attempts")
    return {
        "status": "error",
        "message": f"Failed to update {file_path} after {max_retries} attempts",
        "sandbox_id": sandbox_id,
        "file_path": file_path,
        "attempts": max_retries
    }

def quick_test_app_tsx_update(sandbox_id: str) -> Dict[str, Any]:
    """
    Quick test function to update App.tsx with an h1 tag containing 'Amr Arnous'.
    This helps test the specific issue mentioned by the user.
    """
    print(f"🧪 Testing App.tsx update for sandbox {sandbox_id}")
    
    # Sample App.tsx content with h1 tag
    test_content = '''import React from 'react';
import './App.css';

function App() {
  return (
    <div className="App">
      <main className="text-center text-4xl font-bold pt-10">
        <h1>Amr Arnous</h1>
      </main>
    </div>
  );
}

export default App;
'''
    
    try:
        # First, check current state
        print("🔍 Checking current App.tsx state...")
        current_verification = verify_file_in_container(sandbox_id, "src/App.tsx")
        print(f"Current state: {current_verification.get('status', 'unknown')}")
        
        # Try the update with retry mechanism
        result = edit_react_app_with_retry(sandbox_id, test_content)
        
        if result.get("status") == "success":
            print("✅ Test update successful!")
            
            # Final verification
            final_verification = verify_file_in_container(sandbox_id, "src/App.tsx")
            if final_verification.get("status") == "found":
                final_content = final_verification.get("content", "")
                has_h1 = "<h1>Amr Arnous</h1>" in final_content
                print(f"🔍 Final verification: H1 tag present = {has_h1}")
                
                return {
                    "status": "success",
                    "message": "App.tsx test update completed",
                    "h1_tag_present": has_h1,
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
        print(f"❌ {error_msg}")
        return {
            "status": "error",
            "message": error_msg,
            "exception": str(e)
        }

def inspect_container_filesystem(sandbox_id: str) -> Dict[str, Any]:
    """
    Inspect the container's filesystem to understand file persistence issues.
    """
    try:
        print(f"🔍 Inspecting container filesystem for sandbox {sandbox_id}")
        
        # Check if we can access the container directly
        if hasattr(sandbox_manager, 'containers') and sandbox_id in sandbox_manager.containers:
            container = sandbox_manager.containers[sandbox_id]
            
            # Try to execute commands in the container to inspect filesystem
            if hasattr(container, 'exec_run'):
                try:
                    # List files in src directory
                    result = container.exec_run("ls -la /app/src/")
                    print(f"📋 Container /app/src/ listing: {result.output.decode() if result.output else 'No output'}")
                    
                    # Check if App.tsx exists and its content
                    result = container.exec_run("cat /app/src/App.tsx")
                    app_content = result.output.decode() if result.output else ""
                    print(f"📄 Container App.tsx content ({len(app_content)} chars): {app_content[:200]}...")
                    
                    # Check file permissions
                    result = container.exec_run("ls -la /app/src/App.tsx")
                    print(f"📋 App.tsx permissions: {result.output.decode() if result.output else 'No output'}")
                    
                    return {
                        "status": "success",
                        "app_tsx_exists": len(app_content) > 0,
                        "app_tsx_content_length": len(app_content),
                        "app_tsx_preview": app_content[:200] if app_content else ""
                    }
                    
                except Exception as exec_e:
                    print(f"⚠️ Could not execute commands in container: {exec_e}")
                    
        return {
            "status": "limited",
            "message": "Could not directly inspect container filesystem"
        }
        
    except Exception as e:
        error_msg = f"Error inspecting container filesystem: {str(e)}"
        print(f"❌ {error_msg}")
        return {
            "status": "error",
            "message": error_msg,
            "exception": str(e)
        }
