import os
import ssl
import httpx
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

# Initialize Supabase client for server-side operations
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
    raise RuntimeError("Missing Supabase environment variables: SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY")

# Create SSL context that's more permissive for Docker environments
ssl_context = ssl.create_default_context()
ssl_context.check_hostname = False
ssl_context.verify_mode = ssl.CERT_NONE

# Create HTTP client with SSL configuration
http_client = httpx.Client(
    timeout=30.0,
    verify=False,  # Disable SSL verification for Docker environments
    limits=httpx.Limits(
        max_keepalive_connections=20,
        max_connections=100,
        keepalive_expiry=30.0
    )
)

# Initialize Supabase client with custom HTTP client
supabase: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)