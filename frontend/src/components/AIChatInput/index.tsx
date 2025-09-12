import React, { useState, useRef, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { ArrowUp, Paperclip, X, FileText, Loader2, MessageCircle, Code } from "lucide-react";
import styles from "./AIChatInput.module.scss";

// Generate UUID v4
const generateUUID = (): string => {
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
        const r = (Math.random() * 16) | 0;
        const v = c === "x" ? r : (r & 0x3) | 0x8;
        return v.toString(16);
    });
};

export interface AttachedFile {
    id: string;
    file: File;
    type: 'image' | 'document';
    preview?: string;
    name: string;
    size: number;
}

export interface AIChatInputProps {
    placeholder?: string;
    value: string;
    onChange: (value: string) => void;
    onSubmit: (message: string, files?: AttachedFile[]) => void;
    disabled?: boolean;
    loading?: boolean;
    maxLength?: number;
    allowFileAttachment?: boolean;
    acceptedFileTypes?: string;
    maxFiles?: number;
    showCharacterCount?: boolean;
    autoFocus?: boolean;
    submitOnEnter?: boolean;
    className?: string;
    // Chat mode props
    showChatModeToggle?: boolean;
    isChatMode?: boolean;
    onChatModeToggle?: (isChatMode: boolean) => void;
}

