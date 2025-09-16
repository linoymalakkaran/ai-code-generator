import React, { useState, useCallback } from 'react';
import { useConcurrentChat } from '../../hooks/useConcurrentChat';
import { QueueStatus } from '../QueueStatus/QueueStatus';
import { MessageType } from '../../types/messages';
import type { Message } from '../../types/messages';
import './ConcurrentChat.scss';

interface ConcurrentChatProps {
  wsUrl: string;
  token: string;
  sessionId: string;
  userId: string;
  onMessage?: (message: Message) => void;
  onError?: (error: string) => void;
  className?: string;
}

interface ChatMessage {
  id: string;
  type: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: number;
  taskId?: string;
  attachedFiles?: any[];
}

export const ConcurrentChat: React.FC<ConcurrentChatProps> = ({
  wsUrl,
  token,
  sessionId,
  onMessage,
  onError,
  className = '',
}) => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputText, setInputText] = useState('');
  const [attachedFiles, setAttachedFiles] = useState<any[]>([]);
  const [isChatMode, setIsChatMode] = useState(false);
  const [showTaskDetails, setShowTaskDetails] = useState(false);

  const {
    chatState,
    sendMessage,
    sendChatMessage,
    cancelTask,
    isConnected,
    isConnecting,
    error,
  } = useConcurrentChat({
    wsUrl,
    token,
    sessionId,
    onMessage: handleMessage,
    onTaskUpdate: handleTaskUpdate,
    onError: handleError,
  });

  function handleMessage(message: Message) {
    console.log('ConcurrentChat received message:', message);
    
    // Add message to local state
    const chatMessage: ChatMessage = {
      id: `msg_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
      type: message.type === MessageType.USER ? 'user' : 'assistant',
      content: message.data.text || message.data.message || '',
      timestamp: message.timestamp || Date.now(),
      taskId: message.data.taskId,
      attachedFiles: message.data.attachedFiles,
    };

    setMessages(prev => [...prev, chatMessage]);
    onMessage?.(message);
  }

  function handleTaskUpdate(taskStatus: any) {
    console.log('ConcurrentChat task update:', taskStatus);
    
    // Update message with task status if it exists
    if (taskStatus.taskId) {
      setMessages(prev => prev.map(msg => 
        msg.taskId === taskStatus.taskId 
          ? { ...msg, taskStatus }
          : msg
      ));
    }
  }

  function handleError(error: string) {
    console.error('ConcurrentChat error:', error);
    
    // Add error message to chat
    const errorMessage: ChatMessage = {
      id: `error_${Date.now()}`,
      type: 'system',
      content: `Error: ${error}`,
      timestamp: Date.now(),
    };

    setMessages(prev => [...prev, errorMessage]);
    onError?.(error);
  }

  const handleSendMessage = useCallback(async () => {
    if (!inputText.trim() || !isConnected) {
      return;
    }

    const messageText = inputText.trim();
    setInputText('');

    // Add user message to chat immediately
    const userMessage: ChatMessage = {
      id: `user_${Date.now()}`,
      type: 'user',
      content: messageText,
      timestamp: Date.now(),
      attachedFiles: attachedFiles.length > 0 ? attachedFiles : undefined,
    };

    setMessages(prev => [...prev, userMessage]);
    setAttachedFiles([]);

    try {
      // Send message based on mode
      const taskId = isChatMode 
        ? await sendChatMessage(messageText, attachedFiles)
        : await sendMessage(messageText, attachedFiles);

      if (taskId) {
        // Update user message with task ID
        setMessages(prev => prev.map(msg => 
          msg.id === userMessage.id 
            ? { ...msg, taskId }
            : msg
        ));
      }
    } catch (error) {
      console.error('Failed to send message:', error);
      handleError('Failed to send message');
    }
  }, [inputText, attachedFiles, isConnected, isChatMode, sendMessage, sendChatMessage]);

  const handleKeyPress = useCallback((e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  }, [handleSendMessage]);

  const handleFileAttach = useCallback((files: FileList | null) => {
    if (!files) return;

    const fileArray = Array.from(files).map(file => ({
      name: file.name,
      type: file.type,
      size: file.size,
      file, // Keep reference to original file
    }));

    setAttachedFiles(prev => [...prev, ...fileArray]);
  }, []);

  const handleRemoveFile = useCallback((index: number) => {
    setAttachedFiles(prev => prev.filter((_, i) => i !== index));
  }, []);

  const handleCancelTask = useCallback(async (taskId: string) => {
    try {
      const success = await cancelTask(taskId);
      if (success) {
        console.log(`Task ${taskId} cancelled`);
      }
    } catch (error) {
      console.error('Failed to cancel task:', error);
      handleError('Failed to cancel task');
    }
  }, [cancelTask]);

  const clearMessages = useCallback(() => {
    setMessages([]);
  }, []);

  const formatTimestamp = (timestamp: number): string => {
    return new Date(timestamp).toLocaleTimeString();
  };

  return (
    <div className={`concurrent-chat ${className}`}>
      {/* Header */}
      <div className="concurrent-chat__header">
        <div className="concurrent-chat__title">
          Concurrent Chat
          {isConnected && (
            <span className="concurrent-chat__status connected">
              ● Connected
            </span>
          )}
          {isConnecting && (
            <span className="concurrent-chat__status connecting">
              ● Connecting...
            </span>
          )}
          {!isConnected && !isConnecting && (
            <span className="concurrent-chat__status disconnected">
              ● Disconnected
            </span>
          )}
        </div>
        
        <div className="concurrent-chat__controls">
          <button
            className={`concurrent-chat__mode-btn ${isChatMode ? 'active' : ''}`}
            onClick={() => setIsChatMode(!isChatMode)}
            title={isChatMode ? 'Switch to AI Mode' : 'Switch to Chat Mode'}
          >
            {isChatMode ? '🤖 AI Mode' : '💬 Chat Mode'}
          </button>
          
          <button
            className="concurrent-chat__details-btn"
            onClick={() => setShowTaskDetails(!showTaskDetails)}
            title="Toggle task details"
          >
            📊
          </button>
          
          <button
            className="concurrent-chat__clear-btn"
            onClick={clearMessages}
            title="Clear messages"
          >
            🗑️
          </button>
        </div>
      </div>

      {/* Queue Status */}
      {chatState.isProcessing && (
        <QueueStatus
          isProcessing={chatState.isProcessing}
          queuePosition={chatState.queuePosition}
          estimatedWaitTime={chatState.estimatedWaitTime}
          activeTasks={chatState.activeTasks}
          onCancelTask={handleCancelTask}
        />
      )}

      {/* Messages */}
      <div className="concurrent-chat__messages">
        {messages.map((message) => (
          <div key={message.id} className={`concurrent-chat__message concurrent-chat__message--${message.type}`}>
            <div className="concurrent-chat__message-header">
              <span className="concurrent-chat__message-type">
                {message.type === 'user' ? '👤 You' : 
                 message.type === 'assistant' ? '🤖 Assistant' : '⚙️ System'}
              </span>
              <span className="concurrent-chat__message-time">
                {formatTimestamp(message.timestamp)}
              </span>
              {message.taskId && (
                <span className="concurrent-chat__message-task">
                  Task: {message.taskId.slice(-8)}
                </span>
              )}
            </div>
            
            <div className="concurrent-chat__message-content">
              {message.content}
            </div>
            
            {message.attachedFiles && message.attachedFiles.length > 0 && (
              <div className="concurrent-chat__message-files">
                {message.attachedFiles.map((file, index) => (
                  <div key={index} className="concurrent-chat__file">
                    📎 {file.name} ({file.size} bytes)
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
        
        {messages.length === 0 && (
          <div className="concurrent-chat__empty">
            <div className="concurrent-chat__empty-icon">💬</div>
            <div className="concurrent-chat__empty-text">
              Start a conversation with the AI assistant
            </div>
            <div className="concurrent-chat__empty-hint">
              {isChatMode ? 'Chat mode: Casual conversation' : 'AI mode: Code assistance and development help'}
            </div>
          </div>
        )}
      </div>

      {/* Input Area */}
      <div className="concurrent-chat__input">
        {/* Attached Files */}
        {attachedFiles.length > 0 && (
          <div className="concurrent-chat__attached-files">
            {attachedFiles.map((file, index) => (
              <div key={index} className="concurrent-chat__attached-file">
                <span className="concurrent-chat__file-name">
                  📎 {file.name}
                </span>
                <button
                  className="concurrent-chat__file-remove"
                  onClick={() => handleRemoveFile(index)}
                  title="Remove file"
                >
                  ✕
                </button>
              </div>
            ))}
          </div>
        )}

        {/* Input Controls */}
        <div className="concurrent-chat__input-controls">
          <input
            type="file"
            id="file-input"
            multiple
            onChange={(e) => handleFileAttach(e.target.files)}
            style={{ display: 'none' }}
          />
          <label htmlFor="file-input" className="concurrent-chat__file-btn">
            📎
          </label>
          
          <textarea
            className="concurrent-chat__text-input"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder={isChatMode ? "Type your message..." : "Describe what you need help with..."}
            disabled={!isConnected}
            rows={3}
          />
          
          <button
            className="concurrent-chat__send-btn"
            onClick={handleSendMessage}
            disabled={!inputText.trim() || !isConnected || chatState.isProcessing}
            title="Send message"
          >
            {chatState.isProcessing ? '⏳' : '📤'}
          </button>
        </div>
      </div>

      {/* Task Details */}
      {showTaskDetails && (
        <div className="concurrent-chat__task-details">
          <div className="concurrent-chat__task-details-header">
            Task Details
          </div>
          <div className="concurrent-chat__task-details-content">
            <div className="concurrent-chat__task-info">
              <div>Active Tasks: {chatState.activeTasks.length}</div>
              <div>Queue Position: {chatState.queuePosition || 'N/A'}</div>
              <div>Estimated Wait: {chatState.estimatedWaitTime ? `${Math.round(chatState.estimatedWaitTime)}s` : 'N/A'}</div>
              <div>Processing: {chatState.isProcessing ? 'Yes' : 'No'}</div>
            </div>
          </div>
        </div>
      )}

      {/* Error Display */}
      {error && (
        <div className="concurrent-chat__error">
          <div className="concurrent-chat__error-icon">⚠️</div>
          <div className="concurrent-chat__error-text">{error}</div>
        </div>
      )}
    </div>
  );
};

export default ConcurrentChat;
