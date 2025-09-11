#!/usr/bin/env python3
"""
Test script to verify multimodal functionality works correctly
"""

import tempfile
import base64
from src.services.multimodal_service import MultimodalService

def test_multimodal_service():
    """Test the multimodal service functionality"""
    
    print("🧪 Testing MultimodalService...")
    
    # Initialize service
    service = MultimodalService()
    
    # Test 1: No attachments
    print("\n1️⃣ Testing with no attachments...")
    result = service.process_attached_files([])
    params = service.get_baml_function_params(result)
    print(f"   Has multimodal: {params['has_multimodal']}")
    print(f"   PDF object: {params['pdf_object']}")
    print(f"   Image object: {params['image_object']}")
    assert not params['has_multimodal']
    assert params['pdf_object'] is None
    assert params['image_object'] is None
    print("   ✅ No attachments test passed")
    
    # Test 2: Mock PDF file
    print("\n2️⃣ Testing with PDF attachment...")
    mock_pdf = {
        'name': 'test.pdf',
        'type': 'application/pdf',
        'size': 1024,
        'data': base64.b64encode(b'mock pdf content').decode()
    }
    
    result = service.process_attached_files([mock_pdf])
    params = service.get_baml_function_params(result)
    print(f"   Has multimodal: {params['has_multimodal']}")
    print(f"   PDF object: {params['pdf_object'] is not None}")
    print(f"   Image object: {params['image_object']}")
    assert params['has_multimodal']
    assert params['pdf_object'] is not None
    assert params['image_object'] is None
    print("   ✅ PDF attachment test passed")
    
    # Test 3: Mock Image file
    print("\n3️⃣ Testing with Image attachment...")
    mock_image = {
        'name': 'test.jpg',
        'type': 'image/jpeg',
        'size': 2048,
        'data': base64.b64encode(b'mock image content').decode()
    }
    
    result = service.process_attached_files([mock_image])
    params = service.get_baml_function_params(result)
    print(f"   Has multimodal: {params['has_multimodal']}")
    print(f"   PDF object: {params['pdf_object']}")
    print(f"   Image object: {params['image_object'] is not None}")
    assert params['has_multimodal']
    assert params['pdf_object'] is None
    assert params['image_object'] is not None
    print("   ✅ Image attachment test passed")
    
    # Test 4: Mixed files (should have both)
    print("\n4️⃣ Testing with mixed attachments...")
    result = service.process_attached_files([mock_pdf, mock_image])
    params = service.get_baml_function_params(result)
    print(f"   Has multimodal: {params['has_multimodal']}")
    print(f"   PDF object: {params['pdf_object'] is not None}")
    print(f"   Image object: {params['image_object'] is not None}")
    assert params['has_multimodal']
    assert params['pdf_object'] is not None  # Both should be available
    assert params['image_object'] is not None
    print("   ✅ Mixed attachments test passed")
    
    print("\n🎉 All MultimodalService tests passed!")

if __name__ == "__main__":
    test_multimodal_service()
