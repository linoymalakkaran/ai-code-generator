import { useState, useCallback, useRef, useEffect } from "react";
import { useMessageBus } from "./useMessageBus";
import { MessageType } from "../types/messages";
import type { Message } from "../types/messages";

interface ChatState {
  isProcessing: boolean;
  queuePosition?: number;
  estimatedWaitTime?: number;
  activeTasks: string[];
  lastTaskId?: string;
}

interface TaskStatus {
  taskId: string;
  status: 'queued' | 'started' | 'processing' | 'completed' | 'failed' | 'cancelled';
  queuePosition?: number;
  estimatedWaitTime?: number;
  progress?: number;
  error?: string;
  timestamp: number;
}

interface UseConcurrentChatConfig {
  wsUrl: string;
  token: string;
  sessionId: string;
  onMessage?: (message: Message) => void;
  onTaskUpdate?: (taskStatus: TaskStatus) => void;
  onError?: (error: string) => void;
}

interface UseConcurrentChatReturn {
  chatState: ChatState;
  sendMessage: (text: string, attachedFiles?: any[]) => Promise<string | null>;
  sendChatMessage: (text: string, attachedFiles?: any[]) => Promise<string | null>;
  cancelTask: (taskId: string) => Promise<boolean>;
  getTaskStatus: (taskId: string) => Promise<TaskStatus | null>;
  getQueueStatus: () => Promise<any>;
  isConnected: boolean;
  isConnecting: boolean;
  error: string | null;
}

