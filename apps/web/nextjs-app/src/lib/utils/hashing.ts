/**
 * Hashing utilities for deterministic config hashing.
 * 
 * Ensures reproducibility by creating canonical JSON hashes.
 */

import crypto from "crypto";

/**
 * Hash a configuration object deterministically.
 * 
 * Uses canonical JSON serialization (sorted keys, no whitespace variance)
 * to ensure same config always produces same hash.
 * 
 * @param config - Configuration object to hash
 * @returns SHA-256 hash as hex string
 */
export function hashConfig(config: object): string {
  // Canonical JSON: sorted keys, no whitespace variance
  const canonical = JSON.stringify(config, (_key, value) => {
    if (value && typeof value === "object" && !Array.isArray(value)) {
      return Object.fromEntries(Object.keys(value).sort().map(key => [key, value[key]]));
    }
    return value;
  });
  
  // Compute SHA-256 hash
  return crypto.createHash("sha256").update(canonical).digest("hex");
}

/**
 * Hash a string or buffer.
 * 
 * @param data - String or buffer to hash
 * @returns SHA-256 hash as hex string
 */
export function hashString(data: string | Buffer): string {
  const buffer = typeof data === "string" ? Buffer.from(data, "utf-8") : data;
  return crypto.createHash("sha256").update(buffer).digest("hex");
}

