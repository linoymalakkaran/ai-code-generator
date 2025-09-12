import React from "react";
import styles from "./CreateScreen.module.scss";

interface IframeAreaProps {
  children: React.ReactNode;
}

const IframeArea: React.FC<IframeAreaProps> = ({ children }) => (
  <div className={styles.iframeArea}>{children}</div>
);

export default IframeArea;
