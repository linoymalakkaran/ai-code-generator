import React from 'react';
import './TaskStatus.scss';

interface TaskStatusProps {
  taskId: string;
  status: 'queued' | 'started' | 'processing' | 'completed' | 'failed' | 'cancelled';
  queuePosition?: number;
  estimatedWaitTime?: number;
  progress?: number;
  error?: string;
  timestamp: number;
  onCancel?: (taskId: string) => void;
  showDetails?: boolean;
  className?: string;
}

export const TaskStatus: React.FC<TaskStatusProps> = ({
  taskId,
  status,
  queuePosition,
  estimatedWaitTime,
  progress,
  error,
  timestamp,
  onCancel,
  showDetails = false,
  className = '',
}) => {
  const getStatusIcon = (): string => {
    switch (status) {
      case 'queued':
        return '⏳';
      case 'started':
        return '🚀';
      case 'processing':
        return '🔄';
      case 'completed':
        return '✅';
      case 'failed':
        return '❌';
      case 'cancelled':
        return '⏹️';
      default:
        return '❓';
    }
  };

  const getStatusText = (): string => {
    switch (status) {
      case 'queued':
        return queuePosition ? `Queued (Position ${queuePosition})` : 'Queued';
      case 'started':
        return 'Started';
      case 'processing':
        return 'Processing';
      case 'completed':
        return 'Completed';
      case 'failed':
        return 'Failed';
      case 'cancelled':
        return 'Cancelled';
      default:
        return 'Unknown';
    }
  };

  const getStatusColor = (): string => {
    switch (status) {
      case 'queued':
        return 'status-queued';
      case 'started':
        return 'status-started';
      case 'processing':
        return 'status-processing';
      case 'completed':
        return 'status-completed';
      case 'failed':
        return 'status-failed';
      case 'cancelled':
        return 'status-cancelled';
      default:
        return 'status-unknown';
    }
  };

  const formatWaitTime = (seconds?: number): string => {
    if (!seconds) return 'Unknown';
    
    if (seconds < 60) {
      return `${Math.round(seconds)}s`;
    } else if (seconds < 3600) {
      const minutes = Math.round(seconds / 60);
      return `${minutes}m`;
    } else {
      const hours = Math.round(seconds / 3600);
      return `${hours}h`;
    }
  };

  const formatTimestamp = (timestamp: number): string => {
    const date = new Date(timestamp);
    const now = new Date();
    const diff = now.getTime() - date.getTime();
    
    if (diff < 60000) { // Less than 1 minute
      return 'Just now';
    } else if (diff < 3600000) { // Less than 1 hour
      const minutes = Math.floor(diff / 60000);
      return `${minutes}m ago`;
    } else if (diff < 86400000) { // Less than 1 day
      const hours = Math.floor(diff / 3600000);
      return `${hours}h ago`;
    } else {
      return date.toLocaleDateString();
    }
  };

  const isActive = ['queued', 'started', 'processing'].includes(status);
  const canCancel = isActive && onCancel;

  return (
    <div className={`task-status ${getStatusColor()} ${className}`}>
      <div className="task-status__header">
        <div className="task-status__icon">
          {getStatusIcon()}
        </div>
        <div className="task-status__content">
          <div className="task-status__text">
            {getStatusText()}
          </div>
          {showDetails && (
            <div className="task-status__details">
              <span className="task-status__id">
                {taskId.slice(-8)}
              </span>
              <span className="task-status__time">
                {formatTimestamp(timestamp)}
              </span>
            </div>
          )}
        </div>
        {canCancel && (
          <button
            className="task-status__cancel-btn"
            onClick={() => onCancel?.(taskId)}
            title="Cancel task"
          >
            ✕
          </button>
        )}
      </div>

      {status === 'queued' && queuePosition && (
        <div className="task-status__queue-info">
          <div className="task-status__queue-position">
            Position {queuePosition} in queue
          </div>
          {estimatedWaitTime && (
            <div className="task-status__wait-time">
              Est. wait: {formatWaitTime(estimatedWaitTime)}
            </div>
          )}
        </div>
      )}

      {status === 'processing' && progress !== undefined && (
        <div className="task-status__progress">
          <div className="task-status__progress-bar">
            <div 
              className="task-status__progress-fill"
              style={{ width: `${progress}%` }}
            />
          </div>
          <div className="task-status__progress-text">
            {progress}%
          </div>
        </div>
      )}

      {status === 'failed' && error && (
        <div className="task-status__error">
          <div className="task-status__error-icon">
            ⚠️
          </div>
          <div className="task-status__error-text">
            {error}
          </div>
        </div>
      )}

      {isActive && (
        <div className="task-status__spinner">
          <div className="task-status__spinner-dot" />
          <div className="task-status__spinner-dot" />
          <div className="task-status__spinner-dot" />
        </div>
      )}
    </div>
  );
};

export default TaskStatus;
