import { type NextRequest, NextResponse } from "next/server";

/**
 * Online, this proves to the backend that a request came through this website, and tells it the
 * visitor's network address. Without PROXY_SECRET, as on your own computer, it does nothing.
 */
export function proxy(request: NextRequest) {
  const secret = process.env.PROXY_SECRET;
  if (!secret) return NextResponse.next();
  const headers = new Headers(request.headers);
  headers.set("x-proxy-secret", secret);
  // Vercel sets "x-real-ip" itself, so a visitor cannot choose it.
  headers.set("x-visitor-address", request.headers.get("x-real-ip") ?? "unknown");
  return NextResponse.next({ request: { headers } });
}

export const config = { matcher: "/api/v1/:path*" };
