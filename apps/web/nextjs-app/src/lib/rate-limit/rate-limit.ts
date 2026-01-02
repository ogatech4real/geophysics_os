/**
 * Rate limiting utility
 * Supports Upstash Redis (production) or in-memory fallback (development)
 */

interface RateLimitResult {
  success: boolean;
  limit: number;
  remaining: number;
  reset: number;
}

interface RateLimiter {
  limit(identifier: string): Promise<RateLimitResult>;
}

/**
 * In-memory rate limiter (fallback for development)
 * WARNING: Resets on deploy/restart, not suitable for production
 */
class InMemoryRateLimiter implements RateLimiter {
  private store: Map<string, { count: number; resetAt: number }> = new Map();
  private windowMs: number;
  private maxRequests: number;

  constructor(maxRequests: number, windowMs: number) {
    this.maxRequests = maxRequests;
    this.windowMs = windowMs;
  }

  async limit(identifier: string): Promise<RateLimitResult> {
    const now = Date.now();
    const key = identifier;
    const record = this.store.get(key);

    // Clean up expired entries periodically
    if (this.store.size > 1000) {
      for (const [k, v] of this.store.entries()) {
        if (v.resetAt < now) {
          this.store.delete(k);
        }
      }
    }

    if (!record || record.resetAt < now) {
      // New window
      this.store.set(key, {
        count: 1,
        resetAt: now + this.windowMs,
      });
      return {
        success: true,
        limit: this.maxRequests,
        remaining: this.maxRequests - 1,
        reset: now + this.windowMs,
      };
    }

    if (record.count >= this.maxRequests) {
      return {
        success: false,
        limit: this.maxRequests,
        remaining: 0,
        reset: record.resetAt,
      };
    }

    record.count++;
    return {
      success: true,
      limit: this.maxRequests,
      remaining: this.maxRequests - record.count,
      reset: record.resetAt,
    };
  }
}

/**
 * Upstash Redis rate limiter (production)
 */
class UpstashRateLimiter implements RateLimiter {
  private url: string;
  private token: string;
  private maxRequests: number;
  private windowMs: number;

  constructor(maxRequests: number, windowMs: number) {
    const url = process.env.UPSTASH_REDIS_REST_URL;
    const token = process.env.UPSTASH_REDIS_REST_TOKEN;

    if (!url || !token) {
      throw new Error("Upstash Redis credentials not configured");
    }

    this.url = url;
    this.token = token;
    this.maxRequests = maxRequests;
    this.windowMs = windowMs;
  }

  async limit(identifier: string): Promise<RateLimitResult> {
    const now = Date.now();
    const windowStart = Math.floor(now / this.windowMs) * this.windowMs;
    const key = `ratelimit:${identifier}:${windowStart}`;

    try {
      // Use Upstash REST API
      const response = await fetch(`${this.url}/pipeline`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${this.token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify([
          ["INCR", key],
          ["EXPIRE", key, Math.ceil(this.windowMs / 1000)],
          ["GET", key],
        ]),
      });

      if (!response.ok) {
        throw new Error(`Upstash API error: ${response.statusText}`);
      }

      const data = await response.json();
      const count = parseInt(data[2]?.result || "0", 10);

      const success = count <= this.maxRequests;
      const reset = windowStart + this.windowMs;

      return {
        success,
        limit: this.maxRequests,
        remaining: Math.max(0, this.maxRequests - count),
        reset,
      };
    } catch (error) {
      console.error("Rate limit error (Upstash):", error);
      // Fail open (allow request) if rate limiting service is down
      return {
        success: true,
        limit: this.maxRequests,
        remaining: this.maxRequests,
        reset: now + this.windowMs,
      };
    }
  }
}

/**
 * Create rate limiter (Upstash if available, otherwise in-memory)
 */
export function createRateLimiter(maxRequests: number, windowMs: number): RateLimiter {
  const hasUpstash =
    process.env.UPSTASH_REDIS_REST_URL && process.env.UPSTASH_REDIS_REST_TOKEN;

  if (hasUpstash) {
    try {
      return new UpstashRateLimiter(maxRequests, windowMs);
    } catch (error) {
      console.warn("Failed to create Upstash rate limiter, falling back to in-memory:", error);
    }
  }

  return new InMemoryRateLimiter(maxRequests, windowMs);
}

/**
 * Pre-configured rate limiters
 */
export const rateLimiters = {
  // Auth endpoints: strict limits
  authIP: createRateLimiter(3, 60 * 1000), // 3/min per IP
  authEmail: createRateLimiter(5, 60 * 60 * 1000), // 5/hour per email
  signupIP: createRateLimiter(3, 60 * 60 * 1000), // 3/hour per IP
  signupEmail: createRateLimiter(1, 24 * 60 * 60 * 1000), // 1/day per email

  // Expensive endpoints
  aiUser: createRateLimiter(10, 60 * 1000), // 10/min per user
  aiIP: createRateLimiter(5, 60 * 1000), // 5/min per IP

  // Storage endpoints
  storageUploadUser: createRateLimiter(20, 60 * 1000), // 20/min per user
  storageUploadIP: createRateLimiter(10, 60 * 1000), // 10/min per IP
  storageDownloadUser: createRateLimiter(30, 60 * 1000), // 30/min per user
  storageDownloadIP: createRateLimiter(15, 60 * 1000), // 15/min per IP

  // Standard endpoints
  runsPostUser: createRateLimiter(20, 60 * 1000), // 20/min per user
  runsPostIP: createRateLimiter(10, 60 * 1000), // 10/min per IP
  runsGetUser: createRateLimiter(60, 60 * 1000), // 60/min per user
  runsGetIP: createRateLimiter(30, 60 * 1000), // 30/min per IP

  // Default
  defaultUser: createRateLimiter(60, 60 * 1000), // 60/min per user
  defaultIP: createRateLimiter(30, 60 * 1000), // 30/min per IP
};

