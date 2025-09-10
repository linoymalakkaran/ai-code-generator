import json
import time
import uuid
import sys
import os
from dataclasses import dataclass
from enum import Enum
from typing import Dict, AsyncGenerator
import asyncio

# Add project root and src directory to Python path for imports
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Response
from fastapi.middleware.cors import CORSMiddleware

from baml_client.sync_client import BamlSyncClient, b
from baml_client.types import Message as ConvoMessage

import json
import time
import uuid
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from baml_client.sync_client import BamlSyncClient, b
from baml_client.types import Message as ConvoMessage

from tools import create_app_environment, edit_code, load_code, create_file_from_plan, get_sandbox_url, create_project_zip
from session_manager import SessionManager


class MessageType(Enum):
    INIT = "init"
    USER = "user"
    AGENT_PARTIAL = "agent_partial"
    AGENT_FINAL = "agent_final"
    LOAD_CODE = "load_code"
    SAVE_FILES = "save_files"
    EDIT_CODE = "edit_code"
    UPDATE_IN_PROGRESS = "update_in_progress"
    UPDATE_FILE = "update_file"
    UPDATE_COMPLETED = "update_completed"
    TAB_SYNC = "tab_sync"


@dataclass
class Message:
    id: str
    timestamp: int
    type: MessageType
    data: dict
    session_id: str

    @classmethod
    def new(
        cls,
        type: MessageType,
        data: dict,
        id: str | None = None,
        session_id: str | None = None,
    ) -> "Message":
        return cls(
            type=type,
            data=data,
            id=id or str(uuid.uuid4()),
            timestamp=time.time_ns() // 1_000_000,
            session_id=session_id or str(uuid.uuid4()),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type.value,
            "data": self.data,
            "timestamp": self.timestamp,
            "session_id": self.session_id,
        }


