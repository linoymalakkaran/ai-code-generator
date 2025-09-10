import React, { useState, useRef } from "react";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import styled from "styled-components";
import { useNavigate } from "react-router-dom";
import { ArrowUp, Paperclip, X, Image, FileText } from "lucide-react";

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
    <Outer className="flex flex-row items-center flex-1">
      <CenterColumn className="flex flex-col gap-8 flex-1">
        <LogoTitleGroup className="flex flex-col gap-2">
          <img src="src/assets/logo-without-text.png" />
          <h1 className="text-3xl mb-0 font-bold">Build with intelligence.</h1>
          <p className="text-xl font-normal opacity-70">
            From an idea to a live web app prototype
          </p>
        </LogoTitleGroup>
        <PromptCard>
          {attachedFiles.length > 0 && (
            <AttachedFilesContainer>
              {attachedFiles.map((file) => (
                <FilePreview key={file.id}>
                  {file.type === 'image' && file.preview ? (
                    <ImagePreview src={file.preview} alt={file.file.name} />
                  ) : (
                    <DocumentPreview>
                      <FileText size={24} />
                      <span>{file.file.name}</span>
                    </DocumentPreview>
                  )}
                  <RemoveButton onClick={() => removeFile(file.id)}>
                    <X size={16} />
                  </RemoveButton>
                </FilePreview>
              ))}
            </AttachedFilesContainer>
          )}
          <TextareaWrapper>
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
            <PaperclipIcon onClick={() => fileInputRef.current?.click()}>
              <Paperclip size={20} />
            </PaperclipIcon>
            <RunButton>
              <Button onClick={handleStartBuilding} className="rounded-full w-12 h-12 shadow-md hover:rotate-90 hover:shadow-lg"><ArrowUp /></Button>
            </RunButton>
          </TextareaWrapper>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept="image/*,.pdf,.doc,.docx,.txt,.md"
            style={{ display: 'none' }}
            onChange={handleFileSelect}
          />
        </PromptCard>
      </CenterColumn>
    </Outer>
  );
};

export default NewScreen;

const Outer = styled.div`
  min-height: 100vh;
  width: 100vw;
  display: flex;
  flex-direction: row;
  align-items: center;
  background: url('src/assets/bg.jpg');
  position: relative;
  justify-content: center;
  &::before {
    position: absolute;
    top: 0;
    left: 0;
    content: "";
    background: rgba(0, 0, 0, 0.3);
    width: 100%;
    height: 100%;
    z-index: 1;
  }
`;

const CenterColumn = styled.div`
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 100%;
  max-width: 768px;
  margin: auto;
  z-index: 2;
  padding: 48px 32px;
  margin: 0 16px;
`;

const LogoTitleGroup = styled.div`
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 0px;
`;

const PromptCard = styled.div`
  border-radius: 22px;
  padding: 0px 0px 0px 0px;
  height: 150px;
  width: 100%;
  max-width: 768px;
  display: flex;
  flex-direction: column;
  align-items: stretch;
`;

const TextareaWrapper = styled.div`
  position: relative;
  width: 100%;
  min-height: 90px;
  display: flex;
  align-items: stretch;
  textarea {
      border-radius: 24px;
      padding: 24px;
      font-size: 1rem;
    }
`;
const PaperclipIcon = styled.div`
  position: absolute;
  left: 24px;
  bottom: 24px;
  z-index: 2;
  font-size: 20px;
  cursor: pointer;
  color: #9ca3af;
  transition: color 0.2s;
  
  &:hover {
    color: #6b7280;
  }
`;

const RunButton = styled.div`
  position: absolute;
  right: 16px;
  bottom: 16px;
  z-index: 2;
`;

const AttachedFilesContainer = styled.div`
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 16px;
  border-bottom: 1px solid #374151;
`;

const FilePreview = styled.div`
  position: relative;
  display: flex;
  align-items: center;
  background: #374151;
  border-radius: 8px;
  padding: 8px;
  max-width: 200px;
`;

const ImagePreview = styled.img`
  width: 40px;
  height: 40px;
  object-fit: cover;
  border-radius: 4px;
  margin-right: 8px;
`;

const DocumentPreview = styled.div`
  display: flex;
  align-items: center;
  gap: 8px;
  color: #d1d5db;
  
  span {
    font-size: 12px;
    max-width: 120px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
`;

const RemoveButton = styled.button`
  position: absolute;
  top: -4px;
  right: -4px;
  background: #ef4444;
  border: none;
  border-radius: 50%;
  width: 20px;
  height: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: white;
  
  &:hover {
    background: #dc2626;
  }
`;
