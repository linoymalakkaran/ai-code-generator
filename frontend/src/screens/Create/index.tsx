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
  ArrowUp,
  FileText,
  Image as ImageIcon,
  Paperclip,
  X,
} from "lucide-react";
import { MessageType, Sender } from "../../types/messages";
import { useCallback, useEffect, useRef, useState } from "react";

import { APP_CONFIG } from "../../config/app";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { Message } from "../../types/messages";
import styled from "styled-components";
import { useLocation, useSearchParams } from "react-router-dom";
import { useMessageBus } from "../../hooks/useMessageBus";
import { CodeViewer } from "@/components/CodeViewer";
import { Textarea } from "@/components/ui/textarea";

const DEVICE_SPECS = {
  mobile: { width: 390, height: 844 },
  tablet: { width: 768, height: 1024 },
  desktop: { width: "100%", height: "100%" },
};

// Generate UUID v4
const generateUUID = (): string => {
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
};

interface AttachedFile {
  id: string;
  file: File;
  type: 'image' | 'document';
  preview?: string;
}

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
  const [attachedFiles, setAttachedFiles] = useState<AttachedFile[]>([]);
  const chatHistoryRef = useRef<HTMLDivElement>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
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

  const handleFileSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = event.target.files;
    if (files) {
      Array.from(files).forEach((file) => {
        const id = generateUUID();
        const isImage = file.type.startsWith('image/');
        
        const attachedFile: AttachedFile = {
          id,
          file,
          type: isImage ? 'image' : 'document'
        };

        // Create preview for images
        if (isImage) {
          const reader = new FileReader();
          reader.onload = (e) => {
            setAttachedFiles(prev => prev.map(f => 
              f.id === id ? { ...f, preview: e.target?.result as string } : f
            ));
          };
          reader.readAsDataURL(file);
        }

        setAttachedFiles(prev => [...prev, attachedFile]);
      });
    }
    
    // Reset the input so the same file can be selected again
    if (event.target) {
      event.target.value = '';
    }
  };

  const removeFile = (id: string) => {
    setAttachedFiles(prev => prev.filter(f => f.id !== id));
  };

  const convertFilesToBase64 = async (files: AttachedFile[]): Promise<any[]> => {
    const promises = files.map(attachedFile => {
      return new Promise((resolve) => {
        const reader = new FileReader();
        reader.onload = () => {
          const base64String = reader.result as string;
          // Remove the data:mime/type;base64, prefix
          const base64Data = base64String.split(',')[1];
          
          resolve({
            name: attachedFile.file.name,
            type: attachedFile.file.type,
            size: attachedFile.file.size,
            data: base64Data
          });
        };
        reader.readAsDataURL(attachedFile.file);
      });
    });
    
    return Promise.all(promises);
  };

  const handleSendMessage = async () => {
    if (inputValue.trim() || attachedFiles.length > 0) {
      // Convert attached files to base64
      const base64Files = await convertFilesToBase64(attachedFiles);
      
      // Send message with attached files
      send(MessageType.USER, { 
        text: inputValue,
        attached_files: base64Files
      });
      
      setInputValue("");
      setAttachedFiles([]);
      
      setMessages((prev) => [
        ...prev,
        {
          type: MessageType.USER,
          timestamp: Date.now(),
          data: {
            text: inputValue,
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
    <IframeErrorContainer>
      <SpinningIcon>
        <Loader2 size={64} />
      </SpinningIcon>
      <AnimatedText style={{ marginTop: "24px" }}>
        Connecting to Workspace...
      </AnimatedText>
      <p style={{ marginTop: "12px", textAlign: "center" }}>
        Please wait while we setup your workspace and load the website.
      </p>
    </IframeErrorContainer>
  );

  const UpdateInProgressState = () => (
    <IframeErrorContainer>
      <SpinningIcon>
        <Loader2 size={64} />
      </SpinningIcon>
      <AnimatedText style={{ marginTop: "24px" }}>
        Updating Workspace...
      </AnimatedText>
      <p style={{ marginTop: "12px", textAlign: "center" }}>
        Please wait while we apply your changes to the website.
      </p>
    </IframeErrorContainer>
  );

  return (
    <PageContainer>
      <Sidebar style={{ width: `${sidebarWidth}px` }}>
        <AppHeader className="pb-4 px-0 border-b border-border">
          <div className="flex flex-row items-center gap-2">
            <img src="src/assets/logo-without-text.png" width='40' />
            <div>
              <h5>Building project mode</h5>
              <p className="text-xs opacity-70">Previewing last saved version</p>
            </div>
          </div>
        </AppHeader>

        <ChatHistory ref={chatHistoryRef}>
          {messages
            .filter(
              (msg) =>
                msg.data.text &&
                typeof msg.data.text === "string" &&
                msg.data.text.trim()
            )
            .sort((a, b) => (a.timestamp || 0) - (b.timestamp || 0))
            .map((msg, index) => (
              <MessageContainer
                key={msg.id || `msg-${index}-${msg.timestamp || Date.now()}`}
                isUser={msg.data.sender === Sender.USER}
              >
                <MessageBubble
                  isUser={msg.data.sender === Sender.USER}
                  className="border w-full bg-muted-foreground/10 rounded-md text-sm text-muted-foreground"
                >
                  <p
                    style={{
                      whiteSpace: "pre-wrap",
                      wordBreak: "break-word",
                      color:
                        msg.data.sender === Sender.USER ? "white" : "gray12",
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
                            backgroundColor: msg.data.sender === Sender.USER ? "rgba(255,255,255,0.1)" : "rgba(0,0,0,0.1)",
                            borderRadius: "4px",
                            fontSize: "12px",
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
                    <TypingIndicator>
                      <TypingDot />
                      <TypingDot />
                      <TypingDot />
                    </TypingIndicator>
                  )}
                </MessageBubble>
              </MessageContainer>
            ))}
        </ChatHistory>

        <ChatInputContainer>
          {/* Attached Files Preview */}
          {attachedFiles.length > 0 && (
            <div style={{ 
              padding: "8px", 
              borderBottom: "1px solid #e2e8f0",
              maxHeight: "150px",
              overflowY: "auto"
            }}>
              {attachedFiles.map(file => (
                <div
                  key={file.id}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: "8px",
                    padding: "4px 8px",
                    backgroundColor: "#f8fafc",
                    borderRadius: "4px",
                    marginBottom: "4px",
                    fontSize: "12px",
                  }}
                >
                  {file.type === 'image' ? (
                    <>
                      <ImageIcon size={16} />
                      <span>{file.file.name}</span>
                      {file.preview && (
                        <img
                          src={file.preview}
                          alt={file.file.name}
                          style={{
                            width: "32px",
                            height: "32px",
                            objectFit: "cover",
                            borderRadius: "4px",
                            marginLeft: "auto",
                          }}
                        />
                      )}
                    </>
                  ) : (
                    <>
                      <FileText size={16} />
                      <span>{file.file.name}</span>
                      <span style={{ marginLeft: "auto", opacity: 0.7 }}>
                        {(file.file.size / 1024).toFixed(1)} KB
                      </span>
                    </>
                  )}
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => removeFile(file.id)}
                    style={{ padding: "2px", height: "auto", minHeight: "auto" }}
                  >
                    <X size={12} />
                  </Button>
                </div>
              ))}
            </div>
          )}
          
          <div style={{ position: "relative" }}>
            <Textarea
              className="h-24"
              placeholder="Ask ADP0 to edit or create"
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && (e.preventDefault(), handleSendMessage())}
              disabled={!isConnected || !iframeReady}
              style={{ paddingRight: "80px" }}
            />
            
            {/* File input */}
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleFileSelect}
              multiple
              accept="image/*,.pdf,.doc,.docx,.txt"
              style={{ display: "none" }}
            />
            
            {/* Attachment button */}
            <Button
              variant="ghost"
              className="absolute right-14 bottom-4 rounded-full w-10 h-10 shadow-md hover:shadow-lg"
              onClick={() => fileInputRef.current?.click()}
              disabled={!isConnected || !iframeReady}
            >
              <Paperclip size={16} />
            </Button>
            
            {/* Send button */}
            <Button
              className="absolute right-2 bottom-4 rounded-full w-10 h-10 shadow-md hover:shadow-lg"
              onClick={handleSendMessage}
              disabled={!isConnected || !iframeReady || (!inputValue.trim() && attachedFiles.length === 0)}
            >
              <ArrowUp />
            </Button>
          </div>
        </ChatInputContainer>
      </Sidebar>

      <ResizeHandle onMouseDown={() => setIsResizing(true)} />

      <MainContent hasIframe={!!iframeUrl} className="bg-card">
        {isConnected ? (
          <IframeContainer>
            <UrlBarContainer>
              <IconButton
                style={{ cursor: iframeUrl ? "pointer" : "not-allowed" }}
                onClick={iframeUrl ? refreshIframe : undefined}
                title="Refresh"
              >
                <RotateCcw size={16} />
              </IconButton>
              <UrlInput value={iframeUrl || ""} readOnly />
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
            </UrlBarContainer>
            <IframeArea>
              {currentView === "code" ? (
                isLoadingCode ? (
                  <IframeErrorContainer>
                    <SpinningIcon>
                      <Loader2 size={64} />
                    </SpinningIcon>
                    <AnimatedText style={{ marginTop: "24px" }}>
                      Loading project files...
                    </AnimatedText>
                    <p style={{ marginTop: "12px", textAlign: "center" }}>
                      Please wait while we fetch your project files and folders.
                    </p>
                  </IframeErrorContainer>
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
                    <IframeErrorContainer>
                      <Heart size={64} />
                      <ErrorTitle style={{ marginTop: "24px" }}>
                        Failed to load website
                      </ErrorTitle>
                      <ErrorText style={{ marginTop: "12px", textAlign: "center" }}>
                        {iframeUrl} took too long to load or failed to respond.
                      </ErrorText>
                      <ErrorText style={{ marginTop: "8px", textAlign: "center" }}>
                        This could be due to network issues or the website being
                        temporarily unavailable.
                      </ErrorText>
                    </IframeErrorContainer>
                  ) : !iframeUrl ? (
                    <IframeOverlay>
                      <LoadingState />
                    </IframeOverlay>
                  ) : !iframeReady || isUpdateInProgress || !initCompleted ? (
                    <>
                      <IframeResponsiveWrapper>
                        <WebsiteIframe
                          ref={iframeRef}
                          src={iframeUrl}
                          sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-modals"
                          allow="fullscreen"
                          referrerPolicy="no-referrer"
                          loading="lazy"
                          isResizing={isResizing}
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
                      </IframeResponsiveWrapper>
                      <IframeOverlay>
                        {isUpdateInProgress || (!iframeReady && !initCompleted) ? (
                          <UpdateInProgressState />
                        ) : (
                          <LoadingState />
                        )}
                      </IframeOverlay>
                    </>
                  ) : (
                    <IframeResponsiveWrapper>
                      <WebsiteIframe
                        ref={iframeRef}
                        src={iframeUrl}
                        sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-modals"
                        allow="fullscreen"
                        referrerPolicy="no-referrer"
                        loading="lazy"
                        isResizing={isResizing}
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
                    </IframeResponsiveWrapper>
                  )}
                </>
              )}
            </IframeArea>
            <BottomBar>
              <ToggleGroup>
                <ToggleButton
                  active={currentView === "preview"}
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
                </ToggleButton>
                <ToggleButton
                  active={currentView === "code"}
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
                </ToggleButton>
              </ToggleGroup>
              <DeviceGroup>
                <DeviceButton
                  active={selectedDevice === "mobile"}
                  disabled={
                    !iframeUrl ||
                    !iframeReady ||
                    isUpdateInProgress ||
                    !initCompleted
                  }
                  onClick={() => setSelectedDevice("mobile")}
                >
                  <PhoneIcon />
                </DeviceButton>
                <DeviceButton
                  active={selectedDevice === "tablet"}
                  disabled={
                    !iframeUrl ||
                    !iframeReady ||
                    isUpdateInProgress ||
                    !initCompleted
                  }
                  onClick={() => setSelectedDevice("tablet")}
                >
                  <TabletIcon />
                </DeviceButton>
                <DeviceButton
                  active={selectedDevice === "desktop"}
                  disabled={
                    !iframeUrl ||
                    !iframeReady ||
                    isUpdateInProgress ||
                    !initCompleted
                  }
                  onClick={() => setSelectedDevice("desktop")}
                >
                  <ComputerIcon />
                </DeviceButton>
              </DeviceGroup>
              <ActionButtonGroup>
                <DownloadButton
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
                </DownloadButton>
                {/* <DeployButton
                  disabled={
                    !iframeUrl ||
                    !iframeReady ||
                    isUpdateInProgress ||
                    !initCompleted
                  }
                >
                  Deploy
                </DeployButton> */}
              </ActionButtonGroup>
            </BottomBar>
          </IframeContainer>
        ) : (
          <>
            <Heart size={64} />
            <ConnectTitle
              style={{ marginTop: "24px" }}
              className="text-muted-foreground"
            >
              Connect to start building
            </ConnectTitle>

            {error && (
              <ErrorMessage className="text-destructive">
                <ErrorText>Error: {error}</ErrorText>
              </ErrorMessage>
            )}

            <Checklist>
              <ChecklistItem>
                <Play size={16} />
                <ChecklistText>Connect to Workspace</ChecklistText>
              </ChecklistItem>
              <ChecklistItem>
                <Play size={16} />
                <ChecklistText>Chat with AI in the sidebar</ChecklistText>
              </ChecklistItem>
              <ChecklistItem>
                <Play size={16} />
                <ChecklistText>
                  Select specific elements to modify
                </ChecklistText>
              </ChecklistItem>
            </Checklist>
          </>
        )}
      </MainContent>
    </PageContainer>
  );
};