class Agent:
    def __init__(self):
        self.model_client: BamlSyncClient = b
        self.session_data: dict = {}  # map of session -> session_data
        self.history: list[dict] = []
        self.session_manager = SessionManager()

    async def init(self, session_id: str) -> bool:
        print(f"🚀 Agent.init called for session: {session_id}")
        exists = await self.create_app_environment(session_id)
        print(f"✅ Agent.init completed for session: {session_id}, exists: {exists}")
        return exists

    async def create_app_environment(self, session_id: str):
        print(f"🐳 Creating app environment for session: {session_id}")
        
        # Check if session already exists
        if self.session_manager.session_exists(session_id):
            print(f"📖 Loading existing session: {session_id}")
            session_data = self.session_manager.load_session(session_id)
            
            if session_data:
                container_data = session_data.get("container_data", {})
                container_id = container_data.get("sandbox_id")
                
                if container_id:
                    # Try to restart existing container
                    from docker_tools import DockerSandboxManager
                    sandbox_manager = DockerSandboxManager()
                    
                    # Check if container is still running
                    if sandbox_manager.is_container_running(container_id):
                        print(f"♻️ Container {container_id} is already running")
                        self.session_data[session_id] = container_data
                        return True
                    else:
                        # Try to start existing container
                        success, url_or_error = sandbox_manager.start_existing_container(container_id)
                        if success:
                            print(f"� Restarted existing container {container_id}")
                            container_data["url"] = url_or_error
                            self.session_data[session_id] = container_data
                            self.session_manager.update_container_data(session_id, container_data)
                            return True
                        else:
                            print(f"❌ Failed to restart container {container_id}: {url_or_error}")
                            # Fall through to create new container
        
        # Create new container if session doesn't exist or container couldn't be restarted
        if session_id not in self.session_data:
            print(f"🔧 Session {session_id} creating new environment...")
            container_data = create_app_environment()
            self.session_data[session_id] = container_data
            
            # Save session data
            self.session_manager.create_session(session_id, container_data)
            
            print(f"✅ Environment created for session: {session_id}")
            return False

        print(f"♻️ Session {session_id} already exists in memory")
        return True

    async def load_code(self, *, session_id: str):
        sandbox_id = self.session_data[session_id]["sandbox_id"]
        return load_code(sandbox_id)

    async def edit_code(self, *, session_id: str, code_map: dict):
        print(f"🔧 Agent.edit_code called for session: {session_id} with {len(code_map)} files")
        sandbox_id = self.session_data[session_id]["sandbox_id"]
        print(f"📦 Using sandbox_id: {sandbox_id}")
        
        for path, content in code_map.items():
            print(f"📝 File: {path} ({len(content)} chars)")
        
        result = edit_code(sandbox_id, code_map)
        print(f"✅ edit_code result: {result}")
        return result

    async def add_to_history(self, session_id: str, user_feedback: str, agent_plan: str):
        print(f"📝 Adding to history for session {session_id}")
        
        # Add to session-specific persistent storage
        self.session_manager.add_to_chat_history(session_id, "user", user_feedback, "user_feedback")
        self.session_manager.add_to_chat_history(session_id, "assistant", agent_plan, "agent_plan")
        
        # Also keep in memory for current session (for compatibility)
        self.history.append(
            {
                "role": "user",
                "content": user_feedback,
            }
        )

        self.history.append(
            {
                "role": "assistant",
                "content": agent_plan,
            }
        )

    def get_history(self, session_id: str = None):
        if session_id:
            # Get session-specific history from persistent storage
            chat_history = self.session_manager.get_chat_history(session_id)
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

    async def send_feedback(self, *, session_id: str, feedback: str, attached_files: list = None):
        """Enhanced AI response handler with guaranteed code writing"""
        yield Message.new(MessageType.UPDATE_IN_PROGRESS, {}).to_dict()

        try:
            # Load current code state
            code_map, package_json = await self.load_code(session_id=session_id)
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
            print(f"� Attempting streaming approach for session {session_id}")
            streaming_success = False
            
            try:
                stream = self.model_client.stream.EditCode(history, feedback, code_files, package_json, attached_files or [])
                
                # Streaming control variables
                max_empty_partials = 30  # Reduced limit
                empty_partial_count = 0
                timeout_start = time.time()
                timeout_duration = 60  # Reduced to 1 minute
                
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
                        empty_partial_count = 0  # Reset counter on progress
                    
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
                        await self.add_to_history(session_id, feedback, plan_text)
                        sent_plan = True
                    
                    # Process files immediately as they arrive
                    if hasattr(partial, 'files') and partial.files:
                        for file in partial.files:
                            if file.path:
                                if file.content is None:
                                    # Handle file deletion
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
                    direct_result = self.model_client.EditCode(history, feedback, code_files, package_json, attached_files or [])
                    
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
                        await self.add_to_history(session_id, feedback, plan_text)
                        sent_plan = True
                    
                    # Handle files from direct result
                    if hasattr(direct_result, 'files') and direct_result.files:
                        for file in direct_result.files:
                            if file.path:
                                if file.content is None:
                                    # Handle file deletion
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
                    
                    print(f"� Direct approach complete. Total files: {len(new_code_map)}")
                    
                except Exception as direct_error:
                    print(f"❌ Direct approach also failed: {direct_error}")
                    # Generate an error response
                    yield Message.new(
                        MessageType.AGENT_FINAL,
                        {"text": f"I encountered an error processing your request: {str(direct_error)}"},
                        id=plan_msg_id,
                        session_id=session_id,
                    ).to_dict()
            
            # Strategy 3: Write code to sandbox (most critical part)
            if new_code_map:
                print(f"💻 Writing {len(new_code_map)} files to sandbox {session_id}...")
                
                # Log each file before writing
                for file_path, content in new_code_map.items():
                    print(f"   📄 {file_path}: {len(content)} characters")
                
                try:
                    write_result = await self.edit_code(session_id=session_id, code_map=new_code_map)
                    print(f"✅ Successfully wrote code to sandbox: {write_result}")
                    
                    # Send final update about successful code writing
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
                            await self.edit_code(session_id=session_id, code_map=single_file_map)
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


# FastAPI app
app = FastAPI(title="Lovable Clone Docker Server")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global agent instance
agent = Agent()

