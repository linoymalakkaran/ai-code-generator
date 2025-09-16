import React, { createContext, useState, useEffect, useContext } from 'react';

const API_BASE_URL = import.meta.env.VITE_APP_SERVER_URL;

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
      // Check if we've validated the token recently (within last 5 minutes)
      const lastValidation = localStorage.getItem('token_last_validated');
      const now = Date.now();
      const fiveMinutes = 5 * 60 * 1000; // 5 minutes in milliseconds
      
      if (lastValidation && (now - parseInt(lastValidation)) < fiveMinutes) {
        // Token was validated recently, skip validation and just set user
        console.log('Token validated recently, skipping validation');
        // Try to get user info from a previous successful validation
        const cachedUser = localStorage.getItem('cached_user');
        if (cachedUser) {
          try {
            setUser(JSON.parse(cachedUser));
          } catch (e) {
            console.warn('Failed to parse cached user data');
          }
        }
        return;
      }

      // Validate token with backend and get user info
      fetch(`${API_BASE_URL}/api/auth/me`, {
        headers: { 'Authorization': `Bearer ${token}` }
      })
      .then(response => {
        if (response.ok) {
          return response.json();
        } else if (response.status === 401) {
          // Only remove token on 401 Unauthorized (token is actually invalid)
          console.warn('Token validation failed with 401, removing token');
          localStorage.removeItem('access_token');
          localStorage.removeItem('token_last_validated');
          localStorage.removeItem('cached_user');
          return null;
        } else {
          // For other errors (network, server errors), keep the token and try again later
          console.warn(`Token validation failed with status ${response.status}, keeping token for retry`);
          return null;
        }
      })
      .then(data => {
        if (data?.user) {
          setUser(data.user);
          // Cache the user data and validation timestamp
          localStorage.setItem('cached_user', JSON.stringify(data.user));
          localStorage.setItem('token_last_validated', now.toString());
        }
      })
      .catch((error) => {
        // Only log the error, don't remove token on network errors
        console.warn('Token validation network error, keeping token:', error);
        // Don't remove token on network errors - user might be offline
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
    // Store the access token and clear any cached data
    localStorage.setItem('access_token', data.access_token);
    localStorage.removeItem('token_last_validated');
    localStorage.removeItem('cached_user');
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
      localStorage.removeItem('token_last_validated');
      localStorage.removeItem('cached_user');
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
    localStorage.removeItem('token_last_validated');
    localStorage.removeItem('cached_user');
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