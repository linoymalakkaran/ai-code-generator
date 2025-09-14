/**
 * useAutoScreenshot Hook
 * Automatically captures screenshots when iframe content is updated
 */

import { useCallback, useEffect, useRef } from 'react';
import { screenshotService } from '../services/screenshotService';

export interface UseAutoScreenshotOptions {
  sessionId: string;
  iframeUrl: string;
  iframeReady: boolean;
  enabled?: boolean;
}

export interface UseAutoScreenshotReturn {
  captureLatestResult: () => Promise<boolean>;
  isCapturing: boolean;
}

export const useAutoScreenshot = ({
  sessionId,
  iframeUrl,
  iframeReady,
  enabled = true
}: UseAutoScreenshotOptions): UseAutoScreenshotReturn => {
  const isCapturingRef = useRef(false);
  const lastIframeUrlRef = useRef<string>('');
  const captureTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const serverUrl = import.meta.env.VITE_APP_SERVER_URL;
  const saveScreenshotToSession = useCallback(async (base64: string): Promise<boolean> => {
    try {
      // Check if user is authenticated
      const token = localStorage.getItem('access_token');
      if (!token) {
        console.warn('⚠️ No authentication token found, skipping screenshot save');
        return false;
      }

      // Extract just the base64 part (remove data:image/png;base64, prefix)
      const base64Data = screenshotService.extractBase64FromDataURL(base64);
      
      const response = await fetch(`${serverUrl}/api/sessions/${sessionId}/screenshot`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          preview_base64: base64Data
        })
      });

      if (response.ok) {
        console.log('✅ Screenshot saved to session successfully');
        return true;
      } else {
        const errorData = await response.json().catch(() => ({ error: 'Unknown error' }));
        console.error('❌ Failed to save screenshot to session:', response.status, errorData);
        return false;
      }
    } catch (error) {
      console.error('❌ Error saving screenshot to session:', error);
      return false;
    }
  }, [sessionId]);

  const captureLatestResult = useCallback(async (): Promise<boolean> => {
    if (!enabled || !sessionId || !iframeReady || isCapturingRef.current) {
      return false;
    }

    try {
      isCapturingRef.current = true;
      console.log('📸 Auto-capturing latest result...');
      
      const result = await screenshotService.captureLatestResult(sessionId);
      
      if (result.success && result.base64) {
        const saved = await saveScreenshotToSession(result.base64);
        return saved;
      } else {
        console.warn('⚠️ Failed to capture latest result:', result.error);
        return false;
      }
    } catch (error) {
      console.error('❌ Error capturing latest result:', error);
      return false;
    } finally {
      isCapturingRef.current = false;
    }
  }, [enabled, sessionId, iframeReady, saveScreenshotToSession]);

  // Auto-capture when iframe URL changes (new content is loaded)
  useEffect(() => {
    if (!enabled || !sessionId || !iframeUrl || !iframeReady) {
      return;
    }

    // Check if iframe URL has changed (new content loaded)
    if (lastIframeUrlRef.current !== iframeUrl) {
      lastIframeUrlRef.current = iframeUrl;
      
      // Clear any existing timeout
      if (captureTimeoutRef.current) {
        clearTimeout(captureTimeoutRef.current);
      }
      
      // Wait a bit for the iframe content to fully load, then capture
      captureTimeoutRef.current = setTimeout(() => {
        captureLatestResult();
      }, 3000); // Wait 3 seconds for content to load
    }

    // Cleanup timeout on unmount
    return () => {
      if (captureTimeoutRef.current) {
        clearTimeout(captureTimeoutRef.current);
      }
    };
  }, [enabled, sessionId, iframeUrl, iframeReady, captureLatestResult]);

  return {
    captureLatestResult,
    isCapturing: isCapturingRef.current
  };
};
