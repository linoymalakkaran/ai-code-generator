import { MessageBus } from "./messageBus";
import type { Message } from "../types/messages";
import { MessageType, createMessage } from "../types/messages";

export interface WebSocketBusConfig {
  url: string;
  token: string;
  messageBus: MessageBus;
  sessionId?: string;
}

export class WebSocketBus {
  private ws: WebSocket | null = null;
  private config: WebSocketBusConfig;
  private isReady = false;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;
  private connectionPromise: Promise<WebSocket> | null = null;

  constructor(config: WebSocketBusConfig) {
    this.config = config;
  }

  private websocketUrl(): string {
    // Include authentication token in query parameters
    const sessionId = this.config.sessionId || 'default';
    const baseUrl = `${this.config.url}/${sessionId}`;
    
    console.log('🔗 WebSocket base URL:', baseUrl);
    console.log('🔗 Session ID:', sessionId);
    console.log('🔗 Token provided:', !!this.config.token);
    
    if (this.config.token && this.config.token.trim() !== '') {
      const finalUrl = `${baseUrl}?token=${encodeURIComponent(this.config.token)}`;
      console.log('🔗 Final WebSocket URL:', finalUrl);
      return finalUrl;
    }
    
    // No token provided - this should fail authentication
    throw new Error('Authentication token is required for websocket connection');
  }

  public async connect(): Promise<WebSocket> {
    // Return existing connection promise if already connecting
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
        // // Close existing connection if any
        // if (this.ws) {
        //   this.ws.close();
        // }

        const wsUrl = this.websocketUrl();
        console.log("🔌 Connecting to:", wsUrl);
        
        this.ws = new WebSocket(wsUrl);

        const timeout = setTimeout(() => {
          if (this.ws?.readyState !== WebSocket.OPEN) {
            this.ws?.close();
            reject(new Error("Connection timeout"));
          }
        }, 10000); // 10 second timeout

        this.ws.onopen = () => {
          clearTimeout(timeout);
          this.isReady = true;
          this.reconnectAttempts = 0;
          console.log("✅ WebSocket connected");
          
          this.config.messageBus.setConnected(true);
          
          // Send initial connection message
          const initData = this.config.sessionId
            ? { session_id: this.config.sessionId }
            : {};
          console.log("📤 Sending INIT message with session_id:", this.config.sessionId);
          this.sendMessage(createMessage(MessageType.INIT, initData));
          
          resolve(this.ws!);
        };

        this.ws.onmessage = (event: MessageEvent) => {
          try {
            const rawMessage = JSON.parse(event.data);
            console.log("📨 Received:", rawMessage);

            // Handle sync messages from other tabs first
            this.handleSyncMessages(rawMessage);

            const message = this.convertRawMessage(rawMessage);
            if (message) {
              this.config.messageBus.emit(message);
            }
          } catch (error) {
            console.error("❌ Failed to parse WebSocket message:", error);
            this.config.messageBus.sendError("Failed to parse message", {
              rawData: event.data,
              error: error instanceof Error ? error.message : "Unknown error",
            });
          }
        };

        this.ws.onerror = (error) => {
          clearTimeout(timeout);
          console.error("❌ WebSocket error:", error);
          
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
          
          console.log(`🔌 WebSocket closed: ${event.code} - ${event.reason}`);
          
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
    // Handle sync messages from other tabs
    switch (rawMessage.type) {
      case 'user_message_sync':
        // Another tab sent a user message
        console.log('👤 Syncing user message from another tab:', rawMessage.data.text);
        this.config.messageBus.emit(createMessage(MessageType.USER, rawMessage.data));
        break;
        
      case 'files_saving_sync':
        // Another tab is saving files
        console.log('💾 Syncing file save from another tab:', rawMessage.data);
        // Show a notification that another tab is saving files
        this.config.messageBus.emit(createMessage(MessageType.AGENT_PARTIAL, {
          text: `Another tab is saving ${rawMessage.data.count} files...`,
          source: 'system'
        }));
        break;
        
      case 'files_saved_sync':
        // Another tab finished saving files
        console.log('✅ Syncing file save completion from another tab:', rawMessage.data);
        this.config.messageBus.emit(createMessage(MessageType.AGENT_PARTIAL, {
          text: `Another tab saved ${rawMessage.data.count} files successfully`,
          source: 'system'
        }));
        break;
        
      case 'code_loaded_sync':
        // Another tab loaded code
        console.log('📁 Syncing code load from another tab');
        this.config.messageBus.emit(createMessage(MessageType.LOAD_CODE, rawMessage.data));
        break;
        
      case 'session_busy':
        // Session busy status changed
        console.log('⏳ Session busy status:', rawMessage.busy ? 'busy' : 'available');
        if (rawMessage.busy) {
          this.config.messageBus.emit(createMessage(MessageType.AGENT_PARTIAL, {
            text: rawMessage.message || 'Another tab is processing a request...',
            source: 'system'
          }));
        }
        break;
        
      case 'session_connection_update':
        // Connection count changed
        console.log('🔗 Session connection update:', rawMessage.connection_count);
        this.config.messageBus.emit(createMessage(MessageType.AGENT_PARTIAL, {
          text: `${rawMessage.connection_count} tab(s) connected to this session`,
          source: 'system'
        }));
        break;
    }
  }

  private scheduleReconnect(): void {
    this.reconnectAttempts++;
    const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);

    console.log(`🔄 Scheduling reconnect attempt ${this.reconnectAttempts} in ${delay}ms`);

    setTimeout(() => {
      if (!this.isReady) {
        this.connect().catch((error) => {
          console.error("❌ Reconnect failed:", error);
        });
      }
    }, delay);
  }

  private convertRawMessage(rawMessage: any): Message | null {
    if (!rawMessage || (typeof rawMessage === "object" && Object.keys(rawMessage).length === 0)) {
      return null;
    }

    // Handle different message formats from the server
    if (rawMessage.type) {
      // Check if the raw type is a valid MessageType enum value
      if (Object.values(MessageType).includes(rawMessage.type)) {
        return createMessage(
          rawMessage.type as MessageType,
          rawMessage.data || {},
          rawMessage.id,
          rawMessage.session_id
        );
      }
    }

    console.warn("⚠️ Unknown message format:", rawMessage);
    return null;
  }

  public sendMessage(message: Message): void {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      console.warn("⚠️ WebSocket not ready, message not sent:", message);
      return;
    }

    try {
      const messageData = {
        type: message.type,
        data: message.data,
        id: message.id,
        session_id: message.session_id,
      };
      
      console.log("📤 Sending:", messageData);
      this.ws.send(JSON.stringify(messageData));
    } catch (error) {
      console.error("❌ Failed to send message:", error);
      this.config.messageBus.sendError("Failed to send message", {
        originalMessage: message,
        error: error instanceof Error ? error.message : "Unknown error",
      });
    }
  }

  public disconnect(): void {
    this.isReady = false;
    this.reconnectAttempts = this.maxReconnectAttempts; // Prevent auto-reconnect
    
    if (this.ws) {
      this.ws.close(1000, "Client disconnecting");
      this.ws = null;
    }
    
    this.config.messageBus.setConnected(false);
    console.log("🔌 WebSocket disconnected");
  }

  public isConnected(): boolean {
    return this.isReady && this.ws?.readyState === WebSocket.OPEN;
  }
}

export const createWebSocketBus = (
  url: string,
  token: string,
  messageBus: MessageBus,
  sessionId?: string
): WebSocketBus => {
  return new WebSocketBus({ url, token, messageBus, sessionId });
};