export default Create;

const PageContainer = styled.div`
  display: flex;
  flex-direction: row;
  width: 100%;
  height: 100%;
`;

const Sidebar = styled.div`
  padding: 24px;
  display: flex;
  flex-direction: column;
  color: white;
  gap: 24px;
`;

const MainContent = styled.div<{ hasIframe: boolean }>`
  flex-grow: 1;
  display: flex;
  flex-direction: column;
  align-items: ${({ hasIframe }) => (hasIframe ? "stretch" : "center")};
  justify-content: ${({ hasIframe }) => (hasIframe ? "stretch" : "center")};
  gap: ${({ hasIframe }) => (hasIframe ? "0" : "24px")};
`;

const Checklist = styled.div`
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 48px;
`;

const ChecklistItem = styled.div`
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
`;

const AppHeader = styled.div`
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
`;

const ChatHistory = styled.div`
  display: flex;
  flex-direction: column;
  gap: 10px;
  overflow-y: auto;
  flex-grow: 1;
`;

const MessageContainer = styled.div<{ isUser: boolean }>`
  display: flex;
  flex-direction: row;
  justify-content: ${({ isUser }) => (isUser ? "flex-end" : "flex-start")};
`;

const MessageBubble = styled.div<{ isUser: boolean }>`
  padding: 12px;
  border-radius: 8px;
  max-width: 70%;
`;

