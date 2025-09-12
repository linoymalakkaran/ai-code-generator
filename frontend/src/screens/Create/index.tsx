import {
  ComputerIcon,
  ExternalLink,
  Heart,
  Loader2,
  PhoneIcon,
  Play,
  RotateCcw,
  TabletIcon,
  Code,
  Eye,
  Download,
  FileText,
  Image as ImageIcon,
} from "lucide-react";
import { MessageType, Sender } from "../../types/messages";
import { useCallback, useEffect, useRef, useState } from "react";

import { APP_CONFIG } from "../../config/app";
import type { Message } from "../../types/messages";
import { useLocation, useSearchParams } from "react-router-dom";
import { useMessageBus } from "../../hooks/useMessageBus";
import { CodeViewer } from "@/components/CodeViewer";
import { CreateChatInput } from "@/components/CreateChatInput";
import { type AttachedFile as AIChatAttachedFile } from "@/components/AIChatInput";
import styles from "./CreateScreen.module.scss";

const DEVICE_SPECS = {
  mobile: { width: 390, height: 844 },
  tablet: { width: 768, height: 1024 },
  desktop: { width: "100%", height: "100%" },
};

const Create = () => {
  const [inputValue, setInputValue] = useState("");
  const [sidebarWidth, setSidebarWidth] = useState(400);
  const [isResizing, setIsResizing] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [iframeUrl, setIframeUrl] = useState("");
  const [iframeError, setIframeError] = useState(false);
  const [iframeReady, setIframeReady] = useState(false);
  const [isUpdateInProgress, setIsUpdateInProgress] = useState(false);
  const [initCompleted, setInitCompleted] = useState(false);
  const [sandboxExists, setSandboxExists] = useState(false);
  const chatHistoryRef = useRef<HTMLDivElement>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);
  const hasConnectedRef = useRef(false);
  const processedMessageIds = useRef<Set<string>>(new Set());
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const sessionId =
    searchParams.get("session_id") || location.state?.session_id;
  const initialPromptSent = useRef(false);
  const [selectedDevice, setSelectedDevice] = useState<
    "mobile" | "tablet" | "desktop"
  >("desktop");
  const [currentView, setCurrentView] = useState<"preview" | "code">("preview");
  const [projectFiles, setProjectFiles] = useState<Record<string, string>>({});
  const [isLoadingCode, setIsLoadingCode] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);
  const [isChatMode, setIsChatMode] = useState(false);

  // Debug log for session_id
  useEffect(() => {
    if (sessionId) {
      console.log("Session ID initialized:", sessionId);
    }
  }, [sessionId]);

  const refreshIframe = useCallback(() => {
    if (iframeRef.current && iframeUrl && iframeUrl !== "/") {
      setIframeReady(false);
      setIframeError(false);

      // First refresh
      const currentSrc = iframeRef.current.src;
      iframeRef.current.src = "";

      setTimeout(() => {
        if (iframeRef.current) {
          iframeRef.current.src = currentSrc;

          // Second refresh after a longer delay
          setTimeout(() => {
            if (iframeRef.current) {
              iframeRef.current.src = "";

              setTimeout(() => {
                if (iframeRef.current) {
                  iframeRef.current.src = currentSrc;
                }
              }, 200);
            }
          }, 500);
        }
      }, 300);
    }
  }, [iframeUrl]);

  // Message handlers for different message types
  const messageHandlers = {
    [MessageType.INIT]: (message: Message) => {
      const id = message.id;
      if (id) {
        if (processedMessageIds.current.has(id)) {
          console.log("Skipping duplicate INIT message:", id);
          return;
        }
        processedMessageIds.current.add(id);
        console.log("Processing INIT message:", id);
      }

      if (typeof message.data.url === "string" && message.data.sandbox_id) {
        setIframeUrl(message.data.url);
        setIframeError(false);
      } else if (typeof message.data.container_url === "string") {
        // Handle new container-based URL
        setIframeUrl(message.data.container_url);
        setIframeError(false);
      }

      // Check if sandbox already exists
      if (message.data.exists === true) {
        setSandboxExists(true);
        console.log("Sandbox already exists, skipping initial prompt");

        // Load existing chat history if available
        if (message.data.chat_history && Array.isArray(message.data.chat_history)) {
          console.log(`Loading ${message.data.chat_history.length} messages from session history`);

          const historyMessages: Message[] = message.data.chat_history.map((historyMsg: any) => ({
            id: historyMsg.id || Math.random().toString(36).substr(2, 9),
            type: MessageType.AGENT_FINAL, // Default to final message type
            timestamp: new Date(historyMsg.timestamp).getTime() || Date.now(),
            data: {
              text: historyMsg.content,
              sender: historyMsg.role === "user" ? Sender.USER : Sender.ASSISTANT,
            },
            session_id: sessionId,
          }));

          setMessages(prev => [...historyMessages, ...prev]);
        }
      }

      setMessages((prev) => {
        if (id) {
          const existingIndex = prev.findIndex((msg) => msg.id === id);
          if (existingIndex !== -1) {
            // Update in place
            return prev.map((msg, idx) =>
              idx === existingIndex
                ? {
                  ...msg,
                  timestamp: message.timestamp || msg.timestamp,
                  data: {
                    ...msg.data,
                    text: "Workspace loaded! You can now make edits here.",
                    sender: Sender.ASSISTANT,
                  },
                }
                : msg
            );
          }
        }
        // Insert new
        return [
          ...prev,
          {
            ...message,
            timestamp: message.timestamp || Date.now(),
            data: {
              ...message.data,
              text: "Workspace loaded! You can now make edits here.",
              sender: Sender.ASSISTANT,
            },
          },
        ];
      });
      setInitCompleted(true);
    },

    [MessageType.ERROR]: (message: Message) => {
      setMessages((prev) => [
        ...prev,
        {
          ...message,
          timestamp: message.timestamp || Date.now(),
          data: {
            ...message.data,
            sender: Sender.ASSISTANT,
          },
        },
      ]);
    },

    [MessageType.AGENT_PARTIAL]: (message: Message) => {
      const text = message.data.text;
      const id = message.id;

      if (!id) {
        console.warn("AGENT_PARTIAL message missing id, ignoring:", message);
        return;
      }

      if (text && text.trim()) {
        setMessages((prev) => {
          const existingIndex = prev.findIndex((msg) => msg.id === id);
          if (existingIndex !== -1) {
            return prev.map((msg, idx) =>
              idx === existingIndex
                ? {
                  ...msg,
                  timestamp: message.timestamp || msg.timestamp,
                  data: {
                    ...msg.data,
                    text: text.replace(/\\/g, ""),
                    sender: Sender.ASSISTANT,
                    isStreaming: true,
                  },
                }
                : msg
            );
          }
          // Insert new
          return [
            ...prev,
            {
              ...message,
              timestamp: message.timestamp || Date.now(),
              data: {
                ...message.data,
                text: text.replace(/\\/g, ""),
                isStreaming: true,
                sender: Sender.ASSISTANT,
              },
            },
          ];
        });
      }
    },

    [MessageType.AGENT_FINAL]: (message: Message) => {
      const text = message.data.text;
      const id = message.id;
      if (!id) {
        console.warn("AGENT_FINAL message missing id, ignoring:", message);
        return;
      }
      if (text && text.trim()) {
        setMessages((prev) => {
          const existingIndex = prev.findIndex((msg) => msg.id === id);
          if (existingIndex !== -1) {
            return prev.map((msg, idx) =>
              idx === existingIndex
                ? {
                  ...msg,
                  timestamp: message.timestamp || msg.timestamp,
                  data: {
                    ...msg.data,
                    text: text.replace(/\\/g, ""),
                    isStreaming: false,
                    sender: Sender.ASSISTANT,
                  },
                }
                : msg
            );
          }
          // Insert new
          return [
            ...prev,
            {
              ...message,
              timestamp: message.timestamp || Date.now(),
              data: {
                ...message.data,
                text: text.replace(/\\/g, ""),
                isStreaming: false,
                sender: Sender.ASSISTANT,
              },
            },
          ];
        });
      }
    },

    [MessageType.UPDATE_IN_PROGRESS]: (message: Message) => {
      setIsUpdateInProgress(true);

      const id = message.id;

      setMessages((prev) => {
        if (id) {
          const existingIndex = prev.findIndex((msg) => msg.id === id);
          if (existingIndex !== -1) {
            return prev.map((msg, idx) =>
              idx === existingIndex
                ? {
                  ...msg,
                  timestamp: message.timestamp || msg.timestamp,
                  data: {
                    ...msg.data,
                    text: "Ok - I'll make those changes!",
                    sender: Sender.ASSISTANT,
                  },
                }
                : msg
            );
          }
        }

        return [
          ...prev,
          {
            ...message,
            timestamp: message.timestamp || Date.now(),
            data: {
              ...message.data,
              text: "Ok - I'll make those changes!",
              sender: Sender.ASSISTANT,
            },
          },
        ];
      });
    },

    [MessageType.UPDATE_FILE]: (message: Message) => {
      const id = message.id;
      if (!id) {
        console.warn("UPDATE_FILE message missing id, ignoring:", message);
        return;
      }
      setMessages((prev) => {
        const existingIndex = prev.findIndex((msg) => msg.id === id);
        if (existingIndex !== -1) {
          return prev.map((msg, idx) =>
            idx === existingIndex
              ? {
                ...msg,
                timestamp: message.timestamp || msg.timestamp,
                data: {
                  ...msg.data,
                  text: message.data.text,
                  sender: Sender.ASSISTANT,
                  isStreaming: true,
                },
              }
              : msg
          );
        }
        // Insert new
        return [
          ...prev,
          {
            ...message,
            timestamp: message.timestamp || Date.now(),
            data: {
              ...message.data,
              text: message.data.text,
              sender: Sender.ASSISTANT,
              isStreaming: true,
            },
          },
        ];
      });
    },

    [MessageType.UPDATE_COMPLETED]: (message: Message) => {
      setIsUpdateInProgress(false);
      const id = message.id;
      setMessages((prev) => {
        // Remove all UPDATE_FILE messages
        const filtered = prev.filter(
          (msg) => msg.type !== MessageType.UPDATE_FILE
        );

        if (id) {
          const existingIndex = filtered.findIndex((msg) => msg.id === id);
          if (existingIndex !== -1) {
            return filtered.map((msg, idx) =>
              idx === existingIndex
                ? {
                  ...msg,
                  timestamp: message.timestamp || msg.timestamp || Date.now(),
                  data: {
                    ...msg.data,
                    text: "Update completed!",
                    sender: Sender.ASSISTANT,
                  },
                }
                : msg
            );
          }
        }
        // Insert new
        return [
          ...filtered,
          {
            ...message,
            timestamp: message.timestamp || Date.now(),
            data: {
              ...message.data,
              text: "Update completed!",
              sender: Sender.ASSISTANT,
            },
          },
        ];
      });
      refreshIframe();
    },

    [MessageType.LOAD_CODE]: (message: Message) => {
      // Handle the array format from backend: [files_object, package_json_string]
      let files: Record<string, string> = {};

      if (Array.isArray(message.data) && message.data.length >= 1) {
        files = message.data[0];
        if (files && typeof files === 'object') {
          setProjectFiles(files);
          setIsLoadingCode(false);
          console.log('Loaded project files:', Object.keys(files).length, 'files');
        }
      } else if (message.data.files && typeof message.data.files === 'object') {
        // Fallback for object format
        files = message.data.files;
        setProjectFiles(files);
        setIsLoadingCode(false);
        console.log('Loaded project files:', Object.keys(files).length, 'files');
      }
    },

    [MessageType.SAVE_FILES]: (message: Message) => {
      const status = message.data.status;
      if (status === 'success') {
        console.log('Files saved successfully to Docker');
        // Refresh iframe to show changes
        setTimeout(() => {
          refreshIframe();
        }, 1000);
      } else {
        console.error('Failed to save files:', message.data.message);
      }
    },

    [MessageType.CHAT_RESPONSE]: (message: Message) => {
      const text = message.data.text;

      if (text && text.trim()) {
        setMessages((prev) => [
          ...prev,
          {
            ...message,
            timestamp: message.timestamp || Date.now(),
            data: {
              ...message.data,
              text: text.replace(/\\/g, ""),
              sender: Sender.ASSISTANT,
              isStreaming: false,
            },
          },
        ]);
      }
    },
  };

  const { isConnected, error, connect, send } = useMessageBus({
    wsUrl: APP_CONFIG.WS_URL,
    token: APP_CONFIG.TOKEN,
    sessionId: sessionId,
    handlers: messageHandlers,
    onConnect: () => {
      console.log("Connected to Server");
    },
    onDisconnect: () => {
      hasConnectedRef.current = false;
    },
    onError: (errorMsg) => {
      console.error("Connection error:", errorMsg);

      let errorString = "Unknown connection error";
      if (typeof errorMsg === "string") {
        errorString = errorMsg;
      } else if (errorMsg && typeof errorMsg === "object") {
        const errorObj = errorMsg as { message?: unknown };
        if (errorObj.message) {
          errorString = String(errorObj.message);
        }
      }

      console.error("Processed error:", errorString);
    },
  });

  const loadProjectFiles = useCallback(async () => {
    if (!sessionId) return;

    try {
      setIsLoadingCode(true);
      // Send load_code message through websocket
      send(MessageType.LOAD_CODE, {
        session_id: sessionId,
      });
    } catch (error) {
      console.error('Failed to load project files:', error);
      setIsLoadingCode(false);
    }
  }, [sessionId, send]);

  const downloadProject = useCallback(async () => {
    if (!sessionId) {
      console.error('No session ID available for download');
      return;
    }

    setIsDownloading(true);

    try {
      console.log('Downloading project from server...');

      // Make HTTP request to download endpoint
      const response = await fetch(`http://localhost:8000/api/sessions/${sessionId}/download`);

      if (!response.ok) {
        throw new Error(`Download failed: ${response.status} ${response.statusText}`);
      }

      // Get the ZIP blob from response
      const zipBlob = await response.blob();

      console.log(`Downloaded ZIP file: ${zipBlob.size} bytes`);

      // Create download link and trigger download
      const url = URL.createObjectURL(zipBlob);
      const link = document.createElement('a');
      link.href = url;

      // Get filename from Content-Disposition header or use default
      const contentDisposition = response.headers.get('Content-Disposition');
      let filename = `project-${sessionId}-${new Date().toISOString().slice(0, 10)}.zip`;

      if (contentDisposition) {
        const filenameMatch = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
        if (filenameMatch && filenameMatch[1]) {
          filename = filenameMatch[1].replace(/['"]/g, '');
        }
      }

      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);

      console.log('Project downloaded successfully');
    } catch (error) {
      console.error('Failed to download project:', error);
      alert('Failed to download project. Please try again.');
    } finally {
      setIsDownloading(false);
    }
  }, [sessionId]);

  // Load project files when switching to code view
  useEffect(() => {
    if (currentView === "code" && Object.keys(projectFiles).length === 0) {
      loadProjectFiles();
    }
  }, [currentView, projectFiles, loadProjectFiles]);

  // Auto-scroll to bottom when messages change
  useEffect(() => {
    if (chatHistoryRef.current) {
      chatHistoryRef.current.scrollTop = chatHistoryRef.current.scrollHeight;
    }
  }, [messages]);

  // Handle resizing
  useEffect(() => {
    const handleMouseMove = (e: MouseEvent) => {
      if (isResizing) {
        const newWidth = e.clientX;
        setSidebarWidth(Math.max(300, Math.min(800, newWidth)));
      }
    };

    const handleMouseUp = () => {
      setIsResizing(false);
    };

    if (isResizing) {
      document.addEventListener("mousemove", handleMouseMove);
      document.addEventListener("mouseup", handleMouseUp);
    }

    return () => {
      document.removeEventListener("mousemove", handleMouseMove);
      document.removeEventListener("mouseup", handleMouseUp);
    };
  }, [isResizing]);

  const handleSendMessage = async (message: string, files?: AIChatAttachedFile[]) => {
    if (message.trim() || (files && files.length > 0)) {
      // Convert attached files to base64 if provided
      let base64Files: any[] = [];
      if (files && files.length > 0) {
        base64Files = await Promise.all(
          files.map(async (file) => ({
            name: file.name,
            type: file.file.type,
            size: file.size,
            data: await new Promise<string>((resolve) => {
              const reader = new FileReader();
              reader.onload = () => resolve(reader.result as string);
              reader.readAsDataURL(file.file);
            })
          }))
        );
      }
      
      // Determine message type based on chat mode
      const messageType = isChatMode ? MessageType.CHAT_MODE : MessageType.USER;
      
      // Send message with attached files
      send(messageType, { 
        text: message,
        attached_files: base64Files
      });
      
      setInputValue("");
      
      setMessages((prev) => [
        ...prev,
        {
          type: messageType,
          timestamp: Date.now(),
          data: {
            text: message,
            sender: Sender.USER,
            attachedFiles: base64Files,
          },
          session_id: sessionId,
        },
      ]);
    }
  };

  useEffect(() => {
    if (iframeUrl && isConnected) {
      setIframeError(false);
    }
  }, [iframeUrl, isConnected]);

  const handleIframeLoad = () => {
    console.log("Iframe loaded successfully:", iframeUrl);
    setIframeError(false);
    setIframeReady(true);
  };

  const handleIframeError = () => {
    console.error("Iframe failed to load:", iframeUrl);
    setIframeError(true);
  };

  // Auto-connect when sessionId is available
  useEffect(() => {
    if (!isConnected && !hasConnectedRef.current && sessionId) {
      console.log("Connecting to Workspace with sessionId:", sessionId);
      hasConnectedRef.current = true;
      connect();
    }
  }, [isConnected, sessionId]); // Removed 'connect' from dependencies to prevent reconnection loops

  // Clear processed message IDs when connection is lost
  useEffect(() => {
    if (!isConnected) {
      processedMessageIds.current.clear();
    }
  }, [isConnected]);

  useEffect(() => {
    setIframeReady(false);
  }, [iframeUrl]);

  useEffect(() => {
    if (
      initCompleted &&
      !sandboxExists &&
      location.state &&
      location.state.initialPrompt &&
      !initialPromptSent.current
    ) {
      // Prepare message data with optional attached files
      const messageData: any = { text: location.state.initialPrompt };
      if (location.state.attachedFiles && location.state.attachedFiles.length > 0) {
        messageData.attachedFiles = location.state.attachedFiles;
      }

      // Send as user message (so it appears in chat)
      send(MessageType.USER, messageData);
      setMessages((prev) => [
        ...prev,
        {
          type: MessageType.USER,
          timestamp: Date.now(),
          data: {
            text: location.state.initialPrompt,
            sender: Sender.USER,
            attachedFiles: location.state.attachedFiles || [],
          },
          session_id: sessionId,
        },
      ]);
      initialPromptSent.current = true;
    }
  }, [
    initCompleted,
    sandboxExists,
    location.state,
    send,
    setMessages,
    sessionId,
  ]);

  const LoadingState = () => (
    <div className={styles.iframeErrorContainer}>
      <div className={styles.spinningIcon}>
        <Loader2 size={64} />
      </div>
      <div className={styles.animatedText} style={{ marginTop: "24px" }}>
        Connecting to Workspace...
      </div>
      <p style={{ marginTop: "12px", textAlign: "center" }}>
        Please wait while we setup your workspace and load the website.
      </p>
    </div>
  );

  const UpdateInProgressState = () => (
    <div className={styles.iframeErrorContainer}>
      <div className={styles.spinningIcon}>
        <Loader2 size={64} />
      </div>
      <div className={styles.animatedText} style={{ marginTop: "24px" }}>
        Updating Workspace...
      </div>
      <p style={{ marginTop: "12px", textAlign: "center" }}>
        Please wait while we apply your changes to the website.
      </p>
    </div>
  );

  return (
    <div className={styles.pageContainer}>
      <div className={styles.sidebar} style={{ width: `${sidebarWidth}px` }}>
        <div className={`${styles.appHeader} pb-4 px-0 border-b border-border`}>
          <div className="flex flex-row items-center gap-2">
            <img src="src/assets/logo-without-text.png" className="bg-primary p-2 rounded-lg" width='40' />
            <div>
              <h5 className="text-primary font-bold">Building project mode</h5>
              <p className="text-xs text-primary opacity-70">Previewing last saved version</p>
            </div>
          </div>
        </div>

        <div className={styles.chatHistory} ref={chatHistoryRef}>
          {messages
            .filter(
              (msg) =>
                msg.data.text &&
                typeof msg.data.text === "string" &&
                msg.data.text.trim()
            )
            .sort((a, b) => (a.timestamp || 0) - (b.timestamp || 0))
            .map((msg, index) => (
              <div
                key={msg.id || `msg-${index}-${msg.timestamp || Date.now()}`}
                className={`${styles.messageContainer} ${msg.data.sender === Sender.USER ? styles.isUser : styles.isBot}`}
              >
                <div
                  className={styles.messageBubble}
                >
                  <p
                    style={{
                      whiteSpace: "pre-wrap",
                      wordBreak: "break-word",
                      margin: 0,
                      fontSize: "14px",
                    }}
                  >
                    {String(msg.data.text || "")}
                  </p>
                  {msg.data.attachedFiles && msg.data.attachedFiles.length > 0 && (
                    <div style={{ marginTop: "8px", display: "flex", flexDirection: "column", gap: "4px" }}>
                      {msg.data.attachedFiles.map((file: any, fileIndex: number) => (
                        <div
                          key={fileIndex}
                          style={{
                            display: "flex",
                            alignItems: "center",
                            gap: "8px",
                            padding: "8px",
                            backgroundColor: msg.data.sender === Sender.USER 
                              ? "hsl(var(--primary) / 0.1)" 
                              : "hsl(var(--muted) / 0.5)",
                            borderRadius: "4px",
                            fontSize: "12px",
                            border: `1px solid ${msg.data.sender === Sender.USER 
                              ? "hsl(var(--primary) / 0.2)" 
                              : "hsl(var(--border))"}`,
                          }}
                        >
                          {file.type.startsWith("image/") ? (
                            <>
                              <ImageIcon size={16} />
                              <span>{file.name}</span>
                              <img
                                src={`data:${file.type};base64,${file.data}`}
                                alt={file.name}
                                style={{
                                  maxWidth: "100px",
                                  maxHeight: "100px",
                                  objectFit: "cover",
                                  borderRadius: "4px",
                                  marginLeft: "auto",
                                }}
                              />
                            </>
                          ) : (
                            <>
                              <FileText size={16} />
                              <span>{file.name}</span>
                              <span style={{ marginLeft: "auto", opacity: 0.7 }}>
                                {(file.size / 1024).toFixed(1)} KB
                              </span>
                            </>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                  {msg.data.isStreaming && (
                    <div className={styles.typingIndicator}>
                      <div className={styles.typingDot} />
                      <div className={styles.typingDot} />
                      <div className={styles.typingDot} />
                    </div>
                  )}
                </div>
              </div>
            ))}
        </div>

        <div className={styles.chatInputContainer}>
          <CreateChatInput
            value={inputValue}
            onChange={setInputValue}
            onSubmit={handleSendMessage}
            disabled={!isConnected || !iframeReady}
            loading={isUpdateInProgress}
            className={styles.chatInput}
            isChatMode={isChatMode}
            onChatModeToggle={setIsChatMode}
          />
        </div>
      </div>

      <div className={styles.resizeHandle} onMouseDown={() => setIsResizing(true)} />

      <div className={`${styles.mainContent} ${!!iframeUrl ? styles.hasIframe : ''} bg-card`}>
        {isConnected ? (
          <div className={styles.iframeContainer}>
            <div className={styles.urlBarContainer}>
              <button className={styles.iconButton}
                style={{ cursor: iframeUrl ? "pointer" : "not-allowed" }}
                onClick={iframeUrl ? refreshIframe : undefined}
                title="Refresh"
              >
                <RotateCcw size={16} />
              </button>
              <input className={styles.urlInput} value={iframeUrl || ""} readOnly />
              <a
                href={iframeUrl || undefined}
                target="_blank"
                rel="noopener noreferrer"
                style={{
                  display: "flex",
                  alignItems: "center",
                  pointerEvents: iframeUrl ? "auto" : "none",
                }}
                tabIndex={iframeUrl ? 0 : -1}
              >
                <ExternalLink size={16} />
              </a>
            </div>
            <div className={styles.iframeArea}>
              {currentView === "code" ? (
                isLoadingCode ? (
                  <div className={styles.iframeErrorContainer}>
                    <div className={styles.spinningIcon}>
                      <Loader2 size={64} />
                    </div>
                    <div className={styles.animatedText} style={{ marginTop: "24px" }}>
                      Loading project files...
                    </div>
                    <p style={{ marginTop: "12px", textAlign: "center" }}>
                      Please wait while we fetch your project files and folders.
                    </p>
                  </div>
                ) : (
                  <CodeViewer
                    files={projectFiles}
                    onFileChange={(path, content) => {
                      setProjectFiles(prev => ({
                        ...prev,
                        [path]: content
                      }));
                    }}
                    onSave={(files) => {
                      // Send updated files to backend
                      try {
                        console.log('Files being saved:', files);
                        console.log('File paths:', Object.keys(files));
                        console.log('File count:', Object.keys(files).length);

                        send(MessageType.SAVE_FILES, {
                          files: files,
                          session_id: sessionId,
                        });
                        console.log('Saving files to Docker:', Object.keys(files).length, 'files');
                      } catch (error) {
                        console.error('Failed to save files:', error);
                      }
                    }}
                  />
                )
              ) : (
                <>
                  {iframeError ? (
                    <div className={styles.iframeErrorContainer}>
                      <Heart size={64} />
                      <div className={styles.errorTitle} style={{ marginTop: "24px" }}>
                        Failed to load website
                      </div>
                      <div className={styles.errorText} style={{ marginTop: "12px", textAlign: "center" }}>
                        {iframeUrl} took too long to load or failed to respond.
                      </div>
                      <div className={styles.errorText} style={{ marginTop: "8px", textAlign: "center" }}>
                        This could be due to network issues or the website being
                        temporarily unavailable.
                      </div>
                    </div>
                  ) : !iframeUrl ? (
                    <div className={styles.iframeOverlay}>
                      <LoadingState />
                    </div>
                  ) : !iframeReady || isUpdateInProgress || !initCompleted ? (
                    <>
                      <div className={styles.iframeResponsiveWrapper}>
                        <iframe className={`${styles.websiteIframe} ${isResizing ? styles.isResizing : ''}`}
                          ref={iframeRef}
                          src={iframeUrl}
                          sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-modals"
                          allow="fullscreen"
                          referrerPolicy="no-referrer"
                          loading="lazy"
                          onLoad={handleIframeLoad}
                          onError={handleIframeError}
                          style={{
                            visibility:
                              iframeReady && !isUpdateInProgress
                                ? "visible"
                                : "hidden",
                            width:
                              typeof DEVICE_SPECS[selectedDevice].width === "number"
                                ? `${DEVICE_SPECS[selectedDevice].width}px`
                                : DEVICE_SPECS[selectedDevice].width,
                            height:
                              typeof DEVICE_SPECS[selectedDevice].height ===
                                "number"
                                ? `${DEVICE_SPECS[selectedDevice].height}px`
                                : DEVICE_SPECS[selectedDevice].height,
                            margin:
                              selectedDevice === "desktop" ? "0" : "24px auto",
                            display: "block",
                            borderRadius: selectedDevice === "desktop" ? 0 : 16,
                            boxShadow:
                              selectedDevice === "desktop"
                                ? "none"
                                : "0 2px 16px rgba(0,0,0,0.12)",
                            background: "#fff",
                            boxSizing: "border-box",
                          }}
                        />
                      </div>
                      <div className={styles.iframeOverlay}>
                        {isUpdateInProgress || (!iframeReady && !initCompleted) ? (
                          <UpdateInProgressState />
                        ) : (
                          <LoadingState />
                        )}
                      </div>
                    </>
                  ) : (
                    <div className={styles.iframeResponsiveWrapper}>
                      <iframe className={`${styles.websiteIframe} ${isResizing ? styles.isResizing : ''}`}
                        ref={iframeRef}
                        src={iframeUrl}
                        sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-modals"
                        allow="fullscreen"
                        referrerPolicy="no-referrer"
                        loading="lazy"
                        onLoad={handleIframeLoad}
                        onError={handleIframeError}
                        style={{
                          visibility:
                            iframeReady && !isUpdateInProgress
                              ? "visible"
                              : "hidden",
                          width:
                            typeof DEVICE_SPECS[selectedDevice].width === "number"
                              ? `${DEVICE_SPECS[selectedDevice].width}px`
                              : DEVICE_SPECS[selectedDevice].width,
                          height:
                            typeof DEVICE_SPECS[selectedDevice].height === "number"
                              ? `${DEVICE_SPECS[selectedDevice].height}px`
                              : DEVICE_SPECS[selectedDevice].height,
                          margin: selectedDevice === "desktop" ? "0" : "24px auto",
                          display: "block",
                          borderRadius: selectedDevice === "desktop" ? 0 : 16,
                          boxShadow:
                            selectedDevice === "desktop"
                              ? "none"
                              : "0 2px 16px rgba(0,0,0,0.12)",
                          background: "#fff",
                          boxSizing: "border-box",
                        }}
                      />
                    </div>
                  )}
                </>
              )}
            </div>
            <div className={styles.bottomBar}>
              <div className={styles.toggleGroup}>
                <button className={`${styles.toggleButton} ${currentView === "preview" ? styles.active : ''}`}
                  disabled={
                    !iframeUrl ||
                    !iframeReady ||
                    isUpdateInProgress ||
                    !initCompleted
                  }
                  onClick={() => setCurrentView("preview")}
                >
                  <Eye size={16} style={{ marginRight: '6px' }} />
                  Preview
                </button>
                <button className={`${styles.toggleButton} ${currentView === "code" ? styles.active : ''}`}
                  disabled={
                    !iframeUrl ||
                    !iframeReady ||
                    isUpdateInProgress ||
                    !initCompleted ||
                    isLoadingCode
                  }
                  onClick={() => setCurrentView("code")}
                >
                  {isLoadingCode && currentView === "code" ? (
                    <Loader2 size={16} style={{ marginRight: '6px', animation: 'spin 1s linear infinite' }} />
                  ) : (
                    <Code size={16} style={{ marginRight: '6px' }} />
                  )}
                  Code
                </button>
              </div>
              <div className={styles.deviceGroup}>
                <button className={`${styles.deviceButton} ${selectedDevice === "mobile" ? styles.active : ''}`}
                  disabled={
                    !iframeUrl ||
                    !iframeReady ||
                    isUpdateInProgress ||
                    !initCompleted
                  }
                  onClick={() => setSelectedDevice("mobile")}
                >
                  <PhoneIcon />
                </button>
                <button className={`${styles.deviceButton} ${selectedDevice === "tablet" ? styles.active : ''}`}
                  disabled={
                    !iframeUrl ||
                    !iframeReady ||
                    isUpdateInProgress ||
                    !initCompleted
                  }
                  onClick={() => setSelectedDevice("tablet")}
                >
                  <TabletIcon />
                </button>
                <button className={`${styles.deviceButton} ${selectedDevice === "desktop" ? styles.active : ''}`}
                  disabled={
                    !iframeUrl ||
                    !iframeReady ||
                    isUpdateInProgress ||
                    !initCompleted
                  }
                  onClick={() => setSelectedDevice("desktop")}
                >
                  <ComputerIcon />
                </button>
              </div>
              <div className={styles.actionButtonGroup}>
                <button className={styles.downloadButton}
                  disabled={
                    !iframeUrl ||
                    !iframeReady ||
                    isUpdateInProgress ||
                    !initCompleted ||
                    isDownloading ||
                    !sessionId
                  }
                  onClick={downloadProject}
                  title="Download project as ZIP"
                >
                  {isDownloading ? (
                    <Loader2 size={16} style={{ marginRight: '6px', animation: 'spin 1s linear infinite' }} />
                  ) : (
                    <Download size={16} style={{ marginRight: '6px' }} />
                  )}
                  {isDownloading ? 'Downloading...' : 'Download'}
                </button>
                {/* <button className={styles.deployButton}
                  disabled={
                    !iframeUrl ||
                    !iframeReady ||
                    isUpdateInProgress ||
                    !initCompleted
                  }
                >
                  Deploy
                </button> */}
              </div>
            </div>
          </div>
        ) : (
          <>
            <Heart size={64} />
            <div className={`${styles.connectTitle} text-muted-foreground`}
              style={{ marginTop: "24px" }}
            >
              Connect to start building
            </div>

            {error && (
              <div className={`${styles.errorMessage} text-destructive`}>
                <div className={styles.errorText}>Error: {error}</div>
              </div>
            )}

            <div className={styles.checklist}>
              <div className={styles.checklistItem}>
                <Play size={16} />
                <div className={styles.checklistText}>Connect to Workspace</div>
              </div>
              <div className={styles.checklistItem}>
                <Play size={16} />
                <div className={styles.checklistText}>Chat with AI in the sidebar</div>
              </div>
              <div className={styles.checklistItem}>
                <Play size={16} />
                <div className={styles.checklistText}>
                  Select specific elements to modify
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
};

export default Create;




