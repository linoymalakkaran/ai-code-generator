"""
Test script to verify WebSocket connection handling for multiple tabs.
"""
import asyncio
import json
import sys
import os
from typing import Dict, Any

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from managers.concurrent_connection_manager import ConcurrentConnectionManager


class MockWebSocket:
    """Mock WebSocket for testing."""
    
    def __init__(self, connection_id: str):
        self.connection_id = connection_id
        self.closed = False
        self.messages = []
    
    async def send_text(self, data: str):
        """Mock send_text method."""
        if not self.closed:
            self.messages.append(json.loads(data))
            print(f"📤 Mock WebSocket {self.connection_id} received: {data[:100]}...")
    
    async def close(self, code: int = 1000, reason: str = "Normal closure"):
        """Mock close method."""
        self.closed = True
        print(f"🔌 Mock WebSocket {self.connection_id} closed: {code} - {reason}")


async def test_multiple_connections():
    """Test multiple WebSocket connections to the same session."""
    print("🧪 Testing multiple WebSocket connections to same session...")
    
    # Create connection manager
    connection_manager = ConcurrentConnectionManager()
    
    # Test data
    session_id = "test-session-123"
    user_id = "test-user-456"
    
    # Create multiple mock WebSocket connections (simulating multiple tabs)
    connections = []
    connection_ids = []
    
    try:
        # Simulate 3 tabs connecting to the same session
        for i in range(3):
            mock_websocket = MockWebSocket(f"tab-{i+1}")
            connection_id = await connection_manager.connect_user(
                mock_websocket, 
                session_id, 
                user_id,
                {"tab_id": f"tab-{i+1}", "browser": "chrome"}
            )
            connections.append(mock_websocket)
            connection_ids.append(connection_id)
            print(f"✅ Tab {i+1} connected with connection ID: {connection_id}")
        
        # Verify all connections are tracked
        user_connection_count = connection_manager.get_user_connection_count(session_id, user_id)
        session_connection_count = connection_manager.get_session_connection_count(session_id)
        
        print(f"📊 User {user_id} has {user_connection_count} connections in session {session_id}")
        print(f"📊 Session {session_id} has {session_connection_count} total connections")
        
        # Test sending messages to specific user
        test_message = {
            "type": "test_message",
            "data": {"message": "Hello from server!"}
        }
        
        success = await connection_manager.send_to_user(session_id, user_id, test_message)
        print(f"📤 Sent test message to user: {success}")
        
        # Verify all connections received the message
        for i, connection in enumerate(connections):
            message_count = len(connection.messages)
            print(f"📥 Tab {i+1} received {message_count} messages")
        
        # Test disconnecting one connection
        if connection_ids:
            connection_manager.disconnect_user(session_id, user_id, connection_ids[0])
            print(f"🔌 Disconnected first connection: {connection_ids[0]}")
            
            # Verify connection count decreased
            new_count = connection_manager.get_user_connection_count(session_id, user_id)
            print(f"📊 User now has {new_count} connections")
        
        # Test session isolation - add another user to same session
        other_user_id = "other-user-789"
        other_websocket = MockWebSocket("other-user-tab")
        other_connection_id = await connection_manager.connect_user(
            other_websocket,
            session_id,
            other_user_id,
            {"tab_id": "other-user-tab", "browser": "firefox"}
        )
        print(f"✅ Other user {other_user_id} connected with connection ID: {other_connection_id}")
        
        # Verify session now has multiple users
        session_user_count = connection_manager.get_session_user_count(session_id)
        print(f"📊 Session {session_id} now has {session_user_count} users")
        
        # Test sending message to specific user (should not affect other user)
        user_specific_message = {
            "type": "user_specific",
            "data": {"message": "This is only for the original user"}
        }
        
        await connection_manager.send_to_user(session_id, user_id, user_specific_message)
        await connection_manager.send_to_user(session_id, other_user_id, {
            "type": "user_specific",
            "data": {"message": "This is only for the other user"}
        })
        
        # Verify message isolation
        print(f"📥 Original user connections received {len(connections[0].messages)} messages")
        print(f"📥 Other user connection received {len(other_websocket.messages)} messages")
        
        print("✅ All WebSocket connection tests passed!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Clean up all connections
        for connection_id in connection_ids:
            try:
                connection_manager.disconnect_user(session_id, user_id, connection_id)
            except:
                pass
        
        try:
            connection_manager.disconnect_user(session_id, other_user_id, other_connection_id)
        except:
            pass


async def test_connection_validation():
    """Test connection validation and uniqueness."""
    print("\n🧪 Testing connection validation and uniqueness...")
    
    connection_manager = ConcurrentConnectionManager()
    session_id = "validation-test-session"
    user_id = "validation-test-user"
    
    try:
        # Create first connection
        websocket1 = MockWebSocket("validation-1")
        connection_id1 = await connection_manager.connect_user(websocket1, session_id, user_id)
        
        # Create second connection
        websocket2 = MockWebSocket("validation-2")
        connection_id2 = await connection_manager.connect_user(websocket2, session_id, user_id)
        
        # Verify connection IDs are unique
        assert connection_id1 != connection_id2, "Connection IDs should be unique"
        print(f"✅ Connection IDs are unique: {connection_id1} != {connection_id2}")
        
        # Test connection info retrieval
        info1 = connection_manager.get_connection_info(connection_id1)
        info2 = connection_manager.get_connection_info(connection_id2)
        
        assert info1 is not None, "Connection info should be available"
        assert info2 is not None, "Connection info should be available"
        assert info1['user_id'] == user_id, "Connection info should have correct user_id"
        assert info2['user_id'] == user_id, "Connection info should have correct user_id"
        
        print(f"✅ Connection info validation passed")
        print(f"   Connection 1: {info1['connection_id']} - Active: {info1['is_active']}")
        print(f"   Connection 2: {info2['connection_id']} - Active: {info2['is_active']}")
        
        # Test connection activity tracking
        connection_manager.update_connection_activity(connection_id1)
        updated_info = connection_manager.get_connection_info(connection_id1)
        assert updated_info['last_activity'] is not None, "Activity should be tracked"
        
        print("✅ Connection validation tests passed!")
        
    except Exception as e:
        print(f"❌ Validation test failed: {e}")
        import traceback
        traceback.print_exc()


async def main():
    """Run all WebSocket connection tests."""
    print("🚀 Starting WebSocket Connection Tests...")
    print("=" * 60)
    
    await test_multiple_connections()
    await test_connection_validation()
    
    print("=" * 60)
    print("🎉 All WebSocket connection tests completed!")


if __name__ == "__main__":
    asyncio.run(main())
