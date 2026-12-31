/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  experimental: {
    optimizePackageImports: ["framer-motion"],
  },
  async headers() {
    const privateRoutes = [
      "/api/:path*",
      "/auth/:path*",
      "/projects/:path*",
      "/runs/:path*",
      "/datasets/:path*",
      "/artifacts/:path*",
    ];
    return [
      ...privateRoutes.map((source) => ({
        source,
        headers: [
          { key: "Cache-Control", value: "private, no-store, max-age=0, must-revalidate" },
          { key: "Expires", value: "0" },
          { key: "Pragma", value: "no-cache" },
        ],
      })),
      {
        source: "/:path*",
        headers: [
          {
            key: "X-Frame-Options",
            value: "DENY",
          },
          {
            key: "X-Content-Type-Options",
            value: "nosniff",
          },
          {
            key: "Referrer-Policy",
            value: "strict-origin-when-cross-origin",
          },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=()",
          },
          {
            key: "Content-Security-Policy",
            // PHASE 0: Transitional CSP (allows unsafe-inline/eval for Next.js compatibility)
            // TODO: Phase 1 - Replace with nonce-based strict CSP
            value: [
              "default-src 'self'",
              "script-src 'self' 'unsafe-eval' 'unsafe-inline'", // Phase 0: Needed for Next.js
              "style-src 'self' 'unsafe-inline'", // Phase 0: Needed for Tailwind
              "img-src 'self' data: https:",
              "font-src 'self' data:",
              "connect-src 'self' https://*.supabase.co https://api.openai.com",
              "frame-src 'self' https://challenges.cloudflare.com", // Turnstile
            ].join("; "),
          },
          {
            key: "Strict-Transport-Security",
            value: "max-age=31536000; includeSubDomains", // Only if HTTPS
          },
        ],
      },
    ];
  },
};
export default nextConfig;
