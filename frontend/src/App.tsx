import "./App.css";

import { Route, Routes, useLocation } from "react-router-dom";

import NewScreen from "./screens/New";
import Create from "./screens/Create";
import Sessions from "./screens/Sessions";
import Navbar from "./components/navbar";
import PrivateRoute from './components/PrivateRoute';
import AuthCallback from './components/auth/AuthCallback';
import { useAuth } from './context/AuthContext';
import { Toaster } from './components/ui/toaster';
import styles from "./App.module.scss";

const App: React.FC = () => {
  const { loginWithEmail, registerWithEmail, loginWithAzure } = useAuth();
  const location = useLocation();
  const isCreatePage = location.pathname === '/create';

  return (
    <div className={`${styles.container} bg-background`}>
      {!isCreatePage && (
        <Navbar
          logoSrc="/logo-without-text.png"
          appName="ADPorts Group Software Builder"
          onLogin={loginWithEmail}
          onAzureLogin={loginWithAzure}
          onRegister={registerWithEmail}
        />
      )}
      <div className={styles.contentContainer}>
        <Routes>
          <Route
            path="/"
            element={
              <NewScreen />
            }
          />
          <Route
            path="/auth/callback"
            element={
              <AuthCallback />
            }
          />
          <Route
            path="/create"
            element={
              <PrivateRoute>
                <Create />
              </PrivateRoute>
            }
          />
          <Route
            path="/sessions"
            element={
              <PrivateRoute>
                <Sessions />
              </PrivateRoute>
            }
          />
        </Routes>
      </div>
      <Toaster />
    </div>
  );
};

export default App;
