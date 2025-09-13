import React, { createContext, useState, useEffect, useContext } from 'react';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

interface AuthContextValue {
  user: any;
  loginWithEmail: (email: string, password: string) => Promise<void>;
  registerWithEmail: (name: string, email: string, password: string) => Promise<void>;
  loginWithAzure: () => Promise<void>;
  signOut: () => Promise<void>;
  getToken: () => string | null;
}


const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<any>(null);

  useEffect(() => {
    // Check for stored access token on mount
    const token = localStorage.getItem('access_token');
    if (token) {
      // Validate token with backend and get user info
      fetch(`${API_BASE_URL}/api/auth/me`, {
        headers: { 'Authorization': `Bearer ${token}` }
      })
      .then(response => {
        if (response.ok) {
          return response.json();
        } else {
          // Token invalid, remove it
          localStorage.removeItem('access_token');
          return null;
        }
      })
      .then(data => {
        if (data?.user) {
          setUser(data.user);
        }
      })
      .catch(() => {
        // Error validating token, remove it
        localStorage.removeItem('access_token');
      });
    }
  }, []);

  const loginWithEmail = async (email: string, password: string) => {
    const response = await fetch(`${API_BASE_URL}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password })
    });
    
    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || 'Login failed');
    }
    
    const data = await response.json();
    // Store the access token
    localStorage.setItem('access_token', data.access_token);
    setUser(data.user);
  };

  /**
   * Register a new user: name, email, password
   */
  const registerWithEmail = async (name: string, email: string, password: string) => {
    const response = await fetch(`${API_BASE_URL}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, email, password })
    });
    
    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || 'Registration failed');
    }
    
    const data = await response.json();
    if (data.session?.access_token) {
      localStorage.setItem('access_token', data.session.access_token);
      setUser(data.user);
    }
  };

  const loginWithAzure = async () => {
    const response = await fetch(`${API_BASE_URL}/api/auth/oauth`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ provider: 'azure' })
    });
    
    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || 'Azure login failed');
    }
    
    const data = await response.json();
    if (data.url) window.location.href = data.url;
  };

  const signOut = async () => {
    // Remove stored token and clear user state
    localStorage.removeItem('access_token');
    setUser(null);
    
    // Optionally call backend logout endpoint
    try {
      await fetch(`${API_BASE_URL}/api/auth/logout`, {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${localStorage.getItem('access_token')}` }
      });
    } catch (error) {
      // Ignore logout endpoint errors since we're already clearing local state
      console.log('Logout endpoint error (ignored):', error);
    }
  };

  const getToken = (): string | null => {
    return localStorage.getItem('access_token');
  };

  return (
    <AuthContext.Provider value={{ user, loginWithEmail, registerWithEmail, loginWithAzure, signOut, getToken }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = (): AuthContextValue => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
};