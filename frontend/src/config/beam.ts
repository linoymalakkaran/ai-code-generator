const getWebSocketUrl = () => {
  const serverUrl = import.meta.env.VITE_APP_SERVER_URL || 'http://localhost:8000';
  return serverUrl.replace('http', 'ws') + '/ws';
};

export const BEAM_CONFIG = {
  WS_URL: getWebSocketUrl(),
  TOKEN: 'docker-local', // Not needed for local Docker setup
} as const;