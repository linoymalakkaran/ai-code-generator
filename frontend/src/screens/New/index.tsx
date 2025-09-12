import React, { useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { LoginDialog } from "@/components/auth";
import { useNavigate } from "react-router-dom";
import { AIChatInput, type AttachedFile } from "@/components/AIChatInput";
import styles from "./NewScreen.module.scss";

// Generate UUID v4
const generateUUID = (): string => {
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
};

const NewScreen: React.FC = () => {
  const { user, loginWithEmail, loginWithAzure } = useAuth();
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const navigate = useNavigate();

  // Store pending submission if login required
  const [pending, setPending] = useState<{ message: string; files?: AttachedFile[] } | null>(null);
  const [showLogin, setShowLogin] = useState(false);
  const handleSubmit = async (message: string, files?: AttachedFile[]) => {
    if (!message.trim() && (!files || files.length === 0)) return;
    // If not authenticated, prompt login and save pending
    if (!user) {
      setPending({ message, files });
      setShowLogin(true);
      return;
    }
    setIsLoading(true);
    try {
      const sessionId = generateUUID();
      // Convert files to base64 for transmission if they exist
      let fileData: any[] = [];
      if (files && files.length > 0) {
        fileData = await Promise.all(
          files.map(async (attachedFile) => {
            return new Promise<any>((resolve) => {
              const reader = new FileReader();
              reader.onload = () => {
                resolve({
                  id: attachedFile.id,
                  name: attachedFile.name,
                  type: attachedFile.file.type,
                  size: attachedFile.size,
                  data: reader.result,
                  fileType: attachedFile.type
                });
              };
              reader.readAsDataURL(attachedFile.file);
            });
          })
        );
      }

      navigate(`/create?session_id=${sessionId}`, {
        state: {
          initialPrompt: message,
          session_id: sessionId,
          attachedFiles: fileData
        }
      });
    } catch (error) {
      console.error('Error processing submission:', error);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <>
      <LoginDialog
        open={showLogin}
        onOpenChange={setShowLogin}
        onLogin={async (email, password) => {
          await loginWithEmail(email, password);
          setShowLogin(false);
          if (pending) {
            handleSubmit(pending.message, pending.files);
            setPending(null);
          }
        }}
        onAzureLogin={async () => await loginWithAzure()}
      >
        {/* No trigger; controlled modal */}
        <div />
      </LoginDialog>
      <div className={`${styles.outer} flex flex-row items-center flex-1`}>
      <div className={`${styles.centerColumn} flex flex-col flex-1`}>
        <div className={`${styles.logoTitleGroup} flex flex-col gap-2`}>
          <img src="src/assets/logo-without-text.png" width={96} className="bg-primary p-2 rounded-lg" />
          <h1 className="text-3xl mb-0 font-bold text-primary">AD Ports Group - Software builder</h1>
          <p className="text-xl font-normal text-muted-foreground opacity-70">
            From an idea to a live web app prototype
          </p>
        </div>
        
        <div className={styles.chatContainer}>
          <AIChatInput
            placeholder="What do you want to build?"
            value={input}
            onChange={setInput}
            onSubmit={handleSubmit}
            loading={isLoading}
            allowFileAttachment={true}
            maxFiles={5}
            autoFocus={true}
            className={styles.chatInput}
          />
        </div>
      </div>
    </div>
  </>
  );
};

export default NewScreen;
