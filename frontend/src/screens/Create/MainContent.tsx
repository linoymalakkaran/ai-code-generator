import React from "react";
import styles from "./CreateScreen.module.scss";

interface MainContentProps {
  children: React.ReactNode;
  hasIframe: boolean;
}

const MainContent: React.FC<MainContentProps> = ({ children, hasIframe }) => (
  <div className={`${styles.mainContent} ${hasIframe ? styles.hasIframe : ''} bg-card`}>
    {children}
  </div>
);

export default MainContent;
