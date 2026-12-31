// A TLS terminator may connect over loopback HTTP. Pin the public origin independently.
export function trustedRequest(
  headers: Headers,
  protocol: string,
  method: string,
  configured?: string,
) {
  const host = headers.get("host");
  const origin = headers.get("origin");
  if (!host || headers.get("sec-fetch-site") === "cross-site") return false;
  if (configured !== undefined) {
    if (
      !/^https:\/\/[a-z0-9.-]+$/.test(configured) ||
      configured !== "https://" + host
    )
      return false;
    return origin === configured || (method === "GET" && origin === null);
  }
  return origin === null || origin === protocol + "//" + host;
}
