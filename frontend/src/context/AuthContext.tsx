import React, { createContext, useState, useEffect, useContext } from 'react';
import { supabase } from '../services/supabase';

const API_BASE_URL = import.meta.env.VITE_APP_SERVER_URL;

interface AuthContextValue {
  user: any;
  loginWithEmail: (email: string, password: string) => Promise<void>;
  registerWithEmail: (name: string, email: string, password: string) => Promise<void>;
  loginWithAzure: () => Promise<void>;
  signOut: () => Promise<void>;
  getToken: () => string | null;
  setUser: (user: any) => void;
}


const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<any>(null);

  useEffect(() => {
    // Get initial session from Supabase
    const getInitialSession = async () => {
      try {
        const { data: { session }, error } = await supabase.auth.getSession();
        if (error) {
          console.warn('Error getting initial session:', error);
          return;
        }

        if (session?.user) {
          setUser({
            id: session.user.id,
            email: session.user.email,
            name: session.user.user_metadata?.name || session.user.user_metadata?.full_name || '',
            avatar_url: session.user.user_metadata?.avatar_url || '',
            role: session.user.user_metadata?.role || 'user'
          });

          // Store the access token for backend API calls
          localStorage.setItem('access_token', session.access_token);
        }
      } catch (error) {
        console.warn('Error in getInitialSession:', error);
      }
    };

    getInitialSession();

    // Listen for auth state changes
    const { data: { subscription } } = supabase.auth.onAuthStateChange(
      async (event, session) => {
        console.log('Auth state changed:', event, session?.user?.email);

        if (event === 'SIGNED_IN' && session?.user) {
          setUser({
            id: session.user.id,
            email: session.user.email,
            name: session.user.user_metadata?.name || session.user.user_metadata?.full_name || '',
            avatar_url: session.user.user_metadata?.avatar_url || '',
            role: session.user.user_metadata?.role || 'user'
          });

          // Store the access token for backend API calls
          localStorage.setItem('access_token', session.access_token);
        } else if (event === 'SIGNED_OUT') {
          setUser(null);
          localStorage.removeItem('access_token');
        } else if (event === 'TOKEN_REFRESHED' && session?.user) {
          // Update stored token when refreshed
          localStorage.setItem('access_token', session.access_token);
        }
      }
    );

    return () => {
      subscription.unsubscribe();
    };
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
    try {
      console.log('Initiating Azure OAuth login...');
      console.log('Using default Supabase redirect configuration');

      const { data, error } = await supabase.auth.signInWithOAuth({
        provider: 'azure',
        options: {
          scopes: 'email'
        }  
      });

    console.log('OAuth response:', { data, error });

    if (error) {
      console.error('Azure OAuth error:', error);
      throw new Error(error.message || 'Azure login failed');
    }

    if (data?.url) {
      console.log('Redirecting to:', data.url);
      // The redirect will happen automatically
      // The onAuthStateChange listener will handle the session update
    } else {
      console.warn('No redirect URL received from Supabase');
    }
  } catch (error) {
    console.error('Azure login error:', error);
    throw error;
  }
};

const signOut = async () => {
  try {
    const { error } = await supabase.auth.signOut();
    if (error) {
      console.warn('Supabase signOut error:', error);
    }

    // Clear local state (this will also be handled by onAuthStateChange)
    setUser(null);
    localStorage.removeItem('access_token');
  } catch (error) {
    console.error('Sign out error:', error);
    // Still clear local state even if Supabase signOut fails
    setUser(null);
    localStorage.removeItem('access_token');
  }
};

const getToken = (): string | null => {
  return localStorage.getItem('access_token');
};

return (
  <AuthContext.Provider value={{ user, loginWithEmail, registerWithEmail, loginWithAzure, signOut, getToken, setUser }}>
    {children}
  </AuthContext.Provider>
);
};

export const useAuth = (): AuthContextValue => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
};