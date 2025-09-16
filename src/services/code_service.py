"""
Code management service for sandbox operations.
"""
import sys
import os
import logging
import asyncio
from typing import Dict, List, Any, Tuple, Optional

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from docker_tools import sandbox_manager
from interfaces.sandbox_interfaces import CodeOperationInterface
from utils.common_utils import LoggingUtilities, ValidationUtilities, PathUtilities

logger = logging.getLogger(__name__)


class CodeManagementService(CodeOperationInterface):
    """Service for managing code operations in sandboxes."""
    
    def __init__(self):
        self.sandbox_manager = sandbox_manager
        self.logger_utils = LoggingUtilities()
        self.validator = ValidationUtilities()
        self.path_utils = PathUtilities()

    def load_code(self, sandbox_id: str) -> Tuple[Dict[str, str], str]:
        """Load code from the Docker sandbox container."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            logger.error(f"Invalid sandbox ID: {sandbox_id}")
            return {}, "{}"
        
        self.logger_utils.log_operation_start("Load Code", sandbox_id)
        
        try:
            # Check if sandbox exists
            if hasattr(self.sandbox_manager, 'containers'):
                if sandbox_id not in self.sandbox_manager.containers:
                    error_msg = f"Sandbox {sandbox_id} not found in active containers"
                    logger.error(error_msg)
                    return {}, "{}"
            
            code_map, package_json = self.sandbox_manager.load_code(sandbox_id)
            
            # Log details about loaded files
            for path, content in code_map.items():
                self.logger_utils.log_file_operation("Loaded", path, len(content))
            
            self.logger_utils.log_operation_success(
                "Load Code", 
                sandbox_id, 
                files_count=len(code_map),
                package_json_size=len(package_json)
            )
            
            return code_map, package_json
            
        except Exception as e:
            self.logger_utils.log_operation_failure("Load Code", sandbox_id, e)
            return {}, "{}"

    async def save_code(self, sandbox_id: str, code_map: Dict[str, str]) -> Dict[str, Any]:
        """Save code to the Docker sandbox container with comprehensive error handling."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            return {"status": "error", "message": "Invalid sandbox ID"}
        
        if not self.validator.validate_code_map(code_map):
            return {"status": "error", "message": "Invalid code map provided"}
        
        if not code_map:
            return {"status": "error", "message": "No code files provided"}
        
        self.logger_utils.log_operation_start("Save Code", sandbox_id, files_count=len(code_map))
        
        # Check if sandbox exists
        if hasattr(self.sandbox_manager, 'containers'):
            if sandbox_id not in self.sandbox_manager.containers:
                error_msg = f"Sandbox {sandbox_id} not found in active containers"
                logger.error(error_msg)
                return {"status": "error", "message": error_msg}
        
        # Log files being written and clean content
        cleaned_code_map = {}
        for path, content in code_map.items():
            cleaned_content = self._clean_code_content(content)
            cleaned_code_map[path] = cleaned_content
            self.logger_utils.log_file_operation("Writing", path, len(cleaned_content))
        
        try:
            result = self.sandbox_manager.edit_code(sandbox_id, cleaned_code_map)
            
            # Process the result
            return await self._process_save_result(sandbox_id, cleaned_code_map, result)
            
        except Exception as e:
            self.logger_utils.log_operation_failure("Save Code", sandbox_id, e)
            return {
                "status": "error",
                "message": f"Error saving code: {str(e)}",
                "exception": str(e)
            }

    async def _process_save_result(self, sandbox_id: str, code_map: Dict[str, str], result: Dict[str, Any]) -> Dict[str, Any]:
        """Process the result of a save operation and perform verification."""
        success_count = result.get("success_count", 0)
        total_files = len(code_map)
        
        # Give container time to persist files
        await asyncio.sleep(0.5)
        
        if success_count == total_files:
            # Verify files were actually written
            verification_result = self._verify_saved_files(sandbox_id, code_map)
            
            if verification_result["all_verified"]:
                self.logger_utils.log_operation_success(
                    "Save Code", 
                    sandbox_id, 
                    files_written=success_count
                )
                return {
                    "status": "success",
                    "sandbox_id": sandbox_id,
                    "files_written": success_count,
                    "details": result
                }
            else:
                logger.warning("File verification failed - files may not have been persisted correctly")
                return {
                    "status": "warning",
                    "message": "Files written but verification failed",
                    "sandbox_id": sandbox_id,
                    "files_written": success_count,
                    "verification_failed": True,
                    "verification_details": verification_result,
                    "details": result
                }
        
        elif success_count > 0:
            logger.warning(f"Partially successful: {success_count}/{total_files} files written")
            return {
                "status": "partial_success",
                "sandbox_id": sandbox_id,
                "files_written": success_count,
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

    def _verify_saved_files(self, sandbox_id: str, expected_code_map: Dict[str, str]) -> Dict[str, Any]:
        """Verify that saved files match expected content."""
        try:
            verification_code_map, _ = self.sandbox_manager.load_code(sandbox_id)
            
            print(f"🔍 Verification: Expected {len(expected_code_map)} files, loaded {len(verification_code_map)} files")
            print(f"🔍 Expected files: {list(expected_code_map.keys())}")
            print(f"🔍 Loaded files: {list(verification_code_map.keys())}")
            
            verification_results = {}
            all_verified = True
            
            for path, expected_content in expected_code_map.items():
                if path in verification_code_map:
                    actual_content = verification_code_map[path]
                    is_match = actual_content == expected_content
                    verification_results[path] = {
                        "found": True,
                        "content_match": is_match,
                        "expected_length": len(expected_content),
                        "actual_length": len(actual_content)
                    }
                    
                    if not is_match:
                        all_verified = False
                        logger.warning(f"Content mismatch for {path}")
                        print(f"⚠️ Content mismatch for {path}: expected {len(expected_content)} chars, got {len(actual_content)} chars")
                else:
                    verification_results[path] = {"found": False}
                    all_verified = False
                    logger.warning(f"File {path} not found after save")
                    print(f"❌ File {path} not found after save")
            
            return {
                "all_verified": all_verified,
                "results": verification_results,
                "files_loaded": len(verification_code_map)
            }
            
        except Exception as e:
            logger.warning(f"Could not verify file persistence: {e}")
            return {
                "all_verified": False,
                "error": str(e)
            }

    def verify_code(self, sandbox_id: str, file_path: str) -> Dict[str, Any]:
        """Verify that a file exists and has the expected content in the container."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            return {"status": "error", "message": "Invalid sandbox ID"}
        
        if not self.path_utils.validate_file_path(file_path):
            return {"status": "error", "message": "Invalid file path"}
        
        try:
            logger.info(f"Verifying file {file_path} in sandbox {sandbox_id}")
            
            code_map, _ = self.sandbox_manager.load_code(sandbox_id)
            
            if file_path in code_map:
                content = code_map[file_path]
                logger.info(f"File {file_path} found with {len(content)} characters")
                
                return {
                    "status": "found",
                    "file_path": file_path,
                    "content_length": len(content),
                    "content": content
                }
            else:
                logger.warning(f"File {file_path} NOT FOUND in container")
                return {
                    "status": "not_found",
                    "file_path": file_path,
                    "available_files": list(code_map.keys())
                }
                
        except Exception as e:
            self.logger_utils.log_operation_failure("Verify Code", sandbox_id, e, file_path=file_path)
            return {
                "status": "error",
                "message": f"Error verifying file: {str(e)}",
                "exception": str(e)
            }

    async def create_files_from_plan(self, plan: Dict[str, Any], sandbox_id: str) -> Dict[str, Any]:
        """Create files in the sandbox based on the AI plan response."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            return {"status": "error", "message": "Invalid sandbox ID"}
        
        self.logger_utils.log_operation_start("Create Files from Plan", sandbox_id)
        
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
                    
                    if not self.path_utils.validate_file_path(file_path):
                        logger.warning(f"Skipping file with invalid path: {file_path}")
                        continue
                    
                    # Clean up any malformed content (remove backslashes that cause syntax errors)
                    cleaned_content = self._clean_code_content(content)
                    
                    # Add to code map for batch editing
                    code_map[file_path] = cleaned_content
            
            # Save the files in the sandbox
            if code_map:
                result = await self.save_code(sandbox_id, code_map)
                
                if result.get("status") == "success":
                    self.logger_utils.log_operation_success(
                        "Create Files from Plan", 
                        sandbox_id, 
                        files_created=len(code_map)
                    )
                
                return {
                    "status": result.get("status", "unknown"),
                    "message": f"Created {len(code_map)} files in sandbox",
                    "files_created": len(code_map),
                    "sandbox_id": sandbox_id,
                    "save_result": result
                }
            else:
                return {
                    "status": "warning",
                    "message": "No files to create",
                    "files_created": 0,
                    "sandbox_id": sandbox_id
                }
                
        except Exception as e:
            self.logger_utils.log_operation_failure("Create Files from Plan", sandbox_id, e)
            return {
                "status": "error",
                "message": f"Failed to create files: {str(e)}",
                "sandbox_id": sandbox_id
            }

    async def update_specific_file_with_retry(self, sandbox_id: str, file_path: str, content: str, max_retries: int = 3) -> Dict[str, Any]:
        """Update a specific file with retry mechanism for better reliability."""
        if not self.validator.validate_sandbox_id(sandbox_id):
            return {"status": "error", "message": "Invalid sandbox ID"}
        
        if not self.path_utils.validate_file_path(file_path):
            return {"status": "error", "message": "Invalid file path"}
        
        if not self.validator.validate_file_content(content):
            return {"status": "error", "message": "Invalid file content"}
        
        for attempt in range(max_retries):
            logger.info(f"Attempt {attempt + 1}/{max_retries} to update {file_path}")
            
            try:
                # Step 1: Write the file
                result = await self.save_code(sandbox_id, {file_path: content})
                
                if result.get("status") != "success":
                    logger.warning(f"Write attempt {attempt + 1} failed: {result}")
                    if attempt < max_retries - 1:
                        await asyncio.sleep(2)
                    continue
                
                # Step 2: Verify the file was written correctly
                await asyncio.sleep(1)  # Give more time for persistence
                
                verification = self.verify_code(sandbox_id, file_path)
                
                if verification.get("status") == "found":
                    if verification.get("content") == content:
                        self.logger_utils.log_operation_success(
                            "Update File with Retry", 
                            sandbox_id, 
                            file_path=file_path,
                            attempts=attempt + 1
                        )
                        return {
                            "status": "success",
                            "message": f"{file_path} updated successfully on attempt {attempt + 1}",
                            "sandbox_id": sandbox_id,
                            "file_path": file_path,
                            "attempts": attempt + 1
                        }
                    else:
                        logger.warning(f"Content mismatch on attempt {attempt + 1}")
                else:
                    logger.warning(f"File not found after write on attempt {attempt + 1}")
                
                if attempt < max_retries - 1:
                    logger.info("Retrying in 2 seconds...")
                    await asyncio.sleep(2)
                    
            except Exception as e:
                logger.error(f"Exception on attempt {attempt + 1}: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2)
        
        # All attempts failed
        self.logger_utils.log_operation_failure(
            "Update File with Retry", 
            sandbox_id, 
            Exception(f"Failed after {max_retries} attempts"),
            file_path=file_path
        )
        return {
            "status": "error",
            "message": f"Failed to update {file_path} after {max_retries} attempts",
            "sandbox_id": sandbox_id,
            "file_path": file_path,
            "attempts": max_retries
        }

    def _clean_code_content(self, content: str) -> str:
        """Clean up malformed code content to prevent syntax errors."""
        if not content:
            return content
        
        # Remove backslashes that cause JavaScript/TypeScript syntax errors
        # This fixes issues like: "text",\    author: "name"
        cleaned = content.replace('",\\', '",')
        cleaned = cleaned.replace("',\\", "',")
        
        # Remove any other problematic backslashes in object literals
        import re
        # Fix patterns like: "text",\    field: "value"
        cleaned = re.sub(r'",\\\s+', '",\n    ', cleaned)
        cleaned = re.sub(r"',\\\s+", "',\n    ", cleaned)
        
        return cleaned