const ChatInputContainer = styled.div`
  margin-top: auto;
  display: flex;
  flex-direction: row;
  gap: 8px;
  position: relative;
`;

const ErrorMessage = styled.div`
  border: 1px solid #f87171;
  border-radius: 6px;
  padding: 12px;
  margin-top: 16px;
`;

const TypingIndicator = styled.div`
  display: flex;
  gap: 4px;
  margin-top: 8px;
  justify-content: flex-start;
`;

const TypingDot = styled.div`
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: #9ca3af;
  animation: typing 1.4s infinite ease-in-out;

  &:nth-child(1) {
    animation-delay: -0.32s;
  }

  &:nth-child(2) {
    animation-delay: -0.16s;
  }

  @keyframes typing {
    0%,
    80%,
    100% {
      transform: scale(0.8);
      opacity: 0.5;
    }
    40% {
      transform: scale(1);
      opacity: 1;
    }
  }
`;

const ResizeHandle = styled.div`
  width: 2px;
  cursor: col-resize;
  background: rgb(30, 30, 30);
  margin: 0px 4px;
  transition: background-color 0.2s ease;

  &:hover {
    background-color: #9ca3af;
  }

  &:active {
    background-color: #3b82f6;
  }
`;

const IframeContainer = styled.div`
  position: relative;
  width: 100%;
  height: 100%;
  overflow: auto;
`;

