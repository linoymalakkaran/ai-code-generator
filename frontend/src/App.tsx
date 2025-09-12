import "./App.css";

import { Route, Routes, useLocation } from "react-router-dom";

import NewScreen from "./screens/New";
import Create from "./screens/Create";
import Navbar from "./components/navbar";
import styles from "./App.module.scss";

const App: React.FC = () => {
  const location = useLocation();
  const isCreatePage = location.pathname === '/create';

  const handleLogin = () => {
    // TODO: Implement login logic
    console.log("Login clicked");
    // For demo purposes, you could navigate to a login page
    // navigate('/login');
  };

  const handleRegister = () => {
    // TODO: Implement register logic
    console.log("Register clicked");
    // For demo purposes, you could navigate to a register page
    // navigate('/register');
  };

  return (
    <div className={`${styles.container} bg-background`}>
      {!isCreatePage && (
        <Navbar
          logoSrc="/logo-without-text.png"
          appName="ADPorts Group Software Builder"
          onLogin={handleLogin}
          onRegister={handleRegister}
        />
      )}
      <div className={styles.contentContainer}>
        <Routes>
          <Route path="/" element={<NewScreen />} />
          <Route path="/create" element={<Create />} />
        </Routes>
      </div>
    </div>
  );
};

export default App;
