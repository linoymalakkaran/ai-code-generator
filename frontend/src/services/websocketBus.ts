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
  private isConnecting = false;
  private connectionPromise: Promise<WebSocket> | null = null;

  constructor(config: WebSocketBusConfig) {
    this.config = config;
  }

  private websocketUrl(): string {
    // For local Docker setup, we don't need authentication
    // The URL should include session ID in the path
    const sessionId = this.config.sessionId || 'default';
    return `${this.config.url}/${sessionId}`;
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
        // Close existing connection if any
        if (this.ws) {
          this.ws.close();
        }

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