# Connection manager for WebSocket connections
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Dict[str, WebSocket]] = {}  # session_id -> {connection_id: websocket}
        self.session_locks: Dict[str, bool] = {}

    async def connect(self, websocket: WebSocket, session_id: str):
        await websocket.accept()
        
        # Generate unique connection ID for this tab
        connection_id = str(uuid.uuid4())
        
        # Initialize session connections dict if needed
        if session_id not in self.active_connections:
            self.active_connections[session_id] = {}
        
        # Add this connection to the session
        self.active_connections[session_id][connection_id] = websocket
        self.session_locks.setdefault(session_id, False)
        
        print(f"✅ WebSocket connected for session: {session_id}, connection: {connection_id}")
        print(f"📊 Session {session_id} now has {len(self.active_connections[session_id])} active connections")
        
        return connection_id

    def disconnect(self, session_id: str, connection_id: str = None):
        if session_id in self.active_connections:
            if connection_id and connection_id in self.active_connections[session_id]:
                del self.active_connections[session_id][connection_id]
                print(f"❌ WebSocket disconnected for session: {session_id}, connection: {connection_id}")
            else:
                # Disconnect all connections for session (fallback)
                self.active_connections[session_id].clear()
                print(f"❌ All WebSocket connections disconnected for session: {session_id}")
            
            # Clean up empty session
            if not self.active_connections[session_id]:
                del self.active_connections[session_id]
                if session_id in self.session_locks:
                    del self.session_locks[session_id]
                print(f"🧹 Cleaned up empty session: {session_id}")
            else:
                print(f"📊 Session {session_id} still has {len(self.active_connections[session_id])} active connections")

    async def send_message(self, message: dict, session_id: str, exclude_connection: str = None):
        """Send message to all connections for a session, optionally excluding one"""
        if session_id not in self.active_connections:
            return False
        
        connections = self.active_connections[session_id]
        successful_sends = 0
        failed_connections = []
        
        for connection_id, websocket in connections.items():
            # Skip excluded connection (useful when broadcasting from one tab)
            if exclude_connection and connection_id == exclude_connection:
                continue
                
            try:
                await websocket.send_text(json.dumps(message))
                successful_sends += 1
            except Exception as e:
                print(f"Error sending message to {session_id}:{connection_id}: {e}")
                failed_connections.append(connection_id)
        
        # Remove failed connections
        for failed_connection in failed_connections:
            self.disconnect(session_id, failed_connection)
        
        print(f"📤 Sent message to {successful_sends}/{len(connections)} connections for session {session_id}")
        return successful_sends > 0

    async def broadcast_to_session(self, message: dict, session_id: str, sender_connection: str = None):
        """Broadcast a message to all tabs in a session except the sender"""
        return await self.send_message(message, session_id, exclude_connection=sender_connection)

    def is_session_busy(self, session_id: str) -> bool:
        return self.session_locks.get(session_id, False)
    
    def set_session_busy(self, session_id: str, busy: bool):
        self.session_locks[session_id] = busy

    def get_session_connection_count(self, session_id: str) -> int:
        """Get number of active connections for a session"""
        return len(self.active_connections.get(session_id, {}))

manager = ConnectionManager()

# Session management endpoints
@app.get("/api/sessions")
async def list_sessions():
    """Get list of all sessions"""
    agent = Agent()
    sessions = agent.session_manager.list_sessions()
    return {"sessions": sessions}

@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    """Get specific session information"""
    agent = Agent()
    session_data = agent.session_manager.load_session(session_id)
    
    if not session_data:
        return {"error": "Session not found"}, 404
    
    return {"session": session_data}

@app.get("/api/sessions/{session_id}/history")
async def get_session_history(session_id: str):
    """Get chat history for a session"""
    agent = Agent()
    
    if not agent.session_manager.session_exists(session_id):
        return {"error": "Session not found"}, 404
    
    history = agent.session_manager.get_chat_history(session_id)
    return {"history": history, "session_id": session_id}

@app.get("/api/sessions/{session_id}/container")
async def get_session_container(session_id: str):
    """Get container information for a session"""
    agent = Agent()
    container_data = agent.session_manager.get_container_data(session_id)
    
    if not container_data:
        return {"error": "Session or container not found"}, 404
    
    # Check if container is still running
    from docker_tools import DockerSandboxManager
    sandbox_manager = DockerSandboxManager()
    container_id = container_data.get("sandbox_id")
    
    if container_id:
        is_running = sandbox_manager.is_container_running(container_id)
        container_data["is_running"] = is_running
    
    return {"container": container_data, "session_id": session_id}


