const getWebSocketUrl = () => {
  const serverUrl = import.meta.env.VITE_APP_SERVER_URL || 'http://localhost:8000';
  
  // Ensure the URL is properly formatted
  let wsUrl = serverUrl.replace('http', 'ws') + '/ws';
  
  // Fix any malformed URLs (e.g., ws://:3000 -> ws://localhost:3000)
  if (wsUrl.includes('://:')) {
    wsUrl = wsUrl.replace('://:', '://localhost:');
  }
  
  // Fix any triple colons (e.g., ws://:::3000 -> ws://localhost:3000)
  if (wsUrl.includes(':::')) {
    wsUrl = wsUrl.replace(':::', ':localhost:');
  }
  
  console.log('🔗 WebSocket URL constructed:', wsUrl);
  return wsUrl;
};

export const APP_CONFIG = {
  WS_URL: getWebSocketUrl(),
  TOKEN: 'docker-local', // Not needed for local Docker setup
} as const;