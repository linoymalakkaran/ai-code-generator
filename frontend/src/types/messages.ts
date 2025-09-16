export enum MessageType {
  INIT = "init",
  LOAD_CODE = "load_code",
  SAVE_FILES = "save_files",
  ERROR = "error",
  PING = "ping",
  AGENT_FINAL = "agent_final",
  AGENT_PARTIAL = "agent_partial",
  USER = "user",
  UPDATE_IN_PROGRESS = "update_in_progress",
  UPDATE_FILE = "update_file",
  UPDATE_COMPLETED = "update_completed",
  TAB_SYNC = "tab_sync",
  CHAT_MODE = "chat_mode",
  CHAT_RESPONSE = "chat_response",
  TASK_STATUS = "task_status",
  TASK_QUEUED = "task_queued",
  TASK_STARTED = "task_started",
  TASK_COMPLETED = "task_completed",
  TASK_FAILED = "task_failed",
  FILE_PROCESSED = "file_processed",
}

export enum Sender {
  ASSISTANT = "assistant",
  USER = "user",
}

export interface AttachedFile {
  name: string;
  type: string;
  size: number;
  data: string; // base64 encoded file data
}

export interface Message {
  type: MessageType;
  data: Record<string, any> & {
    attachedFiles?: AttachedFile[];
  };
  id?: string;
  timestamp?: number;
  session_id?: string;
}

export const createMessage = (
  type: MessageType,
  data: Record<string, any> = {},
  id?: string,
  timestamp?: number,
  session_id?: string
): Message => ({
  type,
  data,
  id,
  timestamp: timestamp || Date.now(),
  session_id,
});