@app.get("/api/sessions/{session_id}/download")
async def download_project(session_id: str):
    """Download project as ZIP file directly from Docker container"""
    print(f"📥 Download request for session: {session_id}")
    
    try:
        # Get sandbox ID for this session
        if session_id not in agent.session_data:
            return Response(content="Session not found", status_code=404)
        
        sandbox_id = agent.session_data[session_id]["sandbox_id"]
        print(f"📦 Creating ZIP for sandbox: {sandbox_id}")
        
        # Create ZIP file directly from Docker container
        zip_data = create_project_zip(sandbox_id)
        
        # Generate filename with session ID and date
        from datetime import datetime
        filename = f"project-{session_id}-{datetime.now().strftime('%Y-%m-%d')}.zip"
        
        print(f"✅ Serving ZIP file: {filename} ({len(zip_data)} bytes)")
        
        # Return ZIP file as response
        return Response(
            content=zip_data,
            media_type="application/zip",
            headers={
                "Content-Disposition": f"attachment; filename={filename}",
                "Content-Length": str(len(zip_data))
            }
        )
        
    except Exception as e:
        print(f"❌ Error creating ZIP for session {session_id}: {e}")
        import traceback
        traceback.print_exc()
        return Response(content=f"Error creating ZIP file: {str(e)}", status_code=500)


