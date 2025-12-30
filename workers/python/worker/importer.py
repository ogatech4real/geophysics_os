"""
Importer (deterministic ingestion pipeline - skeleton)

Responsibilities:
- Fetch raw dataset file from Storage (raw_uri)
- Detect method/format with high confidence (headers, schema markers)
- Normalize into canonical internal schema
- Compute hashes (raw + normalized)
- Upload normalized output + QC artifacts
- Update datasets.normalized_uri and create artifacts rows
"""

def run_ingestion(job_payload: dict) -> dict:
    # Placeholder: implement storage download, parsing, normalization, QC
    return {"status": "not_implemented", "notes": "ingestion pipeline skeleton"}