export const AIChatInput: React.FC<AIChatInputProps> = ({
    placeholder = "Ask me anything...",
    value,
    onChange,
    onSubmit,
    disabled = false,
    loading = false,
    maxLength = 4000,
    allowFileAttachment = true,
    acceptedFileTypes = "image/*,.pdf,.doc,.docx,.txt,.md",
    maxFiles = 5,
    showCharacterCount = true,
    autoFocus = false,
    submitOnEnter = true,
    className = "",
    // Chat mode props
    showChatModeToggle = false,
    isChatMode = false,
    onChatModeToggle
}) => {
    const [attachedFiles, setAttachedFiles] = useState<AttachedFile[]>([]);
    const [isDragging, setIsDragging] = useState(false);
    const fileInputRef = useRef<HTMLInputElement>(null);
    const textareaRef = useRef<HTMLTextAreaElement>(null);

    const handleFileSelect = useCallback((files: FileList | null) => {
        if (!files || !allowFileAttachment) return;

        const newFiles: AttachedFile[] = [];
        const fileArray = Array.from(files).slice(0, maxFiles - attachedFiles.length);

        fileArray.forEach((file) => {
            const id = generateUUID();
            const isImage = file.type.startsWith('image/');

            const attachedFile: AttachedFile = {
                id,
                file,
                type: isImage ? 'image' : 'document',
                name: file.name,
                size: file.size,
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

            newFiles.push(attachedFile);
        });

        setAttachedFiles(prev => [...prev, ...newFiles]);

        // Reset input
        if (fileInputRef.current) {
            fileInputRef.current.value = '';
        }
    }, [allowFileAttachment, maxFiles, attachedFiles.length]);

    const handleFileInputChange = (event: React.ChangeEvent<HTMLInputElement>) => {
        handleFileSelect(event.target.files);
    };

    const removeFile = useCallback((id: string) => {
        setAttachedFiles(prev => prev.filter(f => f.id !== id));
    }, []);

    const handleSubmit = useCallback(() => {
        if ((value.trim() || attachedFiles.length > 0) && !disabled && !loading) {
            onSubmit(value, attachedFiles.length > 0 ? attachedFiles : undefined);
            setAttachedFiles([]); // Clear files after submit
        }
    }, [value, attachedFiles, disabled, loading, onSubmit]);

    const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
        if (submitOnEnter && e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            handleSubmit();
        }
    };

    const handleDragOver = (e: React.DragEvent) => {
        e.preventDefault();
        if (allowFileAttachment && !disabled) {
            setIsDragging(true);
        }
    };

    const handleDragLeave = (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(false);
    };

    const handleDrop = (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(false);
        if (allowFileAttachment && !disabled) {
            handleFileSelect(e.dataTransfer.files);
        }
    };

    const formatFileSize = (bytes: number): string => {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    };

    const canSubmit = (value.trim() || attachedFiles.length > 0) && !disabled && !loading;
    const remainingChars = maxLength - value.length;

    return (
        <div className={`${styles.container} ${className} ${isDragging ? styles.dragging : ''} p-1 border rounded-lg shadow-lg`}>
            {/* File Attachments */}
            {attachedFiles.length > 0 && (
                <div className={styles.attachedFilesContainer}>
                    {attachedFiles.map((file) => (
                        <div key={file.id} className={styles.filePreview}>
                            <div className={styles.fileContent}>
                                {file.type === 'image' && file.preview ? (
                                    <div className={styles.imagePreview}>
                                        <img src={file.preview} alt={file.name} />
                                    </div>
                                ) : (
                                    <div className={styles.documentPreview}>
                                        <FileText size={20} className={styles.fileIcon} />
                                    </div>
                                )}
                                <div className={styles.fileInfo}>
                                    <span className={styles.fileName}>{file.name}</span>
                                    <span className={styles.fileSize}>{formatFileSize(file.size)}</span>
                                </div>
                            </div>
                            <button
                                className={styles.removeButton}
                                onClick={() => removeFile(file.id)}
                                disabled={disabled}
                            >
                                <X size={14} />
                            </button>
                        </div>
                    ))}
                </div>
            )}

            {/* Main Input Area */}
            <div
                className={styles.inputContainer}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
            >
                <div className={styles.textareaWrapper}>
                    <Textarea
                        ref={textareaRef}
                        value={value}
                        onChange={(e) => onChange(e.target.value)}
                        onKeyDown={handleKeyDown}
                        placeholder={placeholder}
                        disabled={disabled}
                        maxLength={maxLength}
                        autoFocus={autoFocus}
                        className={styles.textarea}
                        rows={1}
                    />

                    {/* Drag overlay */}
                    {isDragging && (
                        <div className={styles.dragOverlay}>
                            <div className={styles.dragMessage}>
                                <Paperclip size={24} />
                                <span>Drop files here</span>
                            </div>
                        </div>
                    )}
                </div>


            </div>

            {/* Character Count */}
            {/* Action Buttons */}
            <div className="flex items-center justify-between p-3">

                {showCharacterCount && (
                    <div className={styles.footer}>
                        <span className={`${styles.charCount} ${remainingChars < 50 ? styles.warning : ''}`}>
                            {remainingChars} characters remaining
                        </span>
                    </div>
                )}
                <div className={styles.actionsContainer}>
                    {allowFileAttachment && (
                        <button
                            className={styles.attachButton}
                            onClick={() => fileInputRef.current?.click()}
                            disabled={disabled || attachedFiles.length >= maxFiles}
                            title="Attach files"
                        >
                            <Paperclip size={18} />
                        </button>
                    )}

                    {/* Chat Mode Toggle */}
                    {showChatModeToggle && (
                        <button
                            className={`${styles.attachButton} ${isChatMode ? styles.active : ''} gap-1 !w-[60px] !hover:bg-primary`}
                            onClick={() => onChatModeToggle?.(! isChatMode)}
                            disabled={disabled}
                            title={isChatMode ? "Switch to code generation mode" : "Switch to chat mode"}
                        >
                             <MessageCircle size={14} /> 
                             <span className="text-xs">Chat</span>
                        </button>
                    )}

                    <Button
                        onClick={handleSubmit}
                        disabled={!canSubmit}
                        className={styles.submitButton}
                        size="lg"
                    >
                        {loading ? (
                            <Loader2 size={18} className="animate-spin" />
                        ) : (
                            <ArrowUp size={18} />
                        )}
                    </Button>
                </div>
            </div>

            {/* Hidden File Input */}
            {allowFileAttachment && (
                <input
                    ref={fileInputRef}
                    type="file"
                    multiple
                    accept={acceptedFileTypes}
                    className={styles.hiddenInput}
                    onChange={handleFileInputChange}
                    disabled={disabled}
                />
            )}
        </div>
    );
};
