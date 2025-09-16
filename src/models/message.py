"""
Message models and types for the application.
"""
import time
import uuid
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Any, Optional


class MessageType(Enum):
    """Enumeration of message types supported by the application."""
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
    CHAT_MODE = "chat_mode"
    CHAT_RESPONSE = "chat_response"
    TASK_STATUS = "task_status"
    TASK_QUEUED = "task_queued"
    TASK_STARTED = "task_started"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    FILE_PROCESSED = "file_processed"
    ERROR = "error"


@dataclass
class Message:
    """Message data class for WebSocket communication."""
    id: str
    timestamp: int
    type: MessageType
    data: Dict[str, Any]
    session_id: str

    @classmethod
    def new(
        cls,
        type: MessageType,
        data: Dict[str, Any],
        id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> "Message":
        """Create a new message instance."""
        return cls(
            type=type,
            data=data,
            id=id or str(uuid.uuid4()),
            timestamp=time.time_ns() // 1_000_000,
            session_id=session_id or str(uuid.uuid4()),
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "type": self.type.value,
            "data": self.data,
            "timestamp": self.timestamp,
            "session_id": self.session_id,
        }
