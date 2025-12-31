"""
ZIP bundle generation utilities.

Creates deterministic, reproducible ZIP archives containing all artifacts for a run.
"""

import zipfile
import io
import json
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple, Optional
from .utils.storage import download_from_storage, parse_storage_uri


def create_bundle_readme(
    run_metadata: Dict[str, Any],
    artifacts: List[Dict[str, Any]],
    workflow_info: Dict[str, Any],
) -> str:
    """Create README.md content for ZIP bundle.
    
    Args:
        run_metadata: Run row from database
        artifacts: List of artifact rows
        workflow_info: Workflow information (name, version, etc.)
        
    Returns:
        README content as string
    """
    lines = [
        "# Geophysics OS Run Results Bundle",
        "",
        f"**Run ID:** {run_metadata.get('id', 'unknown')}",
        f"**Workflow:** {run_metadata.get('workflow_name', 'unknown')}",
        f"**Status:** {run_metadata.get('status', 'unknown')}",
        f"**Created:** {run_metadata.get('created_at', 'unknown')}",
        "",
        "## Provenance",
        "",
    ]
    
    # Add version information
    if run_metadata.get('workflow_version'):
        lines.append(f"- **Workflow Version:** {run_metadata['workflow_version']}")
    if run_metadata.get('engine_version'):
        lines.append(f"- **Engine Version:** {run_metadata['engine_version']}")
    if run_metadata.get('config_hash'):
        lines.append(f"- **Config Hash:** {run_metadata['config_hash']}")
    if run_metadata.get('raw_sha256'):
        lines.append(f"- **Raw Dataset SHA256:** {run_metadata['raw_sha256']}")
    if run_metadata.get('normalized_sha256'):
        lines.append(f"- **Normalized Dataset SHA256:** {run_metadata['normalized_sha256']}")
    
    lines.extend([
        "",
        "## Artifacts",
        "",
        "This bundle contains the following artifacts:",
        "",
        "| Type | Path | SHA256 | Content Type |",
        "|------|------|--------|--------------|",
    ])
    
    # Add artifact table rows
    for artifact in artifacts:
        artifact_type = artifact.get('type', 'unknown')
        artifact_path = artifact.get('path', 'unknown')
        artifact_hash = artifact.get('content_sha256', 'N/A')
        metadata = artifact.get('metadata', {})
        content_type = metadata.get('content_type', 'unknown')
        
        lines.append(f"| {artifact_type} | {artifact_path} | {artifact_hash[:16]}... | {content_type} |")
    
    lines.extend([
        "",
        "## Reproduction Instructions",
        "",
        "To reproduce these results:",
        "",
        "1. Ensure you have the same workflow version and engine version",
        "2. Use the same configuration (config_hash must match)",
        "3. Use the same raw dataset (raw_sha256 must match)",
        "4. Run the workflow with identical parameters",
        "",
        "**Note:** This bundle was generated deterministically. ",
        "All artifacts include provenance metadata for full traceability.",
        "",
        f"**Bundle Generated:** {datetime.now(timezone.utc).isoformat()}",
    ])
    
    return "\n".join(lines)


def create_deterministic_zip(
    artifacts: List[Dict[str, Any]],
    run_metadata: Dict[str, Any],
    workflow_info: Dict[str, Any],
    user_id: str,
    fixed_timestamp: Optional[datetime] = None,
) -> bytes:
    """Create a deterministic ZIP bundle from artifacts.
    
    Args:
        artifacts: List of artifact dictionaries with 'uri', 'type', 'path', 'content_sha256', 'metadata'
        run_metadata: Run metadata dictionary
        workflow_info: Workflow information
        user_id: User ID for path validation
        fixed_timestamp: Optional fixed timestamp for ZIP entries (defaults to run created_at)
        
    Returns:
        ZIP file as bytes
    """
    # Use fixed timestamp or run timestamp for deterministic ZIP entries
    if fixed_timestamp:
        zip_timestamp = fixed_timestamp
    else:
        created_at_str = run_metadata.get('created_at')
        if created_at_str:
            try:
                zip_timestamp = datetime.fromisoformat(created_at_str.replace('Z', '+00:00'))
            except:
                zip_timestamp = datetime.now(timezone.utc)
        else:
            zip_timestamp = datetime.now(timezone.utc)
    
    # Convert to ZIP-compatible timestamp tuple
    zip_time = (
        zip_timestamp.year,
        zip_timestamp.month,
        zip_timestamp.day,
        zip_timestamp.hour,
        zip_timestamp.minute,
        zip_timestamp.second,
    )
    
    # Create ZIP in memory
    zip_buffer = io.BytesIO()
    
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        # Sort artifacts by type and path for deterministic ordering
        sorted_artifacts = sorted(artifacts, key=lambda a: (a.get('type', ''), a.get('path', '')))
        
        # Download and add each artifact
        for artifact in sorted_artifacts:
            artifact_uri = artifact.get('uri')
            if not artifact_uri:
                continue
            
            try:
                # Download artifact content
                content = download_from_storage(artifact_uri, user_id)
                
                # Determine ZIP entry path (relative to bundle root)
                artifact_path = artifact.get('path', '')
                # Extract filename from path
                if '/' in artifact_path:
                    filename = artifact_path.split('/')[-1]
                else:
                    filename = artifact_path
                
                # Create directory structure: artifacts/{type}/{filename}
                artifact_type = artifact.get('type', 'unknown')
                zip_entry_path = f"artifacts/{artifact_type}/{filename}"
                
                # Add to ZIP with fixed timestamp
                zip_info = zipfile.ZipInfo(zip_entry_path)
                zip_info.date_time = zip_time
                zip_info.compress_type = zipfile.ZIP_DEFLATED
                zip_file.writestr(zip_info, content)
                
            except Exception as e:
                # Log error but continue with other artifacts
                print(f"Warning: Failed to add artifact {artifact_uri}: {e}")
                continue
        
        # Add README.md
        readme_content = create_bundle_readme(run_metadata, artifacts, workflow_info)
        readme_info = zipfile.ZipInfo("README.md")
        readme_info.date_time = zip_time
        readme_info.compress_type = zipfile.ZIP_DEFLATED
        zip_file.writestr(readme_info, readme_content.encode('utf-8'))
        
        # Add run metadata JSON
        run_metadata_json = json.dumps(run_metadata, indent=2, sort_keys=True)
        metadata_info = zipfile.ZipInfo("run_metadata.json")
        metadata_info.date_time = zip_time
        metadata_info.compress_type = zipfile.ZIP_DEFLATED
        zip_file.writestr(metadata_info, run_metadata_json.encode('utf-8'))
    
    zip_buffer.seek(0)
    return zip_buffer.read()


def compute_bundle_hash(zip_bytes: bytes) -> str:
    """Compute SHA-256 hash of ZIP bundle.
    
    Args:
        zip_bytes: ZIP file bytes
        
    Returns:
        SHA-256 hex digest
    """
    return hashlib.sha256(zip_bytes).hexdigest()

