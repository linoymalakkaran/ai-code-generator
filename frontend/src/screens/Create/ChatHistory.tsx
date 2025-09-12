import React from "react";
import { Sender, MessageType } from "../../types/messages";
import styles from "./CreateScreen.module.scss";
import { Heart, Image as ImageIcon, FileText, Loader2 } from "lucide-react";

interface ChatHistoryProps {
  messages: any[];
  chatHistoryRef: React.RefObject<HTMLDivElement>;
}

const ChatHistory: React.FC<ChatHistoryProps> = ({ messages, chatHistoryRef }) => (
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
          <div className={styles.messageBubble}>
            <p style={{ whiteSpace: "pre-wrap", wordBreak: "break-word", margin: 0, fontSize: "14px" }}>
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
                      backgroundColor: msg.data.sender === Sender.USER ? "hsl(var(--primary) / 0.1)" : "hsl(var(--muted) / 0.5)",
                      borderRadius: "4px",
                      fontSize: "12px",
                      border: `1px solid ${msg.data.sender === Sender.USER ? "hsl(var(--primary) / 0.2)" : "hsl(var(--border))"}`,
                    }}
                  >
                    {file.type.startsWith("image/") ? (
                      <>
                        <ImageIcon size={16} />
                        <span>{file.name}</span>
                        <img
                          src={`data:${file.type};base64,${file.data}`}
                          alt={file.name}
                          style={{ maxWidth: "100px", maxHeight: "100px", objectFit: "cover", borderRadius: "4px", marginLeft: "auto" }}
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
);

export default ChatHistory;
