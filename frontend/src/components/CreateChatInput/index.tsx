import React from "react";
import { AIChatInput, type AttachedFile } from "@/components/AIChatInput";

interface CreateChatInputProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (message: string, files?: AttachedFile[]) => void;
  disabled?: boolean;
  loading?: boolean;
  className?: string;
  // Chat mode props
  isChatMode?: boolean;
  onChatModeToggle?: (isChatMode: boolean) => void;
}

export const CreateChatInput: React.FC<CreateChatInputProps> = ({
  value,
  onChange,
  onSubmit,
  disabled = false,
  loading = false,
  className = "",
  // Chat mode props
  isChatMode = false,
  onChatModeToggle,
}) => {
  return (
    <AIChatInput
      placeholder="Tell me what you'd like to change or add..."
      value={value}
      onChange={onChange}
      onSubmit={onSubmit}
      disabled={disabled}
      loading={loading}
      allowFileAttachment={true}
      maxFiles={3}
      showCharacterCount={true}
      submitOnEnter={true}
      className={className}
      // Chat mode props
      showChatModeToggle={true}
      isChatMode={isChatMode}
      onChatModeToggle={onChatModeToggle}
    />
  );
};