const IframeArea = styled.div`
  position: relative;
  width: 100%;
  height: calc(100% - 56px - 40px); /* subtract bottom bar and url bar height */
  min-height: 0;
  padding: 0;
  margin: 0;
  box-sizing: border-box;
`;

const IframeResponsiveWrapper = styled.div`
  width: 100%;
  height: 100%;
  overflow: auto;
  display: flex;
  align-items: center;
  justify-content: center;

  & > iframe {
    max-width: 100%;
    max-height: 100%;
  }
`;

const WebsiteIframe = styled.iframe<{ isResizing: boolean }>`
  width: 100%;
  height: 100%;
  border: none;
  pointer-events: ${({ isResizing }) => (isResizing ? "none" : "auto")};
  display: block;
  box-sizing: border-box;
`;

const IframeErrorContainer = styled.div`
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 24px;
`;

const IframeOverlay = styled.div`
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  z-index: 2;
`;

const SpinningIcon = styled.div`
  animation: spin 1s linear infinite;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #9ca3af;

  @keyframes spin {
    from {
      transform: rotate(0deg);
    }
    to {
      transform: rotate(360deg);
    }
  }
`;

const IconButton = styled.button`
  background: none;
  border: none;
  color: #c7c7c7;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 4px;
  border-radius: 4px;
  cursor: pointer;

  &:hover {
    background-color: #f8f9fa;
  }
`;

