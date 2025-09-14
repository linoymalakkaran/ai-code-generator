/**
 * Screenshot Service
 * Handles capturing screenshots of iframe content using html2canvas
 */

import html2canvas from 'html2canvas';

export interface ScreenshotOptions {
  quality?: number;
  width?: number;
  height?: number;
  backgroundColor?: string;
  scale?: number;
  useCORS?: boolean;
  allowTaint?: boolean;
  logging?: boolean;
}

export interface ScreenshotResult {
  success: boolean;
  base64?: string;
  error?: string;
}

class ScreenshotService {
  private defaultOptions: ScreenshotOptions = {
    scale: 2, // Higher resolution for better quality
    backgroundColor: '#ffffff', // Default background for transparent areas
    quality: 0.9, // Image quality for toDataURL
    useCORS: true,
    allowTaint: true,
    logging: false,
  };

  /**
   * Capture screenshot of a specific element
   */
  async captureElement(
    element: HTMLElement,
    options: ScreenshotOptions = {}
  ): Promise<ScreenshotResult> {
    try {
      const config = { ...this.defaultOptions, ...options };
      
      const canvas = await html2canvas(element, {
        scale: config.scale,
        backgroundColor: config.backgroundColor,
        useCORS: config.useCORS ?? true,
        allowTaint: config.allowTaint ?? true,
        logging: config.logging ?? false,
        width: config.width,
        height: config.height
      });

      const base64 = canvas.toDataURL('image/png', config.quality);
      return { success: true, base64 };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  }

  /**
   * Capture screenshot of the iframe preview (the generated website/app)
   */
  async captureIframePreview(options: ScreenshotOptions = {}): Promise<ScreenshotResult> {
    try {
      const iframe = document.querySelector('iframe[data-testid="preview-iframe"]') as HTMLIFrameElement ||
                    document.querySelector('iframe.preview-iframe') as HTMLIFrameElement ||
                    document.querySelector('iframe') as HTMLIFrameElement;

      if (!iframe) {
        throw new Error('Preview iframe not found');
      }

      // Wait a bit for iframe content to be fully loaded
      await new Promise(resolve => setTimeout(resolve, 1000));

      // For iframe content, we need to access the iframe's document
      // This might be limited by CORS policies
      try {
        const iframeDoc = iframe.contentDocument || iframe.contentWindow?.document;
        if (iframeDoc) {
          const iframeBody = iframeDoc.body;
          if (iframeBody) {
            // Capture the iframe content with specific options for better quality
            return await this.captureElement(iframeBody, {
              ...options,
              scale: 2, // Higher resolution for better preview quality
              backgroundColor: '#ffffff'
            });
          }
        }
      } catch (corsError) {
        console.warn('⚠️ Cannot access iframe content due to CORS, capturing iframe element instead');
      }

      // Fallback: capture the iframe element itself
      return await this.captureElement(iframe, {
        ...options,
        scale: 2,
        backgroundColor: '#ffffff'
      });
    } catch (error) {
      console.error('❌ Error capturing iframe preview:', error);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error'
      };
    }
  }

  /**
   * Extract base64 data from data URL
   */
  extractBase64FromDataURL(dataURL: string): string {
    if (dataURL.includes(',')) {
      return dataURL.split(',')[1];
    }
    return dataURL;
  }

  /**
   * Automatically capture iframe content when session is updated
   * This is called automatically when the iframe content changes
   */
  async captureLatestResult(sessionId: string): Promise<ScreenshotResult> {
    try {
      console.log(`📸 Auto-capturing latest result for session ${sessionId}...`);
      
      // Wait for iframe to be ready and content to load
      await new Promise(resolve => setTimeout(resolve, 2000));
      
      const result = await this.captureIframePreview({
        scale: 2,
        backgroundColor: '#ffffff',
        quality: 0.9
      });
      
      if (result.success) {
        console.log(`✅ Auto-captured latest result for session ${sessionId}`);
      } else {
        console.warn(`⚠️ Failed to auto-capture latest result for session ${sessionId}: ${result.error}`);
      }
      
      return result;
    } catch (error) {
      console.error(`❌ Error auto-capturing latest result for session ${sessionId}:`, error);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error'
      };
    }
  }
}

// Export singleton instance
export const screenshotService = new ScreenshotService();
export default screenshotService;