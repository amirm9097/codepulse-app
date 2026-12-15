import type { NextConfig } from "next";
import { PHASE_PRODUCTION_BUILD } from "next/constants";

export default function createConfig(phase: string): NextConfig {
  if (phase === PHASE_PRODUCTION_BUILD) {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL?.trim();
    if (!apiUrl) {
      throw new Error(
        "NEXT_PUBLIC_API_URL is required for a production build. Set it to the full REST API base URL, including /api (for example https://api.example.com/api).",
      );
    }
    let parsed: URL;
    try {
      parsed = new URL(apiUrl);
    } catch {
      throw new Error("NEXT_PUBLIC_API_URL must be a valid absolute http:// or https:// URL.");
    }
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      throw new Error("NEXT_PUBLIC_API_URL must use http:// or https://.");
    }
    if (parsed.username || parsed.password) {
      throw new Error("NEXT_PUBLIC_API_URL must not contain credentials.");
    }
  }

  return {
    allowedDevOrigins: ["127.0.0.1", "localhost"],
    turbopack: {
      root: __dirname,
    },
    async headers() {
      return [
        {
          source: "/:path*",
          headers: [
            { key: "X-Content-Type-Options", value: "nosniff" },
            { key: "X-Frame-Options", value: "DENY" },
            { key: "Referrer-Policy", value: "same-origin" },
            { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
          ],
        },
      ];
    },
  };
}
