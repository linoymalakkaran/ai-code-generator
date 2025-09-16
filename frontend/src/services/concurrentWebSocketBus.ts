import { MessageBus } from "./messageBus";
import type { Message } from "../types/messages";
import { MessageType, createMessage } from "../types/messages";

export interface ConcurrentWebSocketBusConfig {
  url: string;
  token: string;
  messageBus: MessageBus;
  sessionId?: string;
  userId?: string;
}

export class ConcurrentWebSocketBus {
  private ws: WebSocket | null = null;
  private config: ConcurrentWebSocketBusConfig;
  private isReady = false;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;
  private connectionPromise: Promise<WebSocket> | null = null;
  private heartbeatInterval: NodeJS.Timeout | null = null;
  private lastHeartbeat = 0;

  constructor(config: ConcurrentWebSocketBusConfig) {
    this.config = config;
  }

  private websocketUrl(): string {
    const sessionId = this.config.sessionId || 'default';
    const baseUrl = `${this.config.url}/${sessionId}`;
    
    console.log('🔗 Concurrent WebSocket base URL:', baseUrl);
    console.log('🔗 Session ID:', sessionId);
    console.log('🔗 User ID:', this.config.userId);
    console.log('🔗 Token provided:', !!this.config.token);
    
    if (this.config.token && this.config.token.trim() !== '') {
      const params = new URLSearchParams({
        token: this.config.token,
        ...(this.config.userId && { user_id: this.config.userId }),
      });
      
      const finalUrl = `${baseUrl}?${params.toString()}`;
      console.log('🔗 Final Concurrent WebSocket URL:', finalUrl);
      return finalUrl;
    }
    
    throw new Error('Authentication token is required for websocket connection');
  }

  public async connect(): Promise<WebSocket> {
    if (this.connectionPromise) {
      return this.connectionPromise;
    }
    
    if (this.isReady && this.ws?.readyState === WebSocket.OPEN) {
      return this.ws;
    }

    this.connectionPromise = this.createConnection();
    
    try {
      const ws = await this.connectionPromise;
      return ws;
    } finally {
      this.connectionPromise = null;
    }
  }

  private async createConnection(): Promise<WebSocket> {
    return new Promise((resolve, reject) => {
      try {
        const wsUrl = this.websocketUrl();
        console.log("🔌 Connecting to concurrent WebSocket:", wsUrl);
        
        this.ws = new WebSocket(wsUrl);

        const timeout = setTimeout(() => {
          if (this.ws?.readyState !== WebSocket.OPEN) {
            this.ws?.close();
            reject(new Error("Connection timeout"));
          }
        }, 10000);

        this.ws.onopen = () => {
          clearTimeout(timeout);
          this.isReady = true;
          this.reconnectAttempts = 0;
          this.lastHeartbeat = Date.now();
          console.log("✅ Concurrent WebSocket connected");
          
          this.config.messageBus.setConnected(true);
          this.startHeartbeat();
          
          // Send initial connection message with user context
          const initData = {
            ...(this.config.sessionId && { session_id: this.config.sessionId }),
            ...(this.config.userId && { user_id: this.config.userId }),
          };
          
          console.log("📤 Sending INIT message with context:", initData);
          this.sendMessage(createMessage(MessageType.INIT, initData));
          
          resolve(this.ws!);
        };

        this.ws.onmessage = (event: MessageEvent) => {
          try {
            const rawMessage = JSON.parse(event.data);
            console.log("📨 Received concurrent message:", rawMessage);

            // Handle sync messages from other users first
            this.handleSyncMessages(rawMessage);

            const message = this.convertRawMessage(rawMessage);
            if (message) {
              this.config.messageBus.emit(message);
            }
          } catch (error) {
            console.error("❌ Failed to parse concurrent WebSocket message:", error);
            this.config.messageBus.sendError("Failed to parse message", {
              rawData: event.data,
              error: error instanceof Error ? error.message : "Unknown error",
            });
          }
        };

        this.ws.onerror = (error) => {
          clearTimeout(timeout);
          console.error("❌ Concurrent WebSocket error:", error);
          
          const errorMessage = error instanceof Error ? error.message : "WebSocket connection error";
          this.config.messageBus.sendError(errorMessage, {
            originalError: error,
          });
          
          reject(error);
        };

        this.ws.onclose = (event) => {
          clearTimeout(timeout);
          this.isReady = false;
          this.config.messageBus.setConnected(false);
          this.stopHeartbeat();
          
          console.log(`🔌 Concurrent WebSocket closed: ${event.code} - ${event.reason}`);
          
          // Auto-reconnect if not intentionally closed
          if (event.code !== 1000 && this.reconnectAttempts < this.maxReconnectAttempts) {
            this.scheduleReconnect();
          }
        };

      } catch (error) {
        reject(error);
      }
    });
  }

