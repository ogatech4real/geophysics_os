/**
 * Storage hardening: Path validation utilities
 */

/**
 * Validate storage path format and ownership
 */
export function validateStoragePath(
  path: string,
  userId: string
): { valid: boolean; error?: string } {
  // Must start with user ID
  const uidPrefix = userId + "/";
  if (!path.startsWith(uidPrefix)) {
    return { valid: false, error: "Path must start with user ID" };
  }

  // Reject empty object names, ambiguous separators, traversal, and control characters.
  if (path.endsWith("/") || path.includes("..") || path.includes("//") || path.includes("\\") || /[\x00-\x1f\x7f]/.test(path)) {
    return { valid: false, error: "Invalid path format (no path traversal)" };
  }

  // Max length
  if (path.length > 500) {
    return { valid: false, error: "Path too long (max 500 characters)" };
  }

  // No absolute paths
  if (path.startsWith("/")) {
    return { valid: false, error: "Path must be relative" };
  }

  return { valid: true };
}

/**
 * Validate artifact path format: userId/runId/...
 */
export function validateArtifactPath(
  path: string,
  userId: string
): { valid: boolean; error?: string; runId?: string } {
  // First validate basic path format
  const basicValidation = validateStoragePath(path, userId);
  if (!basicValidation.valid) {
    return basicValidation;
  }

  // Extract runId from path: userId/runId/...
  const runIdMatch = path.match(new RegExp(`^${userId}/([^/]+)/`));
  if (!runIdMatch) {
    return { valid: false, error: "Invalid artifact path format (expected userId/runId/...)" };
  }

  const runId = runIdMatch[1];

  // Validate UUID format
  const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  if (!uuidRegex.test(runId)) {
    return { valid: false, error: "Invalid run ID format (must be UUID)" };
  }

  return { valid: true, runId };
}

/**
 * Validate dataset path format: userId/datasetId/... or userId/...
 */
export function validateDatasetPath(
  path: string,
  userId: string
): { valid: boolean; error?: string; datasetId?: string } {
  // First validate basic path format
  const basicValidation = validateStoragePath(path, userId);
  if (!basicValidation.valid) {
    return basicValidation;
  }

  // Dataset paths can be userId/datasetId/... or just userId/...
  const datasetIdMatch = path.match(new RegExp(`^${userId}/([^/]+)/`));
  if (datasetIdMatch) {
    const datasetId = datasetIdMatch[1];
    // Validate UUID format if present
    const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
    if (uuidRegex.test(datasetId)) {
      return { valid: true, datasetId };
    }
  }

  // Allow userId/... (root level)
  return { valid: true };
}

