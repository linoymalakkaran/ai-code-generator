/**
 * Token refresh service for handling JWT token expiration and refresh.
 */
import { supabase } from './supabase';

export interface TokenInfo {
  user_id: string;
  email: string;
  role: string;
  issued_at: string | null;
  expires_at: string | null;
  expires_at_local: string | null;
  time_until_expiry: string | null;
  is_expired: boolean;
  is_expiring_soon: boolean;
  should_refresh: boolean;
}

export interface TokenRefreshResponse {
  success: boolean;
  access_token?: string;
  refresh_token?: string;
  expires_at?: number;
  user?: {
    id: string;
    email: string;
  };
}

export interface TokenCheckResponse {
  success: boolean;
  valid: boolean;
  expiring_soon: boolean;
  should_refresh: boolean;
  expires_at: string | null;
  time_until_expiry: string;
}

class TokenRefreshService {
  private refreshInterval: NodeJS.Timeout | null = null;
  private readonly REFRESH_THRESHOLD_MINUTES = 5; // Refresh 5 minutes before expiry
  private readonly CHECK_INTERVAL_MS = 60000; // Check every minute

  /**
   * Start automatic token refresh monitoring
   */
  startTokenMonitoring(): void {
    if (this.refreshInterval) {
      clearInterval(this.refreshInterval);
    }

    this.refreshInterval = setInterval(async () => {
      try {
        await this.checkAndRefreshToken();
      } catch (error) {
        console.error('Token monitoring error:', error);
      }
    }, this.CHECK_INTERVAL_MS);

    console.log('🔄 Token monitoring started');
  }

  /**
   * Stop automatic token refresh monitoring
   */
  stopTokenMonitoring(): void {
    if (this.refreshInterval) {
      clearInterval(this.refreshInterval);
      this.refreshInterval = null;
      console.log('⏹️ Token monitoring stopped');
    }
  }

  /**
   * Check if token needs refresh and refresh if necessary
   */
  async checkAndRefreshToken(): Promise<boolean> {
    try {
      const { data: { session } } = await supabase.auth.getSession();
      
      if (!session?.access_token) {
        console.log('No active session found');
        return false;
      }

      const tokenCheck = await this.checkToken(session.access_token);
      
      if (!tokenCheck.success || !tokenCheck.valid) {
        console.log('Token is invalid, user needs to log in again');
        await this.handleTokenExpired();
        return false;
      }

      if (tokenCheck.should_refresh) {
        console.log('Token is expiring soon, refreshing...');
        const refreshResult = await this.refreshToken(session.access_token);
        
        if (refreshResult.success && refreshResult.access_token) {
          console.log('✅ Token refreshed successfully');
          // Update the session with the new token
          await supabase.auth.setSession({
            access_token: refreshResult.access_token,
            refresh_token: refreshResult.refresh_token || session.refresh_token
          });
          return true;
        } else {
          console.log('❌ Token refresh failed');
          await this.handleTokenExpired();
          return false;
        }
      }

      return true;
    } catch (error) {
      console.error('Error checking/refreshing token:', error);
      await this.handleTokenExpired();
      return false;
    }
  }

  /**
   * Get token information from the server
   */
  async getTokenInfo(token: string): Promise<TokenInfo | null> {
    try {
      const response = await fetch('/auth/token-info', {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      return data.token_info;
    } catch (error) {
      console.error('Error getting token info:', error);
      return null;
    }
  }

  /**
   * Check token validity and expiry
   */
  async checkToken(token: string): Promise<TokenCheckResponse> {
    try {
      const response = await fetch('/auth/check-token', {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      return await response.json();
    } catch (error) {
      console.error('Error checking token:', error);
      return {
        success: false,
        valid: false,
        expiring_soon: true,
        should_refresh: false,
        expires_at: null,
        time_until_expiry: 'Unknown'
      };
    }
  }

  /**
   * Refresh the JWT token
   */
  async refreshToken(token: string): Promise<TokenRefreshResponse> {
    try {
      const response = await fetch('/auth/refresh-token', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      return await response.json();
    } catch (error) {
      console.error('Error refreshing token:', error);
      return {
        success: false
      };
    }
  }

  /**
   * Handle token expiration
   */
  private async handleTokenExpired(): Promise<void> {
    console.log('🔄 Token expired, signing out user');
    
    try {
      // Stop monitoring
      this.stopTokenMonitoring();
      
      // Sign out from Supabase
      await supabase.auth.signOut();
      
      // Redirect to login page
      window.location.href = '/login';
    } catch (error) {
      console.error('Error handling token expiration:', error);
      // Force redirect even if sign out fails
      window.location.href = '/login';
    }
  }

  /**
   * Manually refresh token (for user-initiated refresh)
   */
  async manualRefresh(): Promise<boolean> {
    try {
      const { data: { session } } = await supabase.auth.getSession();
      
      if (!session?.access_token) {
        throw new Error('No active session');
      }

      const refreshResult = await this.refreshToken(session.access_token);
      
      if (refreshResult.success && refreshResult.access_token) {
        await supabase.auth.setSession({
          access_token: refreshResult.access_token,
          refresh_token: refreshResult.refresh_token || session.refresh_token
        });
        return true;
      }
      
      return false;
    } catch (error) {
      console.error('Manual refresh failed:', error);
      return false;
    }
  }

  /**
   * Get time until token expiry in a human-readable format
   */
  getTimeUntilExpiry(timeUntilExpiry: string): string {
    if (timeUntilExpiry === 'Unknown') {
      return 'Unknown';
    }

    try {
      // Parse the time string (format: "0:05:23.123456")
      const parts = timeUntilExpiry.split(':');
      const hours = parseInt(parts[0]);
      const minutes = parseInt(parts[1]);
      const seconds = Math.floor(parseFloat(parts[2]));

      if (hours > 0) {
        return `${hours}h ${minutes}m`;
      } else if (minutes > 0) {
        return `${minutes}m ${seconds}s`;
      } else {
        return `${seconds}s`;
      }
    } catch (error) {
      return timeUntilExpiry;
    }
  }
}

// Create singleton instance
export const tokenRefreshService = new TokenRefreshService();