  private handleSyncMessages(rawMessage: any): void {
    // Handle sync messages from other users
    switch (rawMessage.type) {
      case 'user_message_sync':
        console.log('👤 Syncing user message from another user:', rawMessage.data.text);
        this.config.messageBus.emit(createMessage(MessageType.USER, rawMessage.data));
        break;
        
      case 'chat_message_sync':
        console.log('💬 Syncing chat message from another user:', rawMessage.data.text);
        this.config.messageBus.emit(createMessage(MessageType.CHAT_MODE, rawMessage.data));
        break;
        
      case 'files_saving_sync':
        console.log('💾 Syncing file save from another user:', rawMessage.data);
        this.config.messageBus.emit(createMessage(MessageType.AGENT_PARTIAL, {
          text: `Another user is saving ${rawMessage.data.count} files...`,
          source: 'system'
        }));
        break;
        
      case 'files_saved_sync':
        console.log('✅ Syncing file save completion from another user:', rawMessage.data);
        this.config.messageBus.emit(createMessage(MessageType.AGENT_PARTIAL, {
          text: `Another user saved ${rawMessage.data.count} files successfully`,
          source: 'system'
        }));
        break;
        
      case 'code_loaded_sync':
        console.log('📁 Syncing code load from another user');
        this.config.messageBus.emit(createMessage(MessageType.LOAD_CODE, rawMessage.data));
        break;
        
      case 'user_disconnected':
        console.log('👋 User disconnected:', rawMessage.data.user_id);
        this.config.messageBus.emit(createMessage(MessageType.AGENT_PARTIAL, {
          text: `User ${rawMessage.data.user_id} disconnected`,
          source: 'system'
        }));
        break;
        
      case 'session_connection_update':
        console.log('🔗 Session connection update:', rawMessage);
        this.config.messageBus.emit(createMessage(MessageType.AGENT_PARTIAL, {
          text: `${rawMessage.connection_count} connection(s), ${rawMessage.user_count} user(s) in this session`,
          source: 'system'
        }));
        break;

      // Handle async task messages
      case 'task_queued':
        console.log('📋 Task queued:', rawMessage.data);
        this.config.messageBus.emit(createMessage(MessageType.TASK_QUEUED, rawMessage.data));
        break;

      case 'task_started':
        console.log('🚀 Task started:', rawMessage.data);
        this.config.messageBus.emit(createMessage(MessageType.TASK_STARTED, rawMessage.data));
        break;

      case 'task_completed':
        console.log('✅ Task completed:', rawMessage.data);
        this.config.messageBus.emit(createMessage(MessageType.TASK_COMPLETED, rawMessage.data));
        break;

      case 'task_failed':
        console.log('❌ Task failed:', rawMessage.data);
        this.config.messageBus.emit(createMessage(MessageType.TASK_FAILED, rawMessage.data));
        break;

      case 'task_status':
        console.log('📊 Task status update:', rawMessage.data);
        this.config.messageBus.emit(createMessage(MessageType.TASK_STATUS, rawMessage.data));
        break;
    }
  }

  private startHeartbeat(): void {
    this.heartbeatInterval = setInterval(() => {
      if (this.ws?.readyState === WebSocket.OPEN) {
        this.sendMessage(createMessage(MessageType.PING, { timestamp: Date.now() }));
        this.lastHeartbeat = Date.now();
      }
    }, 30000); // Send heartbeat every 30 seconds
  }

  private stopHeartbeat(): void {
    if (this.heartbeatInterval) {
      clearInterval(this.heartbeatInterval);
      this.heartbeatInterval = null;
    }
  }

  private scheduleReconnect(): void {
    this.reconnectAttempts++;
    const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);

    console.log(`🔄 Scheduling concurrent WebSocket reconnect attempt ${this.reconnectAttempts} in ${delay}ms`);

    setTimeout(() => {
      if (!this.isReady) {
        this.connect().catch((error) => {
          console.error("❌ Concurrent WebSocket reconnect failed:", error);
        });
      }
    }, delay);
  }

  private convertRawMessage(rawMessage: any): Message | null {
    if (!rawMessage || (typeof rawMessage === "object" && Object.keys(rawMessage).length === 0)) {
      return null;
    }

    if (rawMessage.type) {
      if (Object.values(MessageType).includes(rawMessage.type)) {
        return createMessage(
          rawMessage.type as MessageType,
          rawMessage.data || {},
          rawMessage.id,
          rawMessage.session_id
        );
      }
    }

    console.warn("⚠️ Unknown concurrent message format:", rawMessage);
    return null;
  }

  public sendMessage(message: Message): void {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      console.warn("⚠️ Concurrent WebSocket not ready, message not sent:", message);
      return;
    }

    try {
      const messageData = {
        type: message.type,
        data: {
          ...message.data,
          ...(this.config.userId && { user_id: this.config.userId }),
        },
        id: message.id,
        session_id: message.session_id,
        timestamp: message.timestamp,
      };
      
      console.log("📤 Sending concurrent message:", messageData);
      this.ws.send(JSON.stringify(messageData));
    } catch (error) {
      console.error("❌ Failed to send concurrent message:", error);
      this.config.messageBus.sendError("Failed to send message", {
        originalMessage: message,
        error: error instanceof Error ? error.message : "Unknown error",
      });
    }
  }

  public disconnect(): void {
    this.isReady = false;
    this.reconnectAttempts = this.maxReconnectAttempts;
    this.stopHeartbeat();
    
    if (this.ws) {
      this.ws.close(1000, "Client disconnecting");
      this.ws = null;
    }
    
    this.config.messageBus.setConnected(false);
    console.log("🔌 Concurrent WebSocket disconnected");
  }

  public isConnected(): boolean {
    return this.isReady && this.ws?.readyState === WebSocket.OPEN;
  }

  public getConnectionInfo(): { isReady: boolean; lastHeartbeat: number; reconnectAttempts: number } {
    return {
      isReady: this.isReady,
      lastHeartbeat: this.lastHeartbeat,
      reconnectAttempts: this.reconnectAttempts,
    };
  }
}

export const createConcurrentWebSocketBus = (
  url: string,
  token: string,
  messageBus: MessageBus,
  sessionId?: string,
  userId?: string
): ConcurrentWebSocketBus => {
  return new ConcurrentWebSocketBus({ url, token, messageBus, sessionId, userId });
};