const AnimatedText = styled.div`
  font-size: 18px;
  font-weight: 500;
  color: #374151;
  animation: pulse 1.5s infinite;

  @keyframes pulse {
    0% {
      opacity: 1;
    }
    50% {
      opacity: 0.5;
    }
    100% {
      opacity: 1;
    }
  }
`;

const ErrorTitle = styled.div`
  font-size: 18px;
  font-weight: 500;
  color: #374151;
`;

const ErrorText = styled.div`
  font-size: 14px;
`;

const ConnectTitle = styled.div`
  font-size: 18px;
  font-weight: 500;
`;

const ChecklistText = styled.div`
  font-size: 14px;
  color: #6b7280;
`;

const UrlBarContainer = styled.div`
  display: flex;
  align-items: center;
  background: rgb(30, 30, 30);
  padding: 6px 12px;
  gap: 8px;
`;

const UrlInput = styled.input`
  flex: 1;
  background: #f1f3f5;
  border: none;
  color: #374151;
  border-radius: 4px;
  padding: 4px 8px;
  font-size: 14px;
  outline: none;
`;

const BottomBar = styled.div`
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: rgb(30, 30, 30);
  padding: 0 24px;
  height: 56px;
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 3;
`;

const ToggleGroup = styled.div`
  display: flex;
  gap: 8px;
  align-items: center;
`;

const ToggleButton = styled.button<{ active?: boolean }>`
  background: ${({ active }) => (active ? "#f8f9fa" : "#e9ecef")};
  color: ${({ active, disabled }) =>
    disabled ? "#9ca3af" : active ? "#1f2937" : "#6b7280"};
  display: flex;
  border: 1px solid #d1d5db;
  border-radius: 6px;
  padding: 6px 18px;
  font-size: 15px;
  font-weight: 500;
  height: 40px;
  border-radius: 30px;
  align-items: center;
  cursor: ${({ disabled }) => (disabled ? "not-allowed" : "pointer")};
  transition: background 0.15s, color 0.15s;
  &:hover:not(:disabled) {
    background: #e5e7eb;
  }
`;

const DeviceGroup = styled.div`
  display: flex;
  gap: 8px;
`;

const DeviceButton = styled.button<{ active?: boolean }>`
  background: ${({ active }) => (active ? "#e9ecef" : "transparent")};
  color: ${({ active, disabled }) =>
    disabled ? "#9ca3af" : active ? "white" : "#6b7280"};
  border: 1px solid #d1d5db;
  border-radius: 6px;
  font-size: 14px;
  font-weight: 500;
  cursor: ${({ disabled }) => (disabled ? "not-allowed" : "pointer")};
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: transparent;
  color: #fff;
  transition: background 0.15s, color 0.15s;
  svg {
    width: 20px;
    height: 20px;
  }
  &:hover:not(:disabled) {
    background: #0a0a0a;
    color: white;
  }
`;

const DeployButton = styled.button`
  background: #7c3aed;
  color: white;
  border: none;
  border-radius: 6px;
  padding: 8px 28px;
  font-size: 15px;
  font-weight: 600;
  cursor: ${({ disabled }) => (disabled ? "not-allowed" : "pointer")};
  transition: background 0.15s;
  opacity: ${({ disabled }) => (disabled ? 0.6 : 1)};
  &:hover:not(:disabled) {
    background: #6d28d9;
  }
`;

const ActionButtonGroup = styled.div`
  display: flex;
  gap: 12px;
  align-items: center;
`;

const DownloadButton = styled.button`
  background: #059669;
  color: white;
  border: none;
  border-radius: 6px;
  padding: 8px 20px;
  font-size: 15px;
  font-weight: 600;
  cursor: ${({ disabled }) => (disabled ? "not-allowed" : "pointer")};
  transition: background 0.15s;
  opacity: ${({ disabled }) => (disabled ? 0.6 : 1)};
  display: flex;
  align-items: center;
  &:hover:not(:disabled) {
    background: #047857;
  }
`;
