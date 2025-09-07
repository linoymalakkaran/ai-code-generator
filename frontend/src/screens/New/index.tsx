import React, { useState } from "react";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import styled from "styled-components";
import { useNavigate } from "react-router-dom";

// Generate UUID v4
const generateUUID = (): string => {
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
};

const NewScreen: React.FC = () => {
  const [input, setInput] = useState("");
  const navigate = useNavigate();

  const handleStartBuilding = () => {
    if (input.trim()) {
      const sessionId = generateUUID();
      navigate(`/create?session_id=${sessionId}`, {
        state: { initialPrompt: input, session_id: sessionId },
      });
    }
  };

  return (
    <Outer className="flex flex-row items-center flex-1">
      <CenterColumn className="flex flex-col gap-8 flex-1">
        <LogoTitleGroup className="flex flex-col gap-2">
          <img src="src/assets/logo.png" />
          <h1 className="text-4xl font-bold">What do you want build?</h1>
          <p className="text-xl font-normal opacity-70">
            Build your next web app with AI.
          </p>
        </LogoTitleGroup>
        <PromptCard>
          <TextareaWrapper>
            <PaperclipIcon />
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
            <RunButton>
              <Button onClick={handleStartBuilding}>Start Building</Button>
            </RunButton>
          </TextareaWrapper>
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
  background: rgba(255, 255, 255, 0.1);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 24px;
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
  left: 14px;
  bottom: 16px;
  z-index: 2;
  font-size: 20px;
`;

const RunButton = styled.div`
  position: absolute;
  right: 16px;
  bottom: 16px;
  z-index: 2;
`;
