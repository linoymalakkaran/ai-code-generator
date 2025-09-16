import React from 'react';
import './QueueStatus.scss';

interface QueueStatusProps {
  isProcessing: boolean;
  queuePosition?: number;
  estimatedWaitTime?: number;
  activeTasks: string[];
  onCancelTask?: (taskId: string) => void;
  className?: string;
}

export const QueueStatus: React.FC<QueueStatusProps> = ({
  isProcessing,
  queuePosition,
  estimatedWaitTime,
  activeTasks,
  onCancelTask,
  className = '',
}) => {
  if (!isProcessing && activeTasks.length === 0) {
    return null;
  }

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

  const getStatusMessage = (): string => {
    if (queuePosition && queuePosition > 0) {
      return `Position ${queuePosition} in queue`;
    } else if (activeTasks.length > 0) {
      return 'Processing your request...';
    } else {
      return 'Processing...';
    }
  };

  const getStatusIcon = (): string => {
    if (queuePosition && queuePosition > 0) {
      return '⏳';
    } else if (activeTasks.length > 0) {
      return '🔄';
    } else {
      return '⏳';
    }
  };

  return (
    <div className={`queue-status ${className}`}>
      <div className="queue-status__header">
        <div className="queue-status__icon">
          {getStatusIcon()}
        </div>
        <div className="queue-status__content">
          <div className="queue-status__message">
            {getStatusMessage()}
          </div>
          {estimatedWaitTime && (
            <div className="queue-status__wait-time">
              Estimated wait: {formatWaitTime(estimatedWaitTime)}
            </div>
          )}
        </div>
      </div>

      {activeTasks.length > 0 && (
        <div className="queue-status__tasks">
          <div className="queue-status__tasks-header">
            Active Tasks ({activeTasks.length})
          </div>
          <div className="queue-status__tasks-list">
            {activeTasks.map((taskId, index) => (
              <div key={taskId} className="queue-status__task">
                <div className="queue-status__task-info">
                  <span className="queue-status__task-id">
                    Task #{index + 1}
                  </span>
                  <span className="queue-status__task-status">
                    Processing...
                  </span>
                </div>
                {onCancelTask && (
                  <button
                    className="queue-status__cancel-btn"
                    onClick={() => onCancelTask(taskId)}
                    title="Cancel task"
                  >
                    ✕
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {queuePosition && queuePosition > 0 && (
        <div className="queue-status__queue-info">
          <div className="queue-status__progress">
            <div className="queue-status__progress-bar">
              <div 
                className="queue-status__progress-fill"
                style={{ 
                  width: `${Math.min(100, (queuePosition / 10) * 100)}%` 
                }}
              />
            </div>
            <div className="queue-status__progress-text">
              {queuePosition} in queue
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default QueueStatus;
