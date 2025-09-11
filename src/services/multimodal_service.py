"""
Multimodal service for handling PDF and image processing with BAML.
"""
import base64
import logging
from typing import Optional, Dict, Any, List
from baml_py import Pdf, Image

logger = logging.getLogger(__name__)


class MultimodalService:
    """Service for processing multimodal content (PDF, images) for BAML functions."""
    
    @staticmethod
    def process_attached_files(attached_files: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Process attached files and separate them by type for BAML function calls.
        
        Args:
            attached_files: List of file dictionaries with name, type, size, data
            
        Returns:
            Dictionary containing processed files categorized by type
        """
        result = {
            "pdf_files": [],
            "image_files": [],
            "other_files": [],
            "has_pdf": False,
            "has_images": False
        }
        
        for file_info in attached_files:
            file_type = file_info.get("type", "").lower()
            file_data = file_info.get("data", "")
            file_name = file_info.get("name", "unknown")
            
            try:
                if file_type == "application/pdf":
                    pdf_obj = MultimodalService._create_pdf_object(file_data, file_type)
                    if pdf_obj:
                        result["pdf_files"].append({
                            "name": file_name,
                            "pdf_object": pdf_obj,
                            "original_data": file_info
                        })
                        result["has_pdf"] = True
                        logger.info(f"Successfully processed PDF file: {file_name}")
                    
                elif file_type.startswith("image/"):
                    image_obj = MultimodalService._create_image_object(file_data, file_type)
                    if image_obj:
                        result["image_files"].append({
                            "name": file_name,
                            "image_object": image_obj,
                            "original_data": file_info
                        })
                        result["has_images"] = True
                        logger.info(f"Successfully processed image file: {file_name}")
                    
                else:
                    result["other_files"].append(file_info)
                    logger.info(f"Processed other file type: {file_name} ({file_type})")
                    
            except Exception as e:
                logger.error(f"Error processing file {file_name}: {str(e)}")
                result["other_files"].append(file_info)
        
        return result
    
    @staticmethod
    def _create_pdf_object(base64_data: str, mime_type: str) -> Optional[Pdf]:
        """
        Create a BAML Pdf object from base64 data.
        
        Args:
            base64_data: Base64 encoded PDF data
            mime_type: MIME type of the file
            
        Returns:
            Pdf object or None if creation fails
        """
        try:
            # Remove data URL prefix if present
            if base64_data.startswith("data:"):
                base64_data = base64_data.split(",", 1)[1]
            
            # Validate base64 data
            base64.b64decode(base64_data, validate=True)
            
            # Create Pdf object using BAML
            pdf_obj = Pdf.from_base64(base64_data)
            return pdf_obj
            
        except Exception as e:
            logger.error(f"Failed to create PDF object: {str(e)}")
            return None
    
    @staticmethod
    def _create_image_object(base64_data: str, mime_type: str) -> Optional[Image]:
        """
        Create a BAML Image object from base64 data.
        
        Args:
            base64_data: Base64 encoded image data
            mime_type: MIME type of the file
            
        Returns:
            Image object or None if creation fails
        """
        try:
            # Remove data URL prefix if present
            if base64_data.startswith("data:"):
                base64_data = base64_data.split(",", 1)[1]
            
            # Validate base64 data
            base64.b64decode(base64_data, validate=True)
            
            # Create Image object using BAML
            image_obj = Image.from_base64(mime_type, base64_data)
            return image_obj
            
        except Exception as e:
            logger.error(f"Failed to create Image object: {str(e)}")
            return None
    
    @staticmethod
    def create_file_description(processed_files: Dict[str, Any]) -> str:
        """
        Create a description of attached files for inclusion in feedback.
        
        Args:
            processed_files: Result from process_attached_files()
            
        Returns:
            String description of attached files
        """
        descriptions = []
        
        # PDF files
        for pdf_file in processed_files["pdf_files"]:
            descriptions.append(f"PDF file: {pdf_file['name']}")
        
        # Image files
        for image_file in processed_files["image_files"]:
            descriptions.append(f"Image file: {image_file['name']}")
        
        # Other files
        for other_file in processed_files["other_files"]:
            file_name = other_file.get("name", "unknown")
            file_type = other_file.get("type", "unknown")
            file_size = other_file.get("size", 0)
            descriptions.append(f"File: {file_name} ({file_type}, {file_size} bytes)")
        
        if descriptions:
            return "\n\nAttached files:\n" + "\n".join(descriptions) + \
                   "\nPlease consider these files when implementing the requested changes."
        
        return ""
    
    @staticmethod
    def get_baml_function_params(processed_files: Dict[str, Any]) -> Dict[str, Any]:
        """
        Prepare parameters for BAML function calls based on processed files.
        
        Args:
            processed_files: Result from process_attached_files()
            
        Returns:
            Dictionary with parameters for different BAML function types
        """
        params = {
            "has_multimodal": processed_files["has_pdf"] or processed_files["has_images"],
            "pdf_object": None,
            "image_object": None,
            "attached_files": []
        }
        
        # Get first PDF if available (for single PDF functions)
        if processed_files["pdf_files"]:
            params["pdf_object"] = processed_files["pdf_files"][0]["pdf_object"]
        
        # Get first image if available (for single image functions)
        if processed_files["image_files"]:
            params["image_object"] = processed_files["image_files"][0]["image_object"]
        
        # Convert back to original format for compatibility
        all_files = []
        for pdf_file in processed_files["pdf_files"]:
            all_files.append(pdf_file["original_data"])
        for image_file in processed_files["image_files"]:
            all_files.append(image_file["original_data"])
        for other_file in processed_files["other_files"]:
            all_files.append(other_file)
        
        params["attached_files"] = all_files
        
        return params

    @staticmethod
    def get_function_and_processed_files(attached_files: Optional[List[Dict[str, Any]]]) -> tuple[str, List[Any]]:
        """
        Process attached files and determine which BAML function to use.
        
        Args:
            attached_files: List of file dictionaries with name, type, size, data
            
        Returns:
            Tuple of (function_name, processed_files_for_baml)
        """
        if not attached_files:
            return "EditCode", []
        
        try:
            # Process the attached files
            processed_files = MultimodalService.process_attached_files(attached_files)
            
            # Determine which function to use based on file types
            if processed_files["has_pdf"]:
                # Use PDF function and return first PDF object
                pdf_object = processed_files["pdf_files"][0]["pdf_object"] if processed_files["pdf_files"] else None
                return "EditCodeWithPdf", [pdf_object] if pdf_object else []
            elif processed_files["has_images"]:
                # Use Image function and return first image object
                image_object = processed_files["image_files"][0]["image_object"] if processed_files["image_files"] else None
                return "EditCodeWithImage", [image_object] if image_object else []
            else:
                # No multimodal files, use regular function with original attached files
                return "EditCode", attached_files
                
        except Exception as e:
            logger.error(f"Error in get_function_and_processed_files: {str(e)}")
            # Fallback to regular function with original files
            return "EditCode", attached_files or []
