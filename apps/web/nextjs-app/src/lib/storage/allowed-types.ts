/**
 * Storage hardening: Allowed content types per bucket
 * Prevents XSS-by-file-upload attacks
 */

export const ALLOWED_BUCKETS = ["artifacts", "datasets-raw", "datasets-norm", "datasets-input"] as const;

export type AllowedBucket = (typeof ALLOWED_BUCKETS)[number];

const ALLOWED_TYPES_BY_BUCKET: Record<AllowedBucket, string[]> = {
  artifacts: [
    "application/json",
    "image/png",
    "image/jpeg",
    "application/pdf",
    "application/zip",
    "application/x-hdf5",
    "application/x-numpy",
    "text/plain",
    "text/csv",
    // VTK formats
    "application/xml",
    "text/xml",
  ],
  "datasets-raw": [
    "text/csv",
    "application/json",
    "text/plain",
    "application/zip",
    // Add other raw data formats as needed
  ],
  "datasets-input": ["application/octet-stream"],
  "datasets-norm": [
    "application/json",
    "text/plain",
  ],
};

/**
 * Check if content type is allowed for a bucket
 */
export function isAllowedContentType(bucket: string, contentType: string): boolean {
  if (!ALLOWED_BUCKETS.includes(bucket as AllowedBucket)) {
    return false;
  }
  const allowed = ALLOWED_TYPES_BY_BUCKET[bucket as AllowedBucket];
  return allowed.includes(contentType);
}

/**
 * Check if bucket is in allowlist
 */
export function isAllowedBucket(bucket: string): bucket is AllowedBucket {
  return ALLOWED_BUCKETS.includes(bucket as AllowedBucket);
}

/**
 * Dangerous file types that should be blocked
 */
const DANGEROUS_EXTENSIONS = [".html", ".htm", ".svg", ".js", ".mjs", ".exe", ".sh", ".bat"];

/**
 * Check if file extension is dangerous
 */
export function isDangerousExtension(filename: string): boolean {
  const ext = filename.toLowerCase();
  return DANGEROUS_EXTENSIONS.some((dangerous) => ext.endsWith(dangerous));
}