export const useConcurrentChat = ({
  wsUrl,
  token,
  sessionId,
  onMessage,
  onTaskUpdate,
  onError,
}: UseConcurrentChatConfig): UseConcurrentChatReturn => {
  const [chatState, setChatState] = useState<ChatState>({
    isProcessing: false,
    activeTasks: [],
  });

  const taskStatuses = useRef<Map<string, TaskStatus>>(new Map());

  // Message handlers for async responses
  const messageHandlersConfig = {
    [MessageType.TASK_QUEUED]: (message: Message) => {
      const { taskId, queuePosition, estimatedWaitTime } = message.data;
      
      const taskStatus: TaskStatus = {
        taskId,
        status: 'queued',
        queuePosition,
        estimatedWaitTime,
        timestamp: Date.now(),
      };
      
      taskStatuses.current.set(taskId, taskStatus);
      
      setChatState(prev => ({
        ...prev,
        isProcessing: true,
        queuePosition,
        estimatedWaitTime,
        activeTasks: [...prev.activeTasks, taskId],
        lastTaskId: taskId,
      }));

      onTaskUpdate?.(taskStatus);
      console.log(`📋 Task ${taskId} queued at position ${queuePosition}`);
    },

    [MessageType.TASK_STARTED]: (message: Message) => {
      const { taskId } = message.data;
      
      const taskStatus: TaskStatus = {
        taskId,
        status: 'started',
        timestamp: Date.now(),
      };
      
      taskStatuses.current.set(taskId, taskStatus);
      
      setChatState(prev => ({
        ...prev,
        queuePosition: undefined,
        estimatedWaitTime: undefined,
      }));

      onTaskUpdate?.(taskStatus);
      console.log(`🚀 Task ${taskId} started processing`);
    },

    [MessageType.TASK_COMPLETED]: (message: Message) => {
      const { taskId, processingTime } = message.data;
      
      const taskStatus: TaskStatus = {
        taskId,
        status: 'completed',
        timestamp: Date.now(),
      };
      
      taskStatuses.current.set(taskId, taskStatus);
      
      setChatState(prev => ({
        ...prev,
        activeTasks: prev.activeTasks.filter(id => id !== taskId),
        isProcessing: prev.activeTasks.length > 1, // Still processing if other tasks active
        queuePosition: undefined,
        estimatedWaitTime: undefined,
      }));

      onTaskUpdate?.(taskStatus);
      console.log(`✅ Task ${taskId} completed in ${processingTime}s`);
    },

    [MessageType.TASK_FAILED]: (message: Message) => {
      const { taskId, error } = message.data;
      
      const taskStatus: TaskStatus = {
        taskId,
        status: 'failed',
        error,
        timestamp: Date.now(),
      };
      
      taskStatuses.current.set(taskId, taskStatus);
      
      setChatState(prev => ({
        ...prev,
        activeTasks: prev.activeTasks.filter(id => id !== taskId),
        isProcessing: prev.activeTasks.length > 1,
        queuePosition: undefined,
        estimatedWaitTime: undefined,
      }));

      onTaskUpdate?.(taskStatus);
      onError?.(error || 'Task failed');
      console.error(`❌ Task ${taskId} failed:`, error);
    },

    [MessageType.AGENT_PARTIAL]: (message: Message) => {
      const { taskId } = message.data;
      
      if (taskId && taskStatuses.current.has(taskId)) {
        const taskStatus: TaskStatus = {
          taskId,
          status: 'processing',
          timestamp: Date.now(),
        };
        
        taskStatuses.current.set(taskId, taskStatus);
        onTaskUpdate?.(taskStatus);
      }

      onMessage?.(message);
    },

    [MessageType.AGENT_FINAL]: (message: Message) => {
      const { taskId } = message.data;
      
      if (taskId && taskStatuses.current.has(taskId)) {
        const taskStatus: TaskStatus = {
          taskId,
          status: 'processing',
          progress: 100,
          timestamp: Date.now(),
        };
        
        taskStatuses.current.set(taskId, taskStatus);
        onTaskUpdate?.(taskStatus);
      }

      onMessage?.(message);
    },

    [MessageType.CHAT_RESPONSE]: (message: Message) => {
      const { taskId } = message.data;
      
      if (taskId && taskStatuses.current.has(taskId)) {
        const taskStatus: TaskStatus = {
          taskId,
          status: 'processing',
          timestamp: Date.now(),
        };
        
        taskStatuses.current.set(taskId, taskStatus);
        onTaskUpdate?.(taskStatus);
      }

      onMessage?.(message);
    },

    [MessageType.UPDATE_IN_PROGRESS]: (message: Message) => {
      onMessage?.(message);
    },

    [MessageType.UPDATE_FILE]: (message: Message) => {
      onMessage?.(message);
    },

    [MessageType.UPDATE_COMPLETED]: (message: Message) => {
      onMessage?.(message);
    },

    [MessageType.ERROR]: (message: Message) => {
      const { error, message: errorMessage } = message.data;
      const errorText = error || errorMessage || 'Unknown error';
      onError?.(errorText);
      console.error('❌ Chat error:', errorText);
    },
  };

  const { isConnected, isConnecting, error, send } = useMessageBus({
    wsUrl,
    token,
    sessionId,
    handlers: messageHandlersConfig,
    onError: (errorMsg) => {
      onError?.(errorMsg);
    },
  });

  const sendMessage = useCallback(async (
    text: string,
    attachedFiles?: any[]
  ): Promise<string | null> => {
    if (!isConnected) {
      onError?.('Not connected to server');
      return null;
    }

    if (chatState.isProcessing && chatState.activeTasks.length >= 5) {
      onError?.('Too many active tasks. Please wait for some to complete.');
      return null;
    }

    try {
      const taskId = `task_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
      
      // Send user message
      send(MessageType.USER, {
        text,
        attachedFiles: attachedFiles || [],
        taskId,
        requestType: 'async',
      });

      console.log(`📤 Sent user message with task ID: ${taskId}`);
      return taskId;
    } catch (error) {
      console.error('Failed to send message:', error);
      onError?.('Failed to send message');
      return null;
    }
  }, [isConnected, send, chatState.isProcessing, chatState.activeTasks.length, onError]);

  const sendChatMessage = useCallback(async (
    text: string,
    attachedFiles?: any[]
  ): Promise<string | null> => {
    if (!isConnected) {
      onError?.('Not connected to server');
      return null;
    }

    if (chatState.isProcessing && chatState.activeTasks.length >= 5) {
      onError?.('Too many active tasks. Please wait for some to complete.');
      return null;
    }

    try {
      const taskId = `task_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
      
      // Send chat message
      send(MessageType.CHAT_MODE, {
        text,
        attachedFiles: attachedFiles || [],
        taskId,
        requestType: 'async',
      });

      console.log(`📤 Sent chat message with task ID: ${taskId}`);
      return taskId;
    } catch (error) {
      console.error('Failed to send chat message:', error);
      onError?.('Failed to send chat message');
      return null;
    }
  }, [isConnected, send, chatState.isProcessing, chatState.activeTasks.length, onError]);

  const cancelTask = useCallback(async (taskId: string): Promise<boolean> => {
    if (!isConnected) {
      onError?.('Not connected to server');
      return false;
    }

    try {
      send(MessageType.TASK_STATUS, { taskId, action: 'cancel' });
      
      // Update local state
      const taskStatus: TaskStatus = {
        taskId,
        status: 'cancelled',
        timestamp: Date.now(),
      };
      
      taskStatuses.current.set(taskId, taskStatus);
      
      setChatState(prev => ({
        ...prev,
        activeTasks: prev.activeTasks.filter(id => id !== taskId),
        isProcessing: prev.activeTasks.length > 1,
      }));

      onTaskUpdate?.(taskStatus);
      console.log(`❌ Cancelled task: ${taskId}`);
      return true;
    } catch (error) {
      console.error('Failed to cancel task:', error);
      onError?.('Failed to cancel task');
      return false;
    }
  }, [isConnected, send, onError, onTaskUpdate]);

  const getTaskStatus = useCallback(async (taskId: string): Promise<TaskStatus | null> => {
    if (!isConnected) {
      return null;
    }

    try {
      send(MessageType.TASK_STATUS, { taskId });
      
      // Return cached status if available
      return taskStatuses.current.get(taskId) || null;
    } catch (error) {
      console.error('Failed to get task status:', error);
      return null;
    }
  }, [isConnected, send]);

  const getQueueStatus = useCallback(async (): Promise<any> => {
    if (!isConnected) {
      return null;
    }

    try {
      send(MessageType.TASK_STATUS, {});
      return {
        activeTasks: chatState.activeTasks,
        isProcessing: chatState.isProcessing,
        queuePosition: chatState.queuePosition,
        estimatedWaitTime: chatState.estimatedWaitTime,
      };
    } catch (error) {
      console.error('Failed to get queue status:', error);
      return null;
    }
  }, [isConnected, send, chatState]);

  // Cleanup completed tasks periodically
  useEffect(() => {
    const cleanup = setInterval(() => {
      const now = Date.now();
      const maxAge = 5 * 60 * 1000; // 5 minutes

      for (const [taskId, status] of taskStatuses.current.entries()) {
        if (now - status.timestamp > maxAge && 
            ['completed', 'failed', 'cancelled'].includes(status.status)) {
          taskStatuses.current.delete(taskId);
        }
      }
    }, 60000); // Cleanup every minute

    return () => clearInterval(cleanup);
  }, []);

  return {
    chatState,
    sendMessage,
    sendChatMessage,
    cancelTask,
    getTaskStatus,
    getQueueStatus,
    isConnected,
    isConnecting,
    error,
  };
};
