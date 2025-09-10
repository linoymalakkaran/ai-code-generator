import React from "react";
import { AIChatInput, type AttachedFile } from "@/components/AIChatInput";

interface CreateChatInputProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (message: string, files?: AttachedFile[]) => void;
  disabled?: boolean;
  loading?: boolean;
  className?: string;
}

export const CreateChatInput: React.FC<CreateChatInputProps> = ({
  value,
  onChange,
  onSubmit,
  disabled = false,
  loading = false,
  className = "",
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
    />
  );
};
