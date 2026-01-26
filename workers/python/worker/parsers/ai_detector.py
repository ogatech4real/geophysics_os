"""
AI-assisted format detection (SAFE FALLBACK ONLY).

This module provides AI-assisted format detection as a fallback when
deterministic detection fails or has low confidence.

SAFETY MEASURES:
- Strict JSON schema validation
- Confidence thresholds (min 0.7)
- File hash caching
- Token limits (max 2000 tokens)
- Call limits (max 1 per file)
- Data redaction (remove sensitive data)
- AI outputs are ADVISORY only
- Parsing remains deterministic
"""

import json
import hashlib
import os
from typing import Dict, Any, Optional, Tuple
import requests
from .file_profiler import profile_file


# Cache for AI detection results (in-memory, keyed by file hash)
_ai_cache: Dict[str, Dict[str, Any]] = {}


def redact_sensitive_data(content: bytes, max_bytes: int = 2000) -> str:
    """Redact sensitive data from file content before sending to AI.
    
    Args:
        content: File content as bytes
        max_bytes: Maximum bytes to include (for token limits)
        
    Returns:
        Redacted text sample
    """
    try:
        text = content.decode("utf-8", errors="ignore")
        
        # Take only first max_bytes characters
        sample = text[:max_bytes]
        
        # Redact potential sensitive patterns (email, phone, coordinates)
        # This is a simple redaction - can be enhanced
        import re
        
        # Redact email-like patterns
        sample = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL_REDACTED]', sample)
        
        # Redact phone-like patterns
        sample = re.sub(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b', '[PHONE_REDACTED]', sample)
        
        # Redact long numeric sequences (potential coordinates or IDs)
        sample = re.sub(r'\b\d{10,}\b', '[NUMERIC_REDACTED]', sample)
        
        return sample
    
    except Exception:
        # If redaction fails, return empty string
        return ""


def get_file_hash(content: bytes) -> str:
    """Compute SHA256 hash of file content for caching.
    
    Args:
        content: File content as bytes
        
    Returns:
        SHA256 hash as hex string
    """
    return hashlib.sha256(content).hexdigest()


def get_cached_result(file_hash: str) -> Optional[Dict[str, Any]]:
    """Get cached AI detection result.
    
    Args:
        file_hash: SHA256 hash of file content
        
    Returns:
        Cached result or None
    """
    return _ai_cache.get(file_hash)


def cache_result(file_hash: str, result: Dict[str, Any]) -> None:
    """Cache AI detection result.
    
    Args:
        file_hash: SHA256 hash of file content
        result: Detection result to cache
    """
    _ai_cache[file_hash] = result


# JSON Schema for AI response validation
AI_DETECTION_SCHEMA = {
    "type": "object",
    "required": ["method", "format", "confidence", "reasoning"],
    "properties": {
        "method": {
            "type": "string",
            "enum": ["ert", "ip", "ert_ip", "seismic", "gpr", "magnetics", "gravity", "em", "unknown"]
        },
        "format": {
            "type": "string",
            "enum": ["csv", "excel_xlsx", "excel_xls", "json", "binary", "unknown"]
        },
        "equipment": {"type": "string"},
        "structure": {
            "type": "object",
            "properties": {
                "has_headers": {"type": "boolean"},
                "column_count": {"type": "integer"},
                "row_count": {"type": "integer"},
                "key_columns": {"type": "array", "items": {"type": "string"}},
                "data_types": {"type": "object"}
            }
        },
        "confidence": {
            "type": "number",
            "minimum": 0.0,
            "maximum": 1.0
        },
        "reasoning": {"type": "string"},
        "parsing_strategy": {"type": "string"},
        "warnings": {"type": "array", "items": {"type": "string"}}
    }
}


def validate_ai_response(response: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """Validate AI response against schema.
    
    Args:
        response: AI response dictionary
        
    Returns:
        (is_valid, error_message)
    """
    try:
        # Check required fields
        required = AI_DETECTION_SCHEMA["required"]
        for field in required:
            if field not in response:
                return False, f"Missing required field: {field}"
        
        # Check method enum
        if response["method"] not in AI_DETECTION_SCHEMA["properties"]["method"]["enum"]:
            return False, f"Invalid method: {response['method']}"
        
        # Check format enum
        if response["format"] not in AI_DETECTION_SCHEMA["properties"]["format"]["enum"]:
            return False, f"Invalid format: {response['format']}"
        
        # Check confidence range
        confidence = response.get("confidence", 0.0)
        if not isinstance(confidence, (int, float)) or confidence < 0.0 or confidence > 1.0:
            return False, f"Invalid confidence: {confidence}"
        
        # Check confidence threshold (min 0.7 for AI)
        if confidence < 0.7:
            return False, f"Confidence below threshold: {confidence} < 0.7"
        
        return True, None
    
    except Exception as e:
        return False, f"Validation error: {e}"


def build_ai_prompt(file_content_sample: str, filename: Optional[str], deterministic_profile: Dict[str, Any]) -> str:
    """Build prompt for AI format detection.
    
    Args:
        file_content_sample: Redacted file content sample
        filename: Optional filename
        deterministic_profile: Results from deterministic profiling
        
    Returns:
        Prompt string
    """
    return f"""
You are a geophysical data format detection expert. Analyze this file and determine its format and method.

File name: {filename or "unknown"}
Deterministic detection result: {json.dumps(deterministic_profile, indent=2)}

File content sample (first 2000 characters, redacted):
{file_content_sample}

Analyze this file and determine:
1. Geophysical method (ERT, IP, ERT+IP, Seismic, GPR, Magnetics, Gravity, EM, or unknown)
2. File format (CSV, Excel XLSX, Excel XLS, JSON, Binary, or unknown)
3. Equipment/vendor (if identifiable from headers/metadata)
4. Data structure (columns, rows, organization)
5. Confidence level (0.0-1.0) - MUST be >= 0.7

Return ONLY valid JSON with this exact structure:
{{
  "method": "ert" | "ip" | "ert_ip" | "seismic" | "gpr" | "magnetics" | "gravity" | "em" | "unknown",
  "format": "csv" | "excel_xlsx" | "excel_xls" | "json" | "binary" | "unknown",
  "equipment": "syscal" | "agi" | "unknown" | ...,
  "structure": {{
    "has_headers": true/false,
    "column_count": number,
    "row_count": number (if determinable),
    "key_columns": ["column1", "column2", ...],
    "data_types": {{"column1": "float", ...}}
  }},
  "confidence": 0.7-1.0,
  "reasoning": "Explanation of detection",
  "parsing_strategy": "suggested approach",
  "warnings": ["any issues or limitations"]
}}

IMPORTANT:
- Confidence MUST be >= 0.7
- Return ONLY JSON, no markdown
- Base analysis on file content, not assumptions
""".strip()


def call_openai_api(prompt: str, api_key: str, max_tokens: int = 2000) -> Dict[str, Any]:
    """Call OpenAI API for format detection.
    
    Args:
        prompt: Prompt string
        api_key: OpenAI API key
        max_tokens: Maximum tokens (default 2000)
        
    Returns:
        Parsed JSON response
        
    Raises:
        ValueError: If API call fails or response invalid
    """
    url = "https://api.openai.com/v1/chat/completions"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "model": "gpt-4o-mini",  # Use cost-effective model
        "messages": [
            {"role": "system", "content": "Return ONLY JSON. No markdown, no explanations."},
            {"role": "user", "content": prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,  # Low temperature for deterministic outputs
        "max_tokens": max_tokens,
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content")
        
        if not content:
            raise ValueError("Empty response from OpenAI")
        
        # Parse JSON
        try:
            result = json.loads(content)
        except json.JSONDecodeError as e:
            raise ValueError(f"Failed to parse OpenAI response as JSON: {e}")
        
        return result
    
    except requests.RequestException as e:
        raise ValueError(f"OpenAI API error: {e}")
    except Exception as e:
        raise ValueError(f"Unexpected error calling OpenAI: {e}")


def detect_with_ai(
    content: bytes,
    filename: Optional[str] = None,
    deterministic_profile: Optional[Dict[str, Any]] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Detect format using AI (SAFE FALLBACK).
    
    This function should ONLY be called when:
    - Deterministic detection confidence < 0.5
    - No parser available for detected format
    - Parsing fails with unknown format
    
    SAFETY MEASURES:
    - Caching by file hash (max 1 call per file)
    - Token limits (max 2000)
    - Confidence thresholds (min 0.7)
    - Schema validation
    - Data redaction
    
    Args:
        content: File content as bytes
        filename: Optional filename
        deterministic_profile: Results from deterministic profiling
        api_key: OpenAI API key (if None, uses OPENAI_API_KEY env var)
        
    Returns:
        Detection result with method, format, confidence
        
    Raises:
        ValueError: If API key missing, validation fails, or API call fails
    """
    # Get API key
    if not api_key:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not set and not provided")
    
    # Check cache (by file hash)
    file_hash = get_file_hash(content)
    cached = get_cached_result(file_hash)
    if cached:
        return cached
    
    # Get deterministic profile if not provided
    if not deterministic_profile:
        deterministic_profile = profile_file(content, filename)
    
    # Redact sensitive data
    redacted_content = redact_sensitive_data(content, max_bytes=2000)
    
    # Build prompt
    prompt = build_ai_prompt(redacted_content, filename, deterministic_profile)
    
    # Call OpenAI API
    try:
        ai_response = call_openai_api(prompt, api_key, max_tokens=2000)
    except Exception as e:
        raise ValueError(f"AI detection failed: {e}")
    
    # Validate response
    is_valid, error_msg = validate_ai_response(ai_response)
    if not is_valid:
        raise ValueError(f"AI response validation failed: {error_msg}")
    
    # Build result
    result = {
        "method": ai_response["method"],
        "format": ai_response["format"],
        "confidence": ai_response["confidence"],
        "equipment": ai_response.get("equipment", "unknown"),
        "structure": ai_response.get("structure", {}),
        "reasoning": ai_response.get("reasoning", ""),
        "parsing_strategy": ai_response.get("parsing_strategy", ""),
        "warnings": ai_response.get("warnings", []),
        "signals": [f"AI detection: {ai_response.get('reasoning', '')}"],
        "source": "ai",
    }
    
    # Cache result
    cache_result(file_hash, result)
    
    return result
