import React from "react";
import styles from "./CreateScreen.module.scss";

interface BottomBarProps {
  children: React.ReactNode;
}

const BottomBar: React.FC<BottomBarProps> = ({ children }) => (
  <div className={styles.bottomBar}>{children}</div>
);

export default BottomBar;
