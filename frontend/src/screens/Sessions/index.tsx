/**
 * Sessions Screen
 * Displays a list of user sessions with preview screenshots
 */

import React, { useState, useEffect, useMemo } from 'react';
import { useAuth } from '../../context/AuthContext';
import { useNavigate } from 'react-router-dom';
import { Calendar, MessageSquare, Eye, Trash2, Camera, Search, Filter, Plus, Edit3, MoreVertical } from 'lucide-react';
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
  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState<'updated_at' | 'created_at' | 'title'>('updated_at');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const serverUrl = import.meta.env.VITE_APP_SERVER_URL;

  useEffect(() => {
    if (user) {
      loadSessions();
    }
  }, [user]);

  const loadSessions = async () => {
    try {
      setLoading(true);
      const token = getToken();
      
      const response = await fetch(`${serverUrl}/api/sessions`, {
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
      
      const response = await fetch(`${serverUrl}/api/sessions/${sessionId}`, {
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

  const formatRelativeDate = (dateString: string) => {
    const date = new Date(dateString);
    const now = new Date();
    const diffInMs = now.getTime() - date.getTime();
    const diffInDays = Math.floor(diffInMs / (1000 * 60 * 60 * 24));
    const diffInHours = Math.floor(diffInMs / (1000 * 60 * 60));
    const diffInMinutes = Math.floor(diffInMs / (1000 * 60));

    if (diffInDays > 0) {
      return `${diffInDays} day${diffInDays > 1 ? 's' : ''} ago`;
    } else if (diffInHours > 0) {
      return `${diffInHours} hour${diffInHours > 1 ? 's' : ''} ago`;
    } else if (diffInMinutes > 0) {
      return `${diffInMinutes} minute${diffInMinutes > 1 ? 's' : ''} ago`;
    } else {
      return 'Just now';
    }
  };

  // Filter and sort sessions
  const filteredAndSortedSessions = useMemo(() => {
    let filtered = sessions.filter(session => {
      const query = searchQuery.toLowerCase();
      return (
        session.title?.toLowerCase().includes(query) ||
        session.description?.toLowerCase().includes(query) ||
        session.session_id.toLowerCase().includes(query)
      );
    });

    // Sort sessions
    filtered.sort((a, b) => {
      let aValue: any, bValue: any;
      
      switch (sortBy) {
        case 'title':
          aValue = a.title || `Session ${a.session_id.slice(0, 8)}`;
          bValue = b.title || `Session ${b.session_id.slice(0, 8)}`;
          break;
        case 'created_at':
          aValue = new Date(a.created_at);
          bValue = new Date(b.created_at);
          break;
        case 'updated_at':
        default:
          aValue = new Date(a.updated_at);
          bValue = new Date(b.updated_at);
          break;
      }

      if (sortOrder === 'asc') {
        return aValue > bValue ? 1 : -1;
      } else {
        return aValue < bValue ? 1 : -1;
      }
    });

    return filtered;
  }, [sessions, searchQuery, sortBy, sortOrder]);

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
        <div className={styles.headerContent}>
          <div className={styles.headerText}>
            <h1>Your Sessions</h1>
            <p>Manage and continue your previous projects</p>
          </div>
          <button 
            onClick={() => navigate('/')}
            className={styles.newSessionButton}
          >
            <Plus size={16} />
            New Session
          </button>
        </div>
        
        <div className={styles.controls}>
          <div className={styles.searchContainer}>
            <Search size={16} className={styles.searchIcon} />
            <input
              type="text"
              placeholder="Search sessions..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className={styles.searchInput}
            />
          </div>
          
          <div className={styles.sortContainer}>
            <Filter size={16} />
            <select 
              value={sortBy} 
              onChange={(e) => setSortBy(e.target.value as any)}
              className={styles.sortSelect}
            >
              <option value="updated_at">Last Updated</option>
              <option value="created_at">Created Date</option>
              <option value="title">Title</option>
            </select>
            <button 
              onClick={() => setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc')}
              className={styles.sortOrderButton}
              title={`Sort ${sortOrder === 'asc' ? 'Descending' : 'Ascending'}`}
            >
              {sortOrder === 'asc' ? '↑' : '↓'}
            </button>
          </div>
        </div>
      </div>

      {sessions.length > 0 && (
        <div className={styles.sessionCount}>
          {filteredAndSortedSessions.length === sessions.length 
            ? `${sessions.length} session${sessions.length === 1 ? '' : 's'}`
            : `${filteredAndSortedSessions.length} of ${sessions.length} sessions`
          }
        </div>
      )}

      {sessions.length === 0 ? (
        <div className={styles.emptyState}>
          <Camera size={64} />
          <h3>No sessions yet</h3>
          <p>Start a new project to create your first session</p>
          <button 
            onClick={() => navigate('/')}
            className={styles.createButton}
          >
            Create New Session
          </button>
        </div>
      ) : filteredAndSortedSessions.length === 0 ? (
        <div className={styles.emptyState}>
          <Search size={64} />
          <h3>No sessions found</h3>
          <p>Try adjusting your search or filter criteria</p>
          <button 
            onClick={() => setSearchQuery('')}
            className={styles.createButton}
          >
            Clear Search
          </button>
        </div>
      ) : (
        <div className={styles.sessionsGrid}>
          {filteredAndSortedSessions.map((session) => (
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
                ) : 
                <div className={`${styles.noPreview} ${session.preview_base64 ? 'hidden' : ''}`}>
                <Camera size={32} />
                <span>Generating preview...</span>
              </div>}
               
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
                    <span title={formatDate(session.updated_at)}>
                      {formatRelativeDate(session.updated_at)}
                    </span>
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
