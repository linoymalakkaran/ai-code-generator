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

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from baml_client.sync_client import BamlSyncClient, b
from baml_client.types import Message as ConvoMessage

from tools import create_app_environment, edit_code, load_code, create_file_from_plan


class MessageType(Enum):
    INIT = "init"
    USER = "user"
    AGENT_PARTIAL = "agent_partial"
    AGENT_FINAL = "agent_final"
    LOAD_CODE = "load_code"
    EDIT_CODE = "edit_code"
    UPDATE_IN_PROGRESS = "update_in_progress"
    UPDATE_FILE = "update_file"
    UPDATE_COMPLETED = "update_completed"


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

    async def init(self, session_id: str) -> bool:
        print(f"🚀 Agent.init called for session: {session_id}")
        exists = await self.create_app_environment(session_id)
        print(f"✅ Agent.init completed for session: {session_id}, exists: {exists}")
        return exists

    async def create_app_environment(self, session_id: str):
        print(f"🐳 Creating app environment for session: {session_id}")
        if session_id not in self.session_data:
            print(f"🔧 Session {session_id} not in data, creating new environment...")
            self.session_data[session_id] = create_app_environment()
            print(f"✅ Environment created for session: {session_id}")
            return False

        print(f"♻️ Session {session_id} already exists")
        return True

    async def load_code(self, *, session_id: str):
        sandbox_id = self.session_data[session_id]["sandbox_id"]
        return load_code(sandbox_id)

    async def edit_code(self, *, session_id: str, code_map: dict):
        sandbox_id = self.session_data[session_id]["sandbox_id"]
        return edit_code(sandbox_id, code_map)

    async def add_to_history(self, user_feedback: str, agent_plan: str):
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

    def get_history(self):
        return [
            ConvoMessage(role=msg["role"], content=msg["content"])
            for msg in self.history
        ]

    async def send_feedback(self, *, session_id: str, feedback: str):
        yield Message.new(MessageType.UPDATE_IN_PROGRESS, {}).to_dict()

        code_map, package_json = await self.load_code(session_id=session_id)

        code_files = []
        for path, content in code_map.items():
            code_files.append({"path": path, "content": str(content)})

        history = self.get_history()
        stream = self.model_client.stream.EditCode(
            history, feedback, code_files, package_json
        )
        sent_plan = False

        new_code_map = {}
        plan_msg_id = str(uuid.uuid4())
        file_msg_id = str(uuid.uuid4())

        for partial in stream:
            if partial.plan.state != "Complete" and not sent_plan:
                yield Message.new(
                    MessageType.AGENT_PARTIAL,
                    {"text": partial.plan.value},
                    id=plan_msg_id,
                    session_id=session_id,
                ).to_dict()

            if partial.plan.state == "Complete" and not sent_plan:
                yield Message.new(
                    MessageType.AGENT_FINAL,
                    {"text": partial.plan.value},
                    id=plan_msg_id,
                    session_id=session_id,
                ).to_dict()

                await self.add_to_history(feedback, partial.plan.value)

                sent_plan = True

            for file in partial.files:
                if file.path not in new_code_map:
                    yield Message.new(
                        MessageType.UPDATE_FILE,
                        {"text": f"Working on {file.path}"},
                        id=file_msg_id,
                        session_id=session_id,
                    ).to_dict()

                    new_code_map[file.path] = file.content

        await self.edit_code(session_id=session_id, code_map=new_code_map)

        yield Message.new(
            MessageType.UPDATE_COMPLETED, {}, session_id=session_id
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
        self.active_connections: Dict[str, WebSocket] = {}
        self.session_locks: Dict[str, bool] = {}

    async def connect(self, websocket: WebSocket, session_id: str):
        # Close any existing connection for this session
        if session_id in self.active_connections:
            try:
                await self.active_connections[session_id].close()
            except:
                pass
            
        await websocket.accept()
        self.active_connections[session_id] = websocket
        self.session_locks[session_id] = False
        print(f"✅ WebSocket connected for session: {session_id}")

    def disconnect(self, session_id: str):
        if session_id in self.active_connections:
            del self.active_connections[session_id]
        if session_id in self.session_locks:
            del self.session_locks[session_id]
        print(f"❌ WebSocket disconnected for session: {session_id}")

    async def send_message(self, message: dict, session_id: str):
        websocket = self.active_connections.get(session_id)
        if websocket:
            try:
                await websocket.send_text(json.dumps(message))
                return True
            except Exception as e:
                print(f"Error sending message to {session_id}: {e}")
                self.disconnect(session_id)
                return False
        return False

    def is_session_busy(self, session_id: str) -> bool:
        return self.session_locks.get(session_id, False)
    
    def set_session_busy(self, session_id: str, busy: bool):
        self.session_locks[session_id] = busy

manager = ConnectionManager()


@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    print(f"🔌 WebSocket connection request for session: {session_id}")
    print(f"🔌 WebSocket URL: {websocket.url}")
    print(f"🔌 Headers: {dict(websocket.headers)}")
    
    await manager.connect(websocket, session_id)
    print(f"✅ WebSocket connected successfully for session: {session_id}")
    
    try:
        while True:
            print(f"📡 Waiting for message from session: {session_id}")
            data = await websocket.receive_text()
            print(f"📥 Received raw data for session {session_id}: {data}")
            msg = json.loads(data)
            print(f"📥 Parsed message for session {session_id}: {msg}")
            
            # Check if session is busy processing another request
            if manager.is_session_busy(session_id) and msg.get("type") != MessageType.INIT.value:
                print(f"⏳ Session {session_id} is busy, sending error response")
                await manager.send_message({
                    "type": "error",
                    "message": "Session is busy processing another request. Please wait."
                }, session_id)
                continue
            
            # Set session as busy for processing requests
            if msg.get("type") == MessageType.USER.value:
                print(f"🔒 Setting session {session_id} as busy")
                manager.set_session_busy(session_id, True)
            
            try:
                match msg.get("type"):
                    case MessageType.USER.value:
                        print(f"👤 Processing USER message for session: {session_id}")
                        async for response in agent.send_feedback(
                            session_id=session_id,
                            feedback=msg["data"]["text"],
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
                        
                        response = Message.new(
                            MessageType.INIT,
                            session_id=session_id,
                            data=data,
                        ).to_dict()
                        
                        print(f"📤 Sending INIT response to session {session_id}: {response}")
                        await manager.send_message(response, session_id)
                    
                    case MessageType.LOAD_CODE.value:
                        print(f"📁 Processing LOAD_CODE message for session: {session_id}")
                        code_map = await agent.load_code(session_id=session_id)
                        response = Message.new(MessageType.LOAD_CODE, code_map).to_dict()
                        await manager.send_message(response, session_id)
                    
                    case _:
                        print(f"❓ Unknown message type for session {session_id}: {msg.get('type')}")
                        await manager.send_message({"type": "unknown", "message": "Unknown message type"}, session_id)
            
            finally:
                # Always unlock session when done
                print(f"🔓 Unlocking session: {session_id}")
                manager.set_session_busy(session_id, False)
                    
    except WebSocketDisconnect:
        print(f"🔌 WebSocket disconnected for session: {session_id}")
        manager.disconnect(session_id)
    except Exception as e:
        print(f"❌ WebSocket error for session {session_id}: {e}")
        import traceback
        traceback.print_exc()
        manager.disconnect(session_id)
        manager.set_session_busy(session_id, False)


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.get("/")
async def root():
    return {"message": "Lovable Clone Docker Server is running"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
