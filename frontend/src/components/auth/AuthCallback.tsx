import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { supabase } from '../../services/supabase';
import { useToast } from '../../hooks/use-toast';

const AuthCallback: React.FC = () => {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const handleCallback = async () => {
      try {
        // Check if we're actually on a callback URL (has auth parameters)
        const urlParams = new URLSearchParams(window.location.search);
        const hasAuthParams = urlParams.has('code') || urlParams.has('error') || urlParams.has('access_token');
        
        if (!hasAuthParams) {
          // No auth parameters, just redirect to home
          console.log('No auth parameters found, redirecting to home');
          navigate('/');
          return;
        }

        // Handle the OAuth callback with Supabase
        const { data, error } = await supabase.auth.getSession();
        
        if (error) {
          throw new Error(error.message || 'Authentication failed');
        }

        if (data.session?.user) {
          toast({
            title: "Login successful",
            description: "You have been logged in successfully with Azure.",
            variant: "default",
          });

          // Redirect to the create page
          navigate('/create');
        } else {
          // Wait a bit for the session to be established
          console.log('No session found, waiting for auth state change...');
          // The onAuthStateChange listener in AuthContext will handle this
          // Just redirect to home for now
          navigate('/');
        }
      } catch (err) {
        console.error('OAuth callback error:', err);
        setError(err instanceof Error ? err.message : 'Authentication failed');
        toast({
          title: "Authentication failed",
          description: err instanceof Error ? err.message : 'An error occurred during authentication.',
          variant: "destructive",
        });
        
        // Redirect to home page after error
        setTimeout(() => {
          navigate('/');
        }, 3000);
      } finally {
        setIsLoading(false);
      }
    };

    handleCallback();
  }, [navigate, toast]);

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
          <h2 className="text-xl font-semibold text-gray-900 mb-2">Completing authentication...</h2>
          <p className="text-gray-600">Please wait while we complete your Azure login.</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="text-red-500 text-6xl mb-4">⚠️</div>
          <h2 className="text-xl font-semibold text-gray-900 mb-2">Authentication Failed</h2>
          <p className="text-gray-600 mb-4">{error}</p>
          <p className="text-sm text-gray-500">Redirecting to home page...</p>
        </div>
      </div>
    );
  }

  return null;
};

export default AuthCallback;
