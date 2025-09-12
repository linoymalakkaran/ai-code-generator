import json
import time
import uuid
import logging
from dataclasses import dataclass
from enum import Enum

from baml_client.sync_client import BamlSyncClient, b
from baml_client.types import Message as ConvoMessage

from tools import create_app_environment, edit_code, load_code, create_file_from_plan, get_sandbox_url
from .services.multimodal_service import MultimodalService

logger = logging.getLogger(__name__)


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
    CHAT_MODE = "chat_mode"
    CHAT_RESPONSE = "chat_response"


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

        # Process attached files using multimodal service
        processed_feedback = feedback
        baml_function_params = {}
        
        if attached_files:
            try:
                # Process files with multimodal service
                processed_files = MultimodalService.process_attached_files(attached_files)
                
                # Add file descriptions to feedback
                file_description = MultimodalService.create_file_description(processed_files)
                if file_description:
                    processed_feedback += file_description
                
                # Get BAML function parameters
                baml_function_params = MultimodalService.get_baml_function_params(processed_files)
                
                logger.info(f"Processed {len(attached_files)} files: PDF={processed_files['has_pdf']}, Images={processed_files['has_images']}")
                
            except Exception as e:
                logger.error(f"Error processing attached files: {str(e)}")
                # Fallback to basic processing
                baml_function_params = {"attached_files": attached_files or []}

        history = self.get_history()
        
        # Choose appropriate BAML function based on file types
        try:
            if baml_function_params.get("pdf_object") and baml_function_params.get("has_multimodal"):
                # Use PDF-specific function
                stream = self.model_client.stream.EditCodeWithPdf(
                    history, processed_feedback, code_files, package_json, baml_function_params["pdf_object"]
                )
                logger.info("Using EditCodeWithPdf function")
            elif baml_function_params.get("image_object") and baml_function_params.get("has_multimodal"):
                # Use Image-specific function
                stream = self.model_client.stream.EditCodeWithImage(
                    history, processed_feedback, code_files, package_json, baml_function_params["image_object"]
                )
                logger.info("Using EditCodeWithImage function")
            else:
                # Use regular function
                stream = self.model_client.stream.EditCode(
                    history, processed_feedback, code_files, package_json, baml_function_params.get("attached_files", [])
                )
                logger.info("Using EditCode function")
                
        except Exception as e:
            logger.error(f"Error calling BAML function: {str(e)}")
            # Fallback to regular function
            stream = self.model_client.stream.EditCode(
                history, processed_feedback, code_files, package_json, attached_files or []
            )
            logger.info("Using fallback EditCode function")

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

    async def send_chat_message(self, *, session_id: str, message: str, attached_files: list = None):
        """Handle chat mode messages without code generation"""
        yield Message.new(MessageType.UPDATE_IN_PROGRESS, {}).to_dict()

        try:
            # Load current code for context
            code_map, package_json = await self.load_code(session_id=session_id)
            
            # Convert code_map to File[] format for BAML function
            code_files = []
            for path, content in code_map.items():
                code_files.append({"path": path, "content": str(content)})
            
            # Get conversation history
            history = self.get_history()
            
            # Process attached files if any
            processed_message = message
            if attached_files:
                try:
                    processed_files = MultimodalService.process_attached_files(attached_files)
                    file_description = MultimodalService.create_file_description(processed_files)
                    if file_description:
                        processed_message += file_description
                except Exception as e:
                    logger.error(f"Error processing attached files in chat mode: {str(e)}")

            # Use ChatAboutCode BAML function
            chat_response = self.model_client.ChatAboutCode(
                history, processed_message, code_files, package_json
            )
            
            # Add to history
            await self.add_to_history(message, chat_response)
            
            # Send response
            yield Message.new(
                MessageType.CHAT_RESPONSE,
                {"text": chat_response},
                session_id=session_id,
            ).to_dict()

        except Exception as e:
            logger.error(f"Error in chat mode: {str(e)}")
            yield Message.new(
                MessageType.CHAT_RESPONSE,
                {"text": f"I encountered an error: {str(e)}. Please try again."},
                session_id=session_id,
            ).to_dict()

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
        
        case MessageType.CHAT_MODE.value:
            session_id = msg["data"]["session_id"]
            attached_files = msg["data"].get("attached_files", [])

            return agent.send_chat_message(
                session_id=session_id,
                message=msg["data"]["text"],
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
