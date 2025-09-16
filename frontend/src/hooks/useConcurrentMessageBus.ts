import { useState, useEffect, useRef, useCallback } from "react";
import { MessageBus } from "../services/messageBus";
import { ConcurrentWebSocketBus, createConcurrentWebSocketBus } from "../services/concurrentWebSocketBus";
import type { Message } from "../types/messages";
import { MessageType } from "../types/messages";

interface UseConcurrentMessageBusConfig {
  wsUrl: string;
  token: string;
  sessionId?: string;
  userId?: string;
  handlers?: {
    [K in MessageType]?: (message: Message) => void;
  };
  onConnect?: () => void;
  onDisconnect?: () => void;
  onError?: (error: string) => void;
}

interface UseConcurrentMessageBusReturn {
  isConnecting: boolean;
  isConnected: boolean;
  error: string | null;
  connect: () => Promise<void>;
  disconnect: () => void;
  send: (type: MessageType, payload: Record<string, any>) => void;
  connectionInfo: {
    isReady: boolean;
    lastHeartbeat: number;
    reconnectAttempts: number;
  };
}

export const useConcurrentMessageBus = ({
  wsUrl,
  token,
  sessionId,
  userId,
  handlers = {},
  onConnect,
  onDisconnect,
  onError,
}: UseConcurrentMessageBusConfig): UseConcurrentMessageBusReturn => {
  const [isConnecting, setIsConnecting] = useState(false);
  const [isConnected, setIsConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const messageBusRef = useRef<MessageBus | null>(null);
  const webSocketRef = useRef<ConcurrentWebSocketBus | null>(null);
  const handlersRef = useRef(handlers);
  const isConnectingRef = useRef(false);

  // Update handlers ref when handlers change
  useEffect(() => {
    handlersRef.current = handlers;
  }, [handlers]);

  // Initialize message bus
  useEffect(() => {
    messageBusRef.current = new MessageBus({
      onMessage: (message) => {
        console.log("Concurrent MessageBus received:", message);

        // Call the specific handler for this message type if it exists
        const handler = handlersRef.current[message.type];
        if (handler) {
          try {
            handler(message);
          } catch (error) {
            console.error(`Error in concurrent handler for ${message.type}:`, error);
            onError?.(`Handler error for ${message.type}: ${error}`);
          }
        } else {
          // Default handling for unhandled message types
          console.log(
            `No concurrent handler registered for message type: ${message.type}`
          );
        }
      },
      onError: (errorMsg) => {
        console.error("Concurrent MessageBus error:", errorMsg);
        setError(errorMsg);
        onError?.(errorMsg);
      },
      onConnect: () => {
        console.log("Concurrent MessageBus connected");
        setIsConnected(true);
        setIsConnecting(false);
        isConnectingRef.current = false;
        setError(null);
        onConnect?.();
      },
      onDisconnect: () => {
        console.log("Concurrent MessageBus disconnected");
        setIsConnected(false);
        setIsConnecting(false);
        isConnectingRef.current = false;
        onDisconnect?.();
      },
    });

    return () => {
      messageBusRef.current?.clear();
    };
  }, [onConnect, onDisconnect, onError]);

  const connect = useCallback(async () => {
    if (!messageBusRef.current) {
      throw new Error("Concurrent MessageBus not initialized");
    }

    // Prevent multiple simultaneous connection attempts
    if (isConnectingRef.current || isConnected) {
      console.log("Concurrent connection already in progress or established, skipping...");
      return;
    }

    // Disconnect existing connection first
    if (webSocketRef.current) {
      console.log("Disconnecting existing concurrent connection before reconnecting...");
      webSocketRef.current.disconnect();
      webSocketRef.current = null;
    }

    isConnectingRef.current = true;
    setIsConnecting(true);
    setError(null);

    try {
      console.log(
        "Creating new concurrent WebSocket connection with sessionId:",
        sessionId,
        "userId:",
        userId
      );
      webSocketRef.current = createConcurrentWebSocketBus(
        wsUrl,
        token,
        messageBusRef.current,
        sessionId,
        userId
      );
      await webSocketRef.current.connect();
    } catch (err) {
      console.error("Failed to connect to concurrent WebSocket:", err);
      setIsConnecting(false);
      setIsConnected(false);
      isConnectingRef.current = false;
      setError(err instanceof Error ? err.message : "Failed to connect");
    }
  }, [wsUrl, token, sessionId, userId, isConnected]);

  const disconnect = useCallback(() => {
    if (webSocketRef.current) {
      webSocketRef.current.disconnect();
      webSocketRef.current = null;
    }
    isConnectingRef.current = false;
    setIsConnecting(false);
    setIsConnected(false);
  }, []);

  const send = useCallback(
    (type: MessageType, payload: Record<string, any> = {}) => {
      if (isConnected && webSocketRef.current) {
        try {
          const message = {
            type,
            data: {
              ...payload,
              ...(sessionId && { session_id: sessionId }),
              ...(userId && { user_id: userId }),
            },
            timestamp: Date.now(),
          };
          console.log("Sending concurrent message:", message);
          webSocketRef.current.sendMessage(message);
        } catch (err) {
          console.error("Failed to send concurrent message:", err);
          setError("Failed to send message. Please check your connection.");
        }
      } else {
        setError("Not connected to Workspace.");
      }
    },
    [isConnected, sessionId, userId]
  );

  const getConnectionInfo = useCallback(() => {
    if (webSocketRef.current) {
      return webSocketRef.current.getConnectionInfo();
    }
    return {
      isReady: false,
      lastHeartbeat: 0,
      reconnectAttempts: 0,
    };
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (webSocketRef.current) {
        webSocketRef.current.disconnect();
      }
      isConnectingRef.current = false;
    };
  }, []);

  // Reconnect when connection parameters change (but only if we were previously connected)
  useEffect(() => {
    if (isConnected && webSocketRef.current && sessionId) {
      console.log("Concurrent connection parameters changed, reconnecting...");
      connect();
    }
  }, [wsUrl, token]); // Only reconnect on URL/token changes, not sessionId or userId

  return {
    isConnecting,
    isConnected,
    error,
    connect,
    disconnect,
    send,
    connectionInfo: getConnectionInfo(),
  };
};
