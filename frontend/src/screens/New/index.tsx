import React, { useState, useRef } from "react";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { useNavigate } from "react-router-dom";
import { ArrowUp, Paperclip, X, FileText } from "lucide-react";
import styles from "./NewScreen.module.scss";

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

const NewScreen: React.FC = () => {
  const [input, setInput] = useState("");
  const [attachedFiles, setAttachedFiles] = useState<AttachedFile[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();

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
    // Reset input
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const removeFile = (id: string) => {
    setAttachedFiles(prev => prev.filter(f => f.id !== id));
  };

  const handleStartBuilding = async () => {
    if (input.trim() || attachedFiles.length > 0) {
      const sessionId = generateUUID();
      
      // Convert files to base64 for transmission
      const fileData = await Promise.all(
        attachedFiles.map(async (attachedFile) => {
          return new Promise<any>((resolve) => {
            const reader = new FileReader();
            reader.onload = () => {
              resolve({
                id: attachedFile.id,
                name: attachedFile.file.name,
                type: attachedFile.file.type,
                size: attachedFile.file.size,
                data: reader.result,
                fileType: attachedFile.type
              });
            };
            reader.readAsDataURL(attachedFile.file);
          });
        })
      );

      navigate(`/create?session_id=${sessionId}`, {
        state: { 
          initialPrompt: input, 
          session_id: sessionId,
          attachedFiles: fileData
        },
      });
    }
  };

  return (
    <div className={`${styles.outer} flex flex-row items-center flex-1`}>
      <div className={`${styles.centerColumn} flex flex-col gap-8 flex-1`}>
        <div className={`${styles.logoTitleGroup} flex flex-col gap-2`}>
          <img src="src/assets/logo-without-text.png" />
          <h1 className="text-3xl mb-0 font-bold">Build with intelligence.</h1>
          <p className="text-xl font-normal opacity-70">
            From an idea to a live web app prototype
          </p>
        </div>
        <div className={styles.promptCard}>
          {attachedFiles.length > 0 && (
            <div className={styles.attachedFilesContainer}>
              {attachedFiles.map((file) => (
                <div key={file.id} className={styles.filePreview}>
                  {file.type === 'image' && file.preview ? (
                    <img className={styles.imagePreview} src={file.preview} alt={file.file.name} />
                  ) : (
                    <div className={styles.documentPreview}>
                      <FileText size={24} />
                      <span>{file.file.name}</span>
                    </div>
                  )}
                  <button className={styles.removeButton} onClick={() => removeFile(file.id)}>
                    <X size={16} />
                  </button>
                </div>
              ))}
            </div>
          )}
          <div className={styles.textareaWrapper}>
            <Textarea
              rows={10}
              placeholder="What do you want to build?"
              value={input}
              className="min-h-32"
              style={{ backgroundColor: "#1e1e1e" }}
              onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) =>
                setInput(e.target.value)
              }
              onKeyDown={(e: React.KeyboardEvent<HTMLTextAreaElement>) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleStartBuilding();
                }
              }}
            />
            <div className={styles.paperclipIcon} onClick={() => fileInputRef.current?.click()}>
              <Paperclip size={20} />
            </div>
            <div className={styles.runButton}>
              <Button onClick={handleStartBuilding} className="rounded-full w-12 h-12 shadow-md hover:rotate-90 hover:shadow-lg"><ArrowUp /></Button>
            </div>
          </div>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept="image/*,.pdf,.doc,.docx,.txt,.md"
            style={{ display: 'none' }}
            onChange={handleFileSelect}
          />
        </div>
      </div>
    </div>
  );
};

export default NewScreen;
