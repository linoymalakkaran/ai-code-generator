"""
Agent service for handling AI operations.
"""
import sys
import os
import uuid
import time
import logging
import traceback
from typing import Dict, List, AsyncGenerator, Optional

# Add project root to path for imports  
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from baml_client.sync_client import BamlSyncClient, b
from baml_client.types import Message as ConvoMessage

from tools import create_app_environment, edit_code, load_code, create_project_zip
from session_manager import SessionManager
from factories.session_factory import SessionManagerFactory
from interfaces.session_interfaces import SessionManagerComposite
from models.message import Message, MessageType
from services.multimodal_service import MultimodalService

logger = logging.getLogger(__name__)


class AgentService:
    """Service class for handling AI agent operations."""
    
    def __init__(self, session_manager: SessionManagerComposite = None):
        """Initialize AgentService with dependency injection for session manager."""
        self.model_client: BamlSyncClient = b
        self.session_data: Dict[str, Dict] = {}  # map of session -> session_data
        self.history: List[Dict] = []
        self.session_manager = session_manager or SessionManagerFactory.create_session_manager()
        print(f"🔧 AgentService initialized with {SessionManagerFactory.get_session_manager_type(self.session_manager)} session manager")

    async def init(self, session_id: str, user_id: str = None, jwt_token: str = None) -> bool:
        """Initialize a session and its environment."""
        print(f"🚀 AgentService.init called for session: {session_id}, user: {user_id}")
        
        if not user_id:
            print(f"❌ Cannot initialize session {session_id} without authenticated user")
            raise ValueError("User authentication required for session initialization")
        
        # Store JWT token for RLS operations if provided
        if jwt_token:
            print(f"🔐 JWT token provided for session {session_id}")
            # Create a user-authenticated session manager if JWT token is available
            from factories.session_factory import SessionManagerFactory
            self.session_manager = SessionManagerFactory.create_session_manager(user_jwt_token=jwt_token)
        
        exists = await self.create_app_environment(session_id, user_id)
        print(f"✅ AgentService.init completed for session: {session_id}, exists: {exists}")
        return exists

    async def create_app_environment(self, session_id: str, user_id: str = None) -> bool:
        """Create or restore app environment for a session."""
        print(f"🐳 Creating app environment for session: {session_id}, user: {user_id}")
        
        if not user_id:
            print(f"❌ Cannot create app environment for session {session_id} without authenticated user")
            raise ValueError("User authentication required for app environment creation")
        
        # Check if session already exists in memory first
        if session_id in self.session_data:
            print(f"♻️ Session {session_id} already exists in memory")
            return True
        
        # Check if session exists in database
        if self.session_manager.session_exists(session_id, user_id):
            print(f"📖 Loading existing session: {session_id}")
            session_data = self.session_manager.load_session(session_id, user_id)
            
            if session_data:
                # Get container data from latest_result (where it's stored)
                container_data = session_data.get("latest_result", {})
                container_id = container_data.get("sandbox_id")
                
                print(f"📋 Session data loaded: {list(session_data.keys())}")
                print(f"📋 Container data: {list(container_data.keys())}")
                print(f"📋 Sandbox ID: {container_id}")
                print(f"📋 Container ID: {container_data.get('container_id')}")
                
                if container_id:
                    # Try to restart existing container
                    from docker_tools import DockerSandboxManager
                    sandbox_manager = DockerSandboxManager()
                    
                    # Use the actual Docker container_id, not sandbox_id
                    docker_container_id = container_data.get("container_id", container_id)
                    
                    # Check if container is still running
                    if sandbox_manager.is_container_running(docker_container_id):
                        print(f"♻️ Container {docker_container_id} is already running")
                        self.session_data[session_id] = container_data
                        return True
                    else:
                        # Try to start existing container with retry logic
                        print(f"🔄 Attempting to restart container {docker_container_id}...")
                        success, url_or_error = sandbox_manager.start_existing_container(docker_container_id)
                        
                        if success:
                            print(f"🔄 Restarted existing container {docker_container_id}")
                            container_data["url"] = url_or_error
                            self.session_data[session_id] = container_data
                            self.session_manager.update_container_data(session_id, container_data, user_id)
                            return True
                        else:
                            print(f"❌ Failed to restart container {docker_container_id}: {url_or_error}")
                            
                            # Try one more time after a short delay
                            import time
                            print(f"🔄 Retrying container restart after 2 seconds...")
                            time.sleep(2)
                            success, url_or_error = sandbox_manager.start_existing_container(docker_container_id)
                            
                            if success:
                                print(f"🔄 Restarted existing container {docker_container_id} on retry")
                                container_data["url"] = url_or_error
                                self.session_data[session_id] = container_data
                                self.session_manager.update_container_data(session_id, container_data, user_id)
                                return True
                            else:
                                print(f"❌ Failed to restart container {docker_container_id} on retry: {url_or_error}")
                                # Container couldn't be restarted, but we should still try to use the existing session
                                # Don't create a new container, just return the existing session data
                                print(f"⚠️ Using existing session data despite container restart failure")
                                self.session_data[session_id] = container_data
                                return True
                else:
                    print(f"⚠️ Session exists but no container_id found, creating new container")
                    # Session exists but no container data, create new container
            else:
                print(f"⚠️ Session exists in database but couldn't load data, creating new container")
                # Session exists but couldn't load data, create new container
        
        # Create new container only if session doesn't exist in database or has no container data
        print(f"🔧 Session {session_id} creating new environment...")
        container_data = create_app_environment()
        self.session_data[session_id] = container_data
        
        # Save session data - user_id is guaranteed to exist at this point
        self.session_manager.create_session(session_id, user_id, container_data)
        
        print(f"✅ Environment created for session: {session_id}")
        return False

    async def load_code(self, session_id: str) -> Dict:
        """Load code from the session's sandbox."""
        sandbox_id = self.session_data[session_id]["sandbox_id"]
        return load_code(sandbox_id)

    async def edit_code(self, session_id: str, code_map: Dict[str, str]) -> str:
        """Edit code in the session's sandbox."""
        print(f"🔧 AgentService.edit_code called for session: {session_id} with {len(code_map)} files")
        sandbox_id = self.session_data[session_id]["sandbox_id"]
        print(f"📦 Using sandbox_id: {sandbox_id}")
        
        for path, content in code_map.items():
            print(f"📝 File: {path} ({len(content)} chars)")
        
        result = edit_code(sandbox_id, code_map)
        print(f"✅ edit_code result: {result}")
        return result

    async def add_to_history(self, session_id: str, user_feedback: str, agent_plan: str, user_id: str = None):
        """Add interaction to session history."""
        print(f"📝 Adding to history for session {session_id}, user: {user_id}")
        
        if not user_id:
            print(f"❌ Cannot add to history for session {session_id} without authenticated user")
            raise ValueError("User authentication required for chat history")
        
        # Add to session-specific persistent storage
        self.session_manager.add_to_chat_history(session_id, user_id, "user", user_feedback, "user_feedback")
        self.session_manager.add_to_chat_history(session_id, user_id, "assistant", agent_plan, "agent_plan")
        
        # Also keep in memory for current session (for compatibility)
        self.history.append({"role": "user", "content": user_feedback})
        self.history.append({"role": "assistant", "content": agent_plan})

    def get_history(self, session_id: Optional[str] = None, user_id: str = None) -> List[ConvoMessage]:
        """Get conversation history for a session."""
        if session_id:
            # Get session-specific history from persistent storage
            chat_history = self.session_manager.get_chat_history(session_id, user_id)
            return [
                ConvoMessage(role=msg["role"], content=msg["content"])
                for msg in chat_history
                if msg.get("message_type") in ["user_feedback", "agent_plan"]
            ]
        else:
            # Fallback to in-memory history (for compatibility)
            return [
                ConvoMessage(role=msg["role"], content=msg["content"])
                for msg in self.history
            ]

    async def send_feedback(
        self, 
        session_id: str, 
        feedback: str, 
        attached_files: Optional[List] = None,
        user_id: str = None
    ) -> AsyncGenerator[Dict, None]:
        """Process user feedback and generate AI responses."""
        if not user_id:
            yield Message.new(MessageType.ERROR, {
                "error": "Authentication required",
                "message": "Please login to continue"
            }).to_dict()
            return
            
        yield Message.new(MessageType.UPDATE_IN_PROGRESS, {}).to_dict()

        try:
            # Load current code state
            code_map, package_json = await self.load_code(session_id)
            print(f"🔍 Loaded {len(code_map)} existing files from sandbox")

            code_files = []
            for path, content in code_map.items():
                code_files.append({"path": path, "content": str(content)})

            history = self.get_history(session_id)
            new_code_map = {}
            plan_msg_id = str(uuid.uuid4())
            file_msg_id = str(uuid.uuid4())
            sent_plan = False
            
            # Strategy 1: Try streaming approach first
            print(f"🚀 Attempting streaming approach for session {session_id}")
            streaming_success = False
            
            try:
                # Use multimodal service to determine function and process files
                try:
                    multimodal_service = MultimodalService()
                    function_name, processed_files = multimodal_service.get_function_and_processed_files(attached_files)
                    
                    logger.info(f"Selected BAML function: {function_name}")
                    print(f"🎯 Selected BAML function: {function_name}")
                    if processed_files:
                        logger.info(f"Processed {len(processed_files)} attached files")
                        print(f"📎 Processed {len(processed_files)} attached files")
                    
                except Exception as multimodal_error:
                    logger.error(f"Error processing multimodal files: {multimodal_error}")
                    print(f"⚠️ Multimodal processing failed: {multimodal_error}, falling back to EditCode")
                    function_name = "EditCode"
                    processed_files = []
                
                # Call the appropriate BAML function based on file types
                if function_name == "EditCodeWithPdf" and processed_files:
                    logger.info("Using EditCodeWithPdf function")
                    stream = self.model_client.stream.EditCodeWithPdf(
                        history, feedback, code_files, package_json, processed_files[0]  # First PDF
                    )
                elif function_name == "EditCodeWithImage" and processed_files:
                    logger.info("Using EditCodeWithImage function")
                    stream = self.model_client.stream.EditCodeWithImage(
                        history, feedback, code_files, package_json, processed_files[0]  # First image
                    )
                else:
                    # Fallback to original EditCode function
                    logger.info("Using fallback EditCode function")
                    stream = self.model_client.stream.EditCode(
                        history, feedback, code_files, package_json, attached_files or []
                    )
                
                # Streaming control variables
                max_empty_partials = 30
                empty_partial_count = 0
                timeout_start = time.time()
                timeout_duration = 60
                
                for partial in stream:
                    # Timeout check
                    if time.time() - timeout_start > timeout_duration:
                        print(f"⏰ Streaming timeout after {timeout_duration}s, switching to fallback")
                        break
                    
                    # Get plan text
                    plan_text = partial.plan.value if hasattr(partial.plan, 'value') and partial.plan.value else ""
                    plan_state = getattr(partial.plan, 'state', 'unknown')
                    files_count = len(partial.files) if hasattr(partial, 'files') else 0
                    
                    print(f"📦 Stream partial: state={plan_state}, files={files_count}, plan_len={len(plan_text)}")
                    
                    # Debug: Show which files are in this partial
                    if hasattr(partial, 'files') and partial.files:
                        print(f"🔍 Files in this partial:")
                        for idx, file in enumerate(partial.files):
                            content_info = f"{len(file.content)} chars" if file.content else "null/empty"
                            print(f"    {idx+1}. {file.path} - {content_info}")
                    
                    # Detect empty partial loops
                    if plan_state == "Pending" and not plan_text and files_count == 0:
                        empty_partial_count += 1
                        if empty_partial_count > max_empty_partials:
                            print(f"🛑 Breaking infinite loop after {empty_partial_count} empty partials")
                            break
                    else:
                        empty_partial_count = 0
                    
                    # Handle plan updates
                    if plan_text and not sent_plan and plan_state != "Complete":
                        print(f"📝 Sending partial plan: {plan_text[:50]}...")
                        yield Message.new(
                            MessageType.AGENT_PARTIAL,
                            {"text": plan_text},
                            id=plan_msg_id,
                            session_id=session_id,
                        ).to_dict()
                    
                    if plan_state == "Complete" and plan_text and not sent_plan:
                        print(f"✅ Plan complete: {plan_text[:50]}...")
                        yield Message.new(
                            MessageType.AGENT_FINAL,
                            {"text": plan_text},
                            id=plan_msg_id,
                            session_id=session_id,
                        ).to_dict()
                        await self.add_to_history(session_id, feedback, plan_text, user_id)
                        sent_plan = True
                    
                    # Process files immediately as they arrive
                    if hasattr(partial, 'files') and partial.files:
                        for file in partial.files:
                            if file.path:
                                if file.content is None:
                                    print(f"🗑️ File deletion requested: {file.path}")
                                    continue
                                elif file.content and file.path not in new_code_map:
                                    print(f"📁 Streaming file received: {file.path} ({len(file.content)} chars)")
                                    yield Message.new(
                                        MessageType.UPDATE_FILE,
                                        {"text": f"Processing {file.path}"},
                                        id=file_msg_id,
                                        session_id=session_id,
                                    ).to_dict()
                                    new_code_map[file.path] = file.content
                                    streaming_success = True
                
                print(f"🔧 Streaming phase complete. Collected {len(new_code_map)} files")
                
            except Exception as stream_error:
                print(f"❌ Streaming error: {stream_error}")
                streaming_success = False
            
            # Strategy 2: If streaming failed or got no files, use direct approach
            if not new_code_map or not streaming_success:
                print("🔄 Falling back to direct API call...")
                try:
                    # Use multimodal service to determine function and process files
                    try:
                        multimodal_service = MultimodalService()
                        function_name, processed_files = multimodal_service.get_function_and_processed_files(attached_files)
                        
                        logger.info(f"Direct call using function: {function_name}")
                        print(f"🎯 Direct call using function: {function_name}")
                        
                    except Exception as multimodal_error:
                        logger.error(f"Error processing multimodal files in direct call: {multimodal_error}")
                        print(f"⚠️ Multimodal processing failed in direct call: {multimodal_error}, falling back to EditCode")
                        function_name = "EditCode"
                        processed_files = []
                    
                    # Call the appropriate BAML function based on file types
                    if function_name == "EditCodeWithPdf" and processed_files:
                        logger.info("Direct call using EditCodeWithPdf function")
                        direct_result = self.model_client.EditCodeWithPdf(
                            history, feedback, code_files, package_json, processed_files[0]  # First PDF
                        )
                    elif function_name == "EditCodeWithImage" and processed_files:
                        logger.info("Direct call using EditCodeWithImage function")
                        direct_result = self.model_client.EditCodeWithImage(
                            history, feedback, code_files, package_json, processed_files[0]  # First image
                        )
                    else:
                        # Fallback to original EditCode function
                        logger.info("Direct call using fallback EditCode function")
                        direct_result = self.model_client.EditCode(
                            history, feedback, code_files, package_json, attached_files or []
                        )
                    
                    # Handle plan from direct result
                    if hasattr(direct_result, 'plan') and direct_result.plan and not sent_plan:
                        plan_text = direct_result.plan
                        print(f"✅ Direct plan received: {plan_text[:50]}...")
                        yield Message.new(
                            MessageType.AGENT_FINAL,
                            {"text": plan_text},
                            id=plan_msg_id,
                            session_id=session_id,
                        ).to_dict()
                        await self.add_to_history(session_id, feedback, plan_text, user_id)
                        sent_plan = True
                    
                    # Handle files from direct result
                    if hasattr(direct_result, 'files') and direct_result.files:
                        for file in direct_result.files:
                            if file.path:
                                if file.content is None:
                                    print(f"🗑️ Direct file deletion requested: {file.path}")
                                    continue
                                elif file.content and file.path not in new_code_map:
                                    print(f"📁 Direct file received: {file.path} ({len(file.content)} chars)")
                                    yield Message.new(
                                        MessageType.UPDATE_FILE,
                                        {"text": f"Processing {file.path}"},
                                        id=file_msg_id,
                                        session_id=session_id,
                                    ).to_dict()
                                    new_code_map[file.path] = file.content
                    
                    print(f"🎯 Direct approach complete. Total files: {len(new_code_map)}")
                    
                except Exception as direct_error:
                    print(f"❌ Direct approach also failed: {direct_error}")
                    yield Message.new(
                        MessageType.AGENT_FINAL,
                        {"text": f"I encountered an error processing your request: {str(direct_error)}"},
                        id=plan_msg_id,
                        session_id=session_id,
                    ).to_dict()
            
            # Strategy 3: Write code to sandbox (most critical part)
            if new_code_map:
                print(f"💻 Writing {len(new_code_map)} files to sandbox {session_id}...")
                
                for file_path, content in new_code_map.items():
                    print(f"   📄 {file_path}: {len(content)} characters")
                
                try:
                    write_result = await self.edit_code(session_id, new_code_map)
                    print(f"✅ Successfully wrote code to sandbox: {write_result}")
                    
                    yield Message.new(
                        MessageType.UPDATE_FILE,
                        {"text": f"Successfully updated {len(new_code_map)} files in sandbox"},
                        id=file_msg_id,
                        session_id=session_id,
                    ).to_dict()
                    
                except Exception as write_error:
                    print(f"❌ CRITICAL: Failed to write code to sandbox: {write_error}")
                    import traceback
                    traceback.print_exc()
                    
                    # Try to write files one by one to identify problematic files
                    successful_writes = 0
                    for file_path, content in new_code_map.items():
                        try:
                            single_file_map = {file_path: content}
                            await self.edit_code(session_id, single_file_map)
                            successful_writes += 1
                            print(f"✅ Successfully wrote individual file: {file_path}")
                        except Exception as single_error:
                            print(f"❌ Failed to write individual file {file_path}: {single_error}")
                    
                    if successful_writes > 0:
                        yield Message.new(
                            MessageType.UPDATE_FILE,
                            {"text": f"Partially successful: wrote {successful_writes}/{len(new_code_map)} files"},
                            id=file_msg_id,
                            session_id=session_id,
                        ).to_dict()
            else:
                print("⚠️ No code files were generated by the AI!")
                yield Message.new(
                    MessageType.UPDATE_FILE,
                    {"text": "No code changes were generated. Please try rephrasing your request."},
                    id=file_msg_id,
                    session_id=session_id,
                ).to_dict()

        except Exception as e:
            print(f"❌ FATAL ERROR in send_feedback: {e}")
            import traceback
            traceback.print_exc()
            
            yield Message.new(
                MessageType.AGENT_FINAL,
                {"text": f"I encountered a system error: {str(e)}. Please try again."},
                session_id=session_id,
            ).to_dict()
        
        # Always send completion message
        yield Message.new(
            MessageType.UPDATE_COMPLETED, 
            {"message": "Response processing complete"}, 
            session_id=session_id
        ).to_dict()

    async def send_chat_message(
        self, 
        session_id: str, 
        message: str, 
        attached_files: Optional[List] = None,
        user_id: str = None
    ) -> AsyncGenerator[Dict, None]:
        """Handle chat mode messages without code generation."""
        if not user_id:
            yield Message.new(MessageType.ERROR, {
                "error": "Authentication required",
                "message": "Please login to continue"
            }).to_dict()
            return
            
        yield Message.new(MessageType.UPDATE_IN_PROGRESS, {}).to_dict()

        try:
            # Load current code for context
            code_map, package_json = await self.load_code(session_id)
            
            # Convert code_map to File[] format for BAML function
            code_files = []
            for path, content in code_map.items():
                code_files.append({"path": path, "content": str(content)})
            
            # Get conversation history
            history = self.get_history(session_id)
            
            # Process attached files if any
            processed_message = message
            if attached_files:
                try:
                    multimodal_service = MultimodalService()
                    processed_files = multimodal_service.process_attached_files(attached_files)
                    file_description = multimodal_service.create_file_description(processed_files)
                    if file_description:
                        processed_message += file_description
                except Exception as e:
                    logger.error(f"Error processing attached files in chat mode: {str(e)}")

            # Use ChatAboutCode BAML function
            print(f"💬 Sending chat message to AI for session {session_id}")
            chat_response = self.model_client.ChatAboutCode(
                history, processed_message, code_files, package_json
            )
            
            # Add to history
            await self.add_to_history(session_id, message, chat_response, user_id)
            
            # Send response
            yield Message.new(
                MessageType.CHAT_RESPONSE,
                {"text": chat_response},
                session_id=session_id,
            ).to_dict()

        except Exception as e:
            logger.error(f"Error in chat mode: {str(e)}")
            print(f"❌ Chat mode error: {e}")
            
            yield Message.new(
                MessageType.CHAT_RESPONSE,
                {"text": f"I encountered an error: {str(e)}. Please try again."},
                session_id=session_id,
            ).to_dict()

        yield Message.new(
            MessageType.UPDATE_COMPLETED, 
            {"message": "Chat response complete"}, 
            session_id=session_id
        ).to_dict()

    def get_session_data(self, session_id: str) -> Optional[Dict]:
        """Get session data for a specific session."""
        return self.session_data.get(session_id)

    def create_project_zip(self, session_id: str) -> bytes:
        """Create a ZIP file of the project in the session's sandbox."""
        sandbox_id = self.session_data[session_id]["sandbox_id"]
        return create_project_zip(sandbox_id)

    async def save_session_screenshot(self, session_id: str, preview_base64: str, user_id: str) -> bool:
        """Save a screenshot to a session."""
        try:
            # Load current session data
            session_data = self.session_manager.load_session(session_id, user_id)
            if not session_data:
                logger.error(f"Session {session_id} not found for user {user_id}")
                return False
            
            # Update session with screenshot
            session_data["preview_base64"] = preview_base64
            
            # Save updated session
            success = self.session_manager.save_session(session_id, session_data, user_id)
            
            if success:
                logger.info(f"✅ Screenshot saved for session {session_id}")
            else:
                logger.error(f"❌ Failed to save screenshot for session {session_id}")
            
            return success
            
        except Exception as e:
            logger.error(f"❌ Error saving screenshot for session {session_id}: {e}")
            return False