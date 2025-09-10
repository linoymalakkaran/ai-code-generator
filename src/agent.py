import json
import time
import uuid
from dataclasses import dataclass
from enum import Enum

from baml_client.sync_client import BamlSyncClient, b
from baml_client.types import Message as ConvoMessage

from tools import create_app_environment, edit_code, load_code, create_file_from_plan, get_sandbox_url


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
        exists = await self.create_app_environment(session_id)
        return exists

    async def create_app_environment(self, session_id: str):
        if session_id not in self.session_data:
            result = create_app_environment(session_id)
            self.session_data[session_id] = result
            return False

        return True

    async def load_code(self, *, session_id: str):
        code_map, package_json = load_code(session_id)
        return {
            "files": code_map,
            "package_json": package_json
        }

    async def edit_code(self, *, session_id: str, code_map: dict):
        return edit_code(session_id, code_map)

    async def add_to_history(self, user_feedback: str, agent_plan: str):
        self.history.append(
            {
                "role": "user",
                "content": user_feedback,
            }
        )

        self.history.append(
            {
                "role": "model",
                "content": agent_plan,
            }
        )

    def get_history(self):
        return [
            ConvoMessage(role=msg["role"], content=msg["content"])
            for msg in self.history
        ]

    async def send_feedback(self, *, session_id: str, feedback: str, attached_files: list = None):
        yield Message.new(MessageType.UPDATE_IN_PROGRESS, {}).to_dict()

        code_map, package_json = await self.load_code(session_id=session_id)

        code_files = []
        for path, content in code_map.items():
            code_files.append({"path": path, "content": str(content)})

        # Process attached files if provided
        processed_feedback = feedback
        baml_attached_files = []
        if attached_files:
            file_descriptions = []
            for file_info in attached_files:
                file_name = file_info.get("name", "unknown")
                file_type = file_info.get("type", "unknown")
                file_size = file_info.get("size", 0)
                file_data = file_info.get("data", "")
                
                # Add to BAML attached files
                baml_attached_files.append({
                    "name": file_name,
                    "type": file_type,
                    "size": file_size,
                    "data": file_data
                })
                
                if file_type.startswith("image/"):
                    file_descriptions.append(f"Image file: {file_name} ({file_type})")
                else:
                    file_descriptions.append(f"File: {file_name} ({file_type}, {file_size} bytes)")
            
            if file_descriptions:
                processed_feedback += "\n\nAttached files:\n" + "\n".join(file_descriptions)
                processed_feedback += "\nPlease consider these files when implementing the requested changes."

        history = self.get_history()
        stream = self.model_client.stream.EditCode(
            history, processed_feedback, code_files, package_json, baml_attached_files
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


async def _load_agent():
    agent = Agent()
    print("Loaded agent")
    return agent


# This was originally a Beam handler function
# Now converted to a standard async function for local Docker usage
async def process_message(msg_json: str):
    """Process incoming messages without Beam infrastructure"""
    agent = await _load_agent()
    msg = json.loads(msg_json)

    match msg.get("type"):
        case MessageType.USER.value:
            session_id = msg["data"]["session_id"]
            attached_files = msg["data"].get("attached_files", [])

            return agent.send_feedback(
                session_id=session_id,
                feedback=msg["data"]["text"],
                attached_files=attached_files,
            )
        case MessageType.INIT.value:
            session_id = msg["data"]["session_id"]
            exists = await agent.init(session_id=session_id)

            data = agent.session_data[session_id]
            data["exists"] = exists
            
            # Add container URL if available
            if "container_info" in data:
                data["container_url"] = data["container_info"].get("url", "")

            return Message.new(
                MessageType.INIT,
                session_id=session_id,
                data=data,
            ).to_dict()

        case MessageType.LOAD_CODE.value:
            session_id = msg["data"]["session_id"]

            code_map = await agent.load_code(
                session_id=session_id,
            )

            return Message.new(MessageType.LOAD_CODE, code_map).to_dict()
        
        case MessageType.SAVE_FILES.value:
            session_id = msg["data"]["session_id"]
            files = msg["data"]["files"]
            
            # Save files to Docker container
            result = edit_code(session_id, files)
            
            return Message.new(MessageType.SAVE_FILES, {
                "status": result.get("status", "success"),
                "message": result.get("message", "Files saved successfully"),
                "session_id": session_id
            }).to_dict()
            
        case _:
            return {}
