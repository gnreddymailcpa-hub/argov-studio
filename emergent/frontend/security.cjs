// Preview only. Production framing is restricted at the HTTPS edge.
module.exports = function previewHeaders(env = process.env) {
  const frames = new Set(["'self'"]);
  const origins = env.STUDIO_FRAME_ANCESTORS ?? "https://app.emergent.sh";
  for (const value of origins.split(/\s+/)) {
    if (!value || value === "'self'") continue;
    const parsed = new URL(value);
    if (parsed.protocol !== "https:" || parsed.origin !== value || parsed.port ||
        !/^[a-z0-9.-]+$/.test(parsed.hostname)) {
      throw new Error("Set STUDIO_FRAME_ANCESTORS to exact HTTPS origins");
    }
    frames.add(value);
  }
  return {
    "Content-Security-Policy": "base-uri 'none'; object-src 'none'; frame-ancestors " + [...frames].join(" "),
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    ...(frames.size === 1 ? {"X-Frame-Options":"SAMEORIGIN"} : {})
  };
};
