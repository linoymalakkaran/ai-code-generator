#!/usr/bin/env python3
"""
End-to-end test of the complete multimodal agent functionality
"""

import json
import tempfile
import base64
from src.agent import Agent

def test_agent_multimodal():
    """Test the complete agent with multimodal files"""
    
    print("🤖 Testing Complete Agent Multimodal Integration...")
    
    # Initialize agent
    agent = Agent()
    
    # Mock session data
    session_data = {
        "session_id": "test-session",
        "code_files": [
            {"path": "test.html", "content": "<html><body>Hello World</body></html>"}
        ],
        "package_json": '{"name": "test-project", "version": "1.0.0"}'
    }
    
    # Test 1: Regular feedback without attachments
    print("\n1️⃣ Testing regular feedback (no attachments)...")
    try:
        # This should use the EditCode function
        response = agent.send_feedback(
            feedback="Add a header to the HTML",
            attached_files=[],
            session_data=session_data
        )
        print("   ✅ Regular feedback processed successfully")
    except Exception as e:
        print(f"   ❌ Regular feedback failed: {e}")
    
    # Test 2: PDF attachment
    print("\n2️⃣ Testing PDF attachment...")
    mock_pdf = {
        'name': 'design.pdf',
        'type': 'application/pdf',
        'size': 1024,
        'data': base64.b64encode(b'mock pdf design document').decode()
    }
    
    try:
        # This should use the EditCodeWithPdf function
        response = agent.send_feedback(
            feedback="Implement the design from the PDF",
            attached_files=[mock_pdf],
            session_data=session_data
        )
        print("   ✅ PDF attachment processed successfully")
    except Exception as e:
        print(f"   ❌ PDF attachment failed: {e}")
    
    # Test 3: Image attachment
    print("\n3️⃣ Testing Image attachment...")
    mock_image = {
        'name': 'mockup.jpg',
        'type': 'image/jpeg',
        'size': 2048,
        'data': base64.b64encode(b'mock image design').decode()
    }
    
    try:
        # This should use the EditCodeWithImage function
        response = agent.send_feedback(
            feedback="Recreate this design",
            attached_files=[mock_image],
            session_data=session_data
        )
        print("   ✅ Image attachment processed successfully")
    except Exception as e:
        print(f"   ❌ Image attachment failed: {e}")
    
    print("\n🎉 Agent multimodal integration test complete!")

if __name__ == "__main__":
    test_agent_multimodal()