@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    print(f"🔌 WebSocket connection request for session: {session_id}")
    print(f"🔌 WebSocket URL: {websocket.url}")
    print(f"🔌 Headers: {dict(websocket.headers)}")
    
    connection_id = await manager.connect(websocket, session_id)
    print(f"✅ WebSocket connected successfully for session: {session_id}, connection: {connection_id}")
    
    try:
        while True:
            print(f"📡 Waiting for message from session: {session_id}, connection: {connection_id}")
            data = await websocket.receive_text()
            print(f"📥 Received raw data for session {session_id}: {data}")
            msg = json.loads(data)
            print(f"📥 Parsed message for session {session_id}: {msg}")
            
            # Check if session is busy processing another request (only for USER messages)
            if msg.get("type") == MessageType.USER.value and manager.is_session_busy(session_id):
                print(f"⏳ Session {session_id} is busy, sending error response")
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "message": "Session is busy processing another request. Please wait.",
                    "from_connection": connection_id
                }))
                continue
            
            # Set session as busy ONLY for USER messages (AI processing)
            if msg.get("type") == MessageType.USER.value:
                print(f"🔒 Setting session {session_id} as busy for AI processing")
                manager.set_session_busy(session_id, True)
                
                # Broadcast to other tabs that this session is now busy
                await manager.broadcast_to_session({
                    "type": MessageType.TAB_SYNC.value,
                    "data": {"action": "session_busy", "busy": True},
                    "session_id": session_id
                }, session_id, sender_connection=connection_id)
            
            try:
                match msg.get("type"):
                    case MessageType.USER.value:
                        print(f"👤 Processing USER message for session: {session_id}")
                        
                        # Extract text and attached files
                        user_text = msg["data"]["text"]
                        attached_files = msg["data"].get("attachedFiles", [])
                        
                        # Broadcast user message to other tabs immediately
                        await manager.broadcast_to_session({
                            "type": "user_message_sync",
                            "data": {
                                "text": user_text,
                                "attachedFiles": attached_files,
                                "timestamp": time.time(),
                                "from_connection": connection_id
                            }
                        }, session_id, sender_connection=connection_id)
                        
                        async for response in agent.send_feedback(
                            session_id=session_id,
                            feedback=user_text,
                            attached_files=attached_files,
                        ):
                            print(f"📤 Sending response to session {session_id}: {response}")
                            success = await manager.send_message(response, session_id)
                            if not success:
                                print(f"❌ Failed to send message to session {session_id}")
                                break
                    
                    case MessageType.INIT.value:
                        print(f"🚀 Processing INIT message for session: {session_id}")
                        exists = await agent.init(session_id=session_id)
                        data = agent.session_data[session_id]
                        data["exists"] = exists
                        data["connection_count"] = manager.get_session_connection_count(session_id)
                        
                        # Add chat history to the response for existing sessions
                        if exists:
                            chat_history = agent.session_manager.get_chat_history(session_id)
                            data["chat_history"] = chat_history
                            print(f"📖 Loaded {len(chat_history)} messages from session history")
                        else:
                            data["chat_history"] = []
                        
                        response = Message.new(
                            MessageType.INIT,
                            session_id=session_id,
                            data=data,
                        ).to_dict()
                        
                        print(f"📤 Sending INIT response to session {session_id}: {response}")
                        await manager.send_message(response, session_id)
                        
                        # Notify other tabs about new connection
                        await manager.broadcast_to_session({
                            "type": "session_connection_update",
                            "connection_count": manager.get_session_connection_count(session_id),
                            "message": f"New tab connected to session {session_id}"
                        }, session_id, sender_connection=connection_id)
                    
                    case MessageType.LOAD_CODE.value:
                        print(f"📁 Processing LOAD_CODE message for session: {session_id}")
                        code_map = await agent.load_code(session_id=session_id)
                        response = Message.new(MessageType.LOAD_CODE, code_map).to_dict()
                        await manager.send_message(response, session_id)
                        
                        # Broadcast code load to other tabs
                        await manager.broadcast_to_session({
                            "type": "code_loaded_sync",
                            "data": code_map,
                            "from_connection": connection_id
                        }, session_id, sender_connection=connection_id)
                    
                    case MessageType.SAVE_FILES.value:
                        print(f"💾 Processing SAVE_FILES message for session: {session_id}")
                        files = msg["data"]["files"]
                        print(f"💾 Saving {len(files)} files for session: {session_id}")
                        
                        # Broadcast file save to other tabs immediately
                        await manager.broadcast_to_session({
                            "type": "files_saving_sync",
                            "data": {
                                "files": list(files.keys()),
                                "count": len(files),
                                "from_connection": connection_id
                            }
                        }, session_id, sender_connection=connection_id)
                        
                        # Save files to Docker container
                        result = await agent.edit_code(session_id=session_id, code_map=files)
                        
                        response = Message.new(MessageType.SAVE_FILES, {
                            "status": "success",
                            "message": f"Files saved successfully to session {session_id}",
                            "session_id": session_id
                        }).to_dict()
                        
                        print(f"📤 Sending SAVE_FILES response to session {session_id}: {response}")
                        await manager.send_message(response, session_id)
                        
                        # Broadcast successful save to other tabs
                        await manager.broadcast_to_session({
                            "type": "files_saved_sync",
                            "data": {
                                "files": list(files.keys()),
                                "count": len(files),
                                "status": "success",
                                "from_connection": connection_id
                            }
                        }, session_id, sender_connection=connection_id)
                    
                    case _:
                        print(f"❓ Unknown message type for session {session_id}: {msg.get('type')}")
                        await manager.send_message({"type": "unknown", "message": "Unknown message type"}, session_id)
            
            finally:
                # Always unlock session when done
                if msg.get("type") == MessageType.USER.value:
                    print(f"🔓 Unlocking session: {session_id}")
                    manager.set_session_busy(session_id, False)
                    
                    # Broadcast to other tabs that session is no longer busy
                    await manager.broadcast_to_session({
                        "type": "session_busy",
                        "busy": False,
                        "message": "Session is now available"
                    }, session_id, sender_connection=connection_id)
                    
    except WebSocketDisconnect:
        print(f"🔌 WebSocket disconnected for session: {session_id}, connection: {connection_id}")
        manager.disconnect(session_id, connection_id)
        
        # Notify other tabs about disconnection
        await manager.broadcast_to_session({
            "type": "session_connection_update",
            "connection_count": manager.get_session_connection_count(session_id),
            "message": f"Tab disconnected from session {session_id}"
        }, session_id)
        
    except Exception as e:
        print(f"❌ WebSocket error for session {session_id}, connection {connection_id}: {e}")
        import traceback
        traceback.print_exc()
        manager.disconnect(session_id, connection_id)
        manager.set_session_busy(session_id, False)


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.get("/")
async def root():
    return {"message": "ADP0 Docker Server is running"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
