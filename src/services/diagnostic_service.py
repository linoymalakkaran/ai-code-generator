"""
Diagnostic and debugging service for sandbox operations.
"""
import sys
import os
import logging
import datetime
from typing import Dict, Any, List

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from docker_tools import sandbox_manager
from utils.common_utils import LoggingUtilities, ValidationUtilities

logger = logging.getLogger(__name__)


class DiagnosticService:
    """Service for debugging and diagnostic operations."""
    
    def __init__(self):
        self.sandbox_manager = sandbox_manager
        self.logger_utils = LoggingUtilities()
        self.validator = ValidationUtilities()

    def debug_sandbox_state(self, sandbox_id: str) -> Dict[str, Any]:
        """Get comprehensive information about sandbox state for debugging."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            return {"status": "error", "message": "Invalid sandbox ID"}
        
        logger.info(f"Analyzing sandbox state for {sandbox_id}")
        
        try:
            debug_info = {
                "sandbox_id": sandbox_id,
                "timestamp": datetime.datetime.now().isoformat(),
                "status": "analyzing"
            }
            
            # Check if sandbox exists
            if hasattr(self.sandbox_manager, 'containers'):
                debug_info["active_containers"] = list(self.sandbox_manager.containers.keys())
                debug_info["sandbox_exists"] = sandbox_id in self.sandbox_manager.containers
                
                if sandbox_id in self.sandbox_manager.containers:
                    container = self.sandbox_manager.containers[sandbox_id]
                    debug_info["container_info"] = {
                        "id": getattr(container, 'id', 'N/A'),
                        "status": getattr(container, 'status', 'N/A'),
                        "name": getattr(container, 'name', 'N/A')
                    }
            
            # Try to load code and get file listing
            try:
                code_map, package_json = self.sandbox_manager.load_code(sandbox_id)
                debug_info["loaded_files"] = {
                    "count": len(code_map),
                    "files": list(code_map.keys()),
                    "file_sizes": {path: len(content) for path, content in code_map.items()}
                }
                debug_info["package_json_size"] = len(package_json)
                debug_info["load_success"] = True
            except Exception as load_e:
                debug_info["load_error"] = str(load_e)
                debug_info["load_success"] = False
            
            # Check sandbox URL
            try:
                if hasattr(self.sandbox_manager, 'container_urls'):
                    url = self.sandbox_manager.container_urls.get(sandbox_id, "")
                    debug_info["sandbox_url"] = url
                    debug_info["has_url"] = bool(url)
            except Exception as url_e:
                debug_info["url_error"] = str(url_e)
            
            debug_info["status"] = "completed"
            logger.info(f"Debug analysis completed for {sandbox_id}")
            return debug_info
            
        except Exception as e:
            error_msg = f"Error debugging sandbox {sandbox_id}: {str(e)}"
            logger.error(error_msg)
            return {
                "status": "error",
                "message": error_msg,
                "exception": str(e)
            }

    def inspect_container_filesystem(self, sandbox_id: str) -> Dict[str, Any]:
        """Inspect the container's filesystem to understand file persistence issues."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            return {"status": "error", "message": "Invalid sandbox ID"}
        
        try:
            logger.info(f"Inspecting container filesystem for sandbox {sandbox_id}")
            
            inspection_result = {
                "sandbox_id": sandbox_id,
                "timestamp": datetime.datetime.now().isoformat(),
                "can_access_container": False,
                "filesystem_info": {}
            }
            
            # Check if we can access the container directly
            if hasattr(self.sandbox_manager, 'containers') and sandbox_id in self.sandbox_manager.containers:
                container = self.sandbox_manager.containers[sandbox_id]
                inspection_result["can_access_container"] = True
                
                # Try to execute commands in the container to inspect filesystem
                if hasattr(container, 'exec_run'):
                    try:
                        # List files in src directory
                        result = container.exec_run("ls -la /app/src/")
                        if result.output:
                            inspection_result["filesystem_info"]["src_listing"] = result.output.decode()
                        
                        # Check if App.tsx exists and its content
                        result = container.exec_run("cat /app/src/App.tsx")
                        if result.output:
                            app_content = result.output.decode()
                            inspection_result["filesystem_info"]["app_tsx"] = {
                                "exists": True,
                                "content_length": len(app_content),
                                "content_preview": app_content[:200] if app_content else ""
                            }
                        else:
                            inspection_result["filesystem_info"]["app_tsx"] = {"exists": False}
                        
                        # Check file permissions
                        result = container.exec_run("ls -la /app/src/App.tsx")
                        if result.output:
                            inspection_result["filesystem_info"]["app_tsx_permissions"] = result.output.decode()
                        
                        inspection_result["status"] = "success"
                        
                    except Exception as exec_e:
                        logger.warning(f"Could not execute commands in container: {exec_e}")
                        inspection_result["exec_error"] = str(exec_e)
                        inspection_result["status"] = "limited"
            else:
                inspection_result["status"] = "container_not_accessible"
            
            return inspection_result
            
        except Exception as e:
            error_msg = f"Error inspecting container filesystem: {str(e)}"
            logger.error(error_msg)
            return {
                "status": "error",
                "message": error_msg,
                "exception": str(e)
            }

    def run_comprehensive_diagnostics(self, sandbox_id: str) -> Dict[str, Any]:
        """Run a comprehensive set of diagnostic tests on a sandbox."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            return {"status": "error", "message": "Invalid sandbox ID"}
        
        logger.info(f"Running comprehensive diagnostics for sandbox {sandbox_id}")
        
        diagnostics = {
            "sandbox_id": sandbox_id,
            "timestamp": datetime.datetime.now().isoformat(),
            "tests": {}
        }
        
        # Test 1: Basic sandbox state
        try:
            diagnostics["tests"]["sandbox_state"] = self.debug_sandbox_state(sandbox_id)
        except Exception as e:
            diagnostics["tests"]["sandbox_state"] = {"error": str(e)}
        
        # Test 2: Container filesystem inspection
        try:
            diagnostics["tests"]["filesystem_inspection"] = self.inspect_container_filesystem(sandbox_id)
        except Exception as e:
            diagnostics["tests"]["filesystem_inspection"] = {"error": str(e)}
        
        # Test 3: Code loading test
        try:
            from services.code_service import CodeManagementService
            code_service = CodeManagementService()
            code_map, package_json = code_service.load_code(sandbox_id)
            
            diagnostics["tests"]["code_loading"] = {
                "status": "success",
                "files_loaded": len(code_map),
                "package_json_present": len(package_json) > 0,
                "file_list": list(code_map.keys())
            }
        except Exception as e:
            diagnostics["tests"]["code_loading"] = {
                "status": "error",
                "error": str(e)
            }
        
        # Test 4: Environment health check
        try:
            from services.sandbox_service import SandboxEnvironmentService
            env_service = SandboxEnvironmentService()
            health_result = env_service.verify_environment_health(sandbox_id)
            
            diagnostics["tests"]["environment_health"] = health_result
        except Exception as e:
            diagnostics["tests"]["environment_health"] = {
                "status": "error",
                "error": str(e)
            }
        
        # Calculate overall health score
        successful_tests = sum(1 for test in diagnostics["tests"].values() 
                             if test.get("status") == "success" or test.get("healthy") is True)
        total_tests = len(diagnostics["tests"])
        
        diagnostics["overall"] = {
            "health_score": successful_tests / total_tests if total_tests > 0 else 0,
            "successful_tests": successful_tests,
            "total_tests": total_tests,
            "status": "healthy" if successful_tests == total_tests else "issues_detected"
        }
        
        logger.info(f"Comprehensive diagnostics completed for {sandbox_id}. Health score: {diagnostics['overall']['health_score']:.2f}")
        return diagnostics

    def test_file_operations(self, sandbox_id: str) -> Dict[str, Any]:
        """Test file operations to identify potential issues."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            return {"status": "error", "message": "Invalid sandbox ID"}
        
        logger.info(f"Testing file operations for sandbox {sandbox_id}")
        
        test_results = {
            "sandbox_id": sandbox_id,
            "timestamp": datetime.datetime.now().isoformat(),
            "operations": {}
        }
        
        try:
            from services.code_service import CodeManagementService
            code_service = CodeManagementService()
            
            # Test 1: Simple file write and read
            test_content = f"// Test file created at {datetime.datetime.now().isoformat()}\nconsole.log('Test successful');"
            test_file_path = "test_file.js"
            
            # Write test file
            write_result = code_service.save_code(sandbox_id, {test_file_path: test_content})
            test_results["operations"]["write_test"] = write_result
            
            # Read test file back
            if write_result.get("status") == "success":
                verify_result = code_service.verify_code(sandbox_id, test_file_path)
                test_results["operations"]["read_test"] = verify_result
                
                # Check if content matches
                if verify_result.get("status") == "found":
                    content_match = verify_result.get("content") == test_content
                    test_results["operations"]["content_match"] = {
                        "status": "success" if content_match else "failed",
                        "matches": content_match
                    }
            
            # Test 2: Multiple file operations
            multi_files = {
                "test1.js": "console.log('Test 1');",
                "test2.js": "console.log('Test 2');",
                "test3.js": "console.log('Test 3');"
            }
            
            multi_write_result = code_service.save_code(sandbox_id, multi_files)
            test_results["operations"]["multi_write"] = multi_write_result
            
            # Clean up test files by loading all files and removing test files
            if multi_write_result.get("status") == "success":
                try:
                    all_code, _ = code_service.load_code(sandbox_id)
                    cleanup_map = {k: v for k, v in all_code.items() 
                                 if not k.startswith("test")}
                    
                    # Save without test files (effectively deleting them)
                    cleanup_result = code_service.save_code(sandbox_id, cleanup_map)
                    test_results["operations"]["cleanup"] = cleanup_result
                except Exception as cleanup_e:
                    test_results["operations"]["cleanup"] = {
                        "status": "error",
                        "error": str(cleanup_e)
                    }
            
            # Calculate success rate
            successful_ops = sum(1 for op in test_results["operations"].values() 
                               if op.get("status") == "success")
            total_ops = len(test_results["operations"])
            
            test_results["summary"] = {
                "success_rate": successful_ops / total_ops if total_ops > 0 else 0,
                "successful_operations": successful_ops,
                "total_operations": total_ops,
                "overall_status": "passed" if successful_ops == total_ops else "failed"
            }
            
            logger.info(f"File operations test completed for {sandbox_id}. Success rate: {test_results['summary']['success_rate']:.2f}")
            return test_results
            
        except Exception as e:
            error_msg = f"Error testing file operations: {str(e)}"
            logger.error(error_msg)
            return {
                "status": "error",
                "message": error_msg,
                "exception": str(e)
            }
