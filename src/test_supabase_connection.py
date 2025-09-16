#!/usr/bin/env python3
"""
Test script to verify Supabase connection and SSL configuration.
"""
import os
import asyncio
import sys
from dotenv import load_dotenv

# Add src to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

load_dotenv()

async def test_supabase_connection():
    """Test Supabase connection with various configurations"""
    print("🔍 Testing Supabase connection...")
    
    try:
        # Test 1: Basic Supabase client
        print("\n1. Testing basic Supabase client...")
        from supabase_client import supabase
        
        # Test a simple query
        result = supabase.table("sessions").select("id").limit(1).execute()
        print(f"✅ Basic Supabase client works: {len(result.data)} records found")
        
    except Exception as e:
        print(f"❌ Basic Supabase client failed: {e}")
    
    try:
        # Test 2: Enhanced Supabase client
        print("\n2. Testing enhanced Supabase client...")
        from enhanced_supabase_client import EnhancedSupabaseClient
        
        enhanced_client = EnhancedSupabaseClient()
        
        # Test insert operation
        test_data = {
            "id": "test-session-123",
            "user_id": "test-user-123",
            "container_data": {"test": "data"},
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
            "is_private": True
        }
        
        result = await enhanced_client.insert_with_retry("sessions", test_data)
        print(f"✅ Enhanced Supabase client insert works: {result.get('id', 'unknown')}")
        
        # Clean up test data
        await enhanced_client.delete_with_retry("sessions", {"id": "test-session-123"})
        print("✅ Test data cleaned up")
        
    except Exception as e:
        print(f"❌ Enhanced Supabase client failed: {e}")
    
    try:
        # Test 3: Session manager
        print("\n3. Testing session manager...")
        from supabase_session_manager import SupabaseSessionManager
        
        session_manager = SupabaseSessionManager()
        
        # Test session creation
        test_container_data = {"sandbox_id": "test-sandbox-123", "port": 3000}
        result = await session_manager.create_session("test-session-456", "test-user-456", test_container_data)
        print(f"✅ Session manager create works: {result.get('id', 'unknown')}")
        
        # Test session loading
        loaded_session = await session_manager.load_session("test-session-456", "test-user-456")
        if loaded_session:
            print(f"✅ Session manager load works: {loaded_session.get('id', 'unknown')}")
        else:
            print("❌ Session manager load failed: No session found")
        
        # Clean up test data
        await session_manager.clear_chat_history("test-session-456", "test-user-456")
        print("✅ Test session cleaned up")
        
    except Exception as e:
        print(f"❌ Session manager failed: {e}")
    
    print("\n🎉 Supabase connection test completed!")

if __name__ == "__main__":
    asyncio.run(test_supabase_connection())
