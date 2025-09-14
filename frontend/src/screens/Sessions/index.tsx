/**
 * Sessions Screen
 * Displays a list of user sessions with preview screenshots
 */

import React, { useState, useEffect } from 'react';
import { useAuth } from '../../context/AuthContext';
import { useNavigate } from 'react-router-dom';
import { Calendar, MessageSquare, Eye, Trash2, Camera } from 'lucide-react';
import styles from './Sessions.module.scss';

interface Session {
  session_id: string;
  title: string;
  description?: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  preview_base64?: string;
  container_id: string;
}

const Sessions: React.FC = () => {
  const { user, getToken } = useAuth();
  const navigate = useNavigate();
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user) {
      loadSessions();
    }
  }, [user]);

  const loadSessions = async () => {
    try {
      setLoading(true);
      const token = getToken();
      
      const response = await fetch('http://localhost:8000/api/sessions', {
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        const data = await response.json();
        setSessions(data.sessions || []);
      } else {
        setError('Failed to load sessions');
      }
    } catch (err) {
      setError('Error loading sessions');
      console.error('Error loading sessions:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleSessionClick = (sessionId: string) => {
    navigate(`/create?session_id=${sessionId}`);
  };

  const handleDeleteSession = async (sessionId: string, event: React.MouseEvent) => {
    event.stopPropagation();
    
    if (!confirm('Are you sure you want to delete this session?')) {
      return;
    }

    try {
      const token = getToken();
      
      const response = await fetch(`http://localhost:8000/api/sessions/${sessionId}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        setSessions(prev => prev.filter(s => s.session_id !== sessionId));
      } else {
        alert('Failed to delete session');
      }
    } catch (err) {
      alert('Error deleting session');
      console.error('Error deleting session:', err);
    }
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  if (loading) {
    return (
      <div className={styles.loadingContainer}>
        <div className={styles.spinner} />
        <p>Loading sessions...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className={styles.errorContainer}>
        <p className={styles.errorText}>{error}</p>
        <button onClick={loadSessions} className={styles.retryButton}>
          Try Again
        </button>
      </div>
    );
  }

  return (
    <div className={styles.sessionsContainer}>
      <div className={styles.header}>
        <h1>Your Sessions</h1>
        <p>Manage and continue your previous projects</p>
      </div>

      {sessions.length === 0 ? (
        <div className={styles.emptyState}>
          <Camera size={64} />
          <h3>No sessions yet</h3>
          <p>Start a new project to create your first session</p>
          <button 
            onClick={() => navigate('/create')}
            className={styles.createButton}
          >
            Create New Session
          </button>
        </div>
      ) : (
        <div className={styles.sessionsGrid}>
          {sessions.map((session) => (
            <div 
              key={session.session_id}
              className={styles.sessionCard}
              onClick={() => handleSessionClick(session.session_id)}
            >
              <div className={styles.sessionPreview}>
                {session.preview_base64 ? (
                  <img 
                    src={`data:image/png;base64,${session.preview_base64}`}
                    alt="Session preview"
                    className={styles.previewImage}
                    onError={(e) => {
                      // Fallback if image fails to load
                      const target = e.target as HTMLImageElement;
                      target.style.display = 'none';
                      target.nextElementSibling?.classList.remove('hidden');
                    }}
                  />
                ) : null}
                <div className={`${styles.noPreview} ${session.preview_base64 ? 'hidden' : ''}`}>
                  <Camera size={32} />
                  <span>Generating preview...</span>
                </div>
              </div>
              
              <div className={styles.sessionInfo}>
                <h3 className={styles.sessionTitle}>
                  {session.title || `Session ${session.session_id.slice(0, 8)}`}
                </h3>
                
                {session.description && (
                  <p className={styles.sessionDescription}>
                    {session.description}
                  </p>
                )}
                
                <div className={styles.sessionMeta}>
                  <div className={styles.metaItem}>
                    <Calendar size={14} />
                    <span>{formatDate(session.updated_at)}</span>
                  </div>
                  
                  <div className={styles.metaItem}>
                    <MessageSquare size={14} />
                    <span>{session.message_count} messages</span>
                  </div>
                </div>
              </div>
              
              <div className={styles.sessionActions}>
                <button 
                  className={styles.actionButton}
                  onClick={() => handleSessionClick(session.session_id)}
                  title="Open session"
                >
                  <Eye size={16} />
                </button>
                
                <button 
                  className={styles.actionButton}
                  onClick={(e) => handleDeleteSession(session.session_id, e)}
                  title="Delete session"
                >
                  <Trash2 size={16} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default Sessions;
