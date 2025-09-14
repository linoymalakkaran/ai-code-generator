import React from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

interface PrivateRouteProps {
  children: JSX.Element;
}

const PrivateRoute: React.FC<PrivateRouteProps> = ({ children }) => {
  const { user } = useAuth();
 
  // If user is not authenticated, redirect to home page
  if (!user) {
    return <Navigate to="/" replace />;
  }
 
  // If user is authenticated, render the protected component
  return children;
};

export default PrivateRoute;
