import { NextRequest, NextResponse } from "next/server";

import { trustedRequest } from "../../origin";

const external = process.env.NEXUS_PUBLIC_ORIGIN;
const cookie = external ? "__Host-nexus_session" : "nexus_session";
const root = process.env.NEXUS_API_URL || "http://127.0.0.1:8000";
async function route(
  req: NextRequest,
  ctx: { params: Promise<{ path: string[] }> },
) {
  const { path } = await ctx.params;
  const name = path.join("/");
  if (
    req.headers.get("x-nexus-client") !== "workspace" ||
    path.some((p) => !/^[-_a-zA-Z0-9]+$/.test(p)) ||
    !["auth", "projects"].includes(path[0]) ||
    !trustedRequest(req.headers, req.nextUrl.protocol, req.method, external)
  ) {
    return new NextResponse(null, { status: 403 });
  }
  const token = req.cookies.get(cookie)?.value;
  const headers = new Headers();
  const type = req.headers.get("content-type");
  if (type) headers.set("Content-Type", type);
  if (token) headers.set("Authorization", "Bearer " + token);
  const options = {
    httpOnly: true,
    path: "/",
    sameSite: "strict" as const,
    secure: !!external || req.nextUrl.protocol === "https:",
  };
  try {
    const limit = 1200000;
    const chunks: Uint8Array<ArrayBuffer>[] = [];
    let length = 0;
    const reader = req.body?.getReader();
    if (reader) {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        length += value.byteLength;
        if (length > limit) {
          await reader.cancel();
          return NextResponse.json(
            { error: { message: "Request too large." } },
            { status: 413 },
          );
        }
        chunks.push(new Uint8Array(value));
      }
    }
    const upstream = await fetch(
      root + "/api/v1/" + name + req.nextUrl.search,
      {
        method: req.method,
        headers,
        cache: "no-store",
        redirect: "error",
        body: reader ? await new Blob(chunks).arrayBuffer() : undefined,
        signal: req.signal,
      },
    );
    const outgoing = {
      "Content-Type":
        upstream.headers.get("content-type") || "application/json",
      "Cache-Control": "no-store",
    };
    const id = upstream.headers.get("x-request-id");
    if (id) Object.assign(outgoing, { "X-Request-ID": id });
    if (name === "auth/login" && upstream.ok) {
      const session = await upstream.json();
      const response = new NextResponse(null, {
        status: 204,
        headers: outgoing,
      });
      response.cookies.set(cookie, session.access_token, {
        ...options,
        maxAge: session.expires_in,
      });
      return response;
    }
    const response = new NextResponse(upstream.body, {
      status: upstream.status,
      headers: outgoing,
    });
    if (["auth/logout", "auth/logout-all"].includes(name) || upstream.status === 401)
      response.cookies.set(cookie, "", { ...options, maxAge: 0 });
    return response;
  } catch {
    return NextResponse.json(
      {
        error: {
          message:
            "Nexus API unavailable. Please try again shortly.",
        },
      },
      { status: 503 },
    );
  }
}
export {
  route as GET,
  route as POST,
  route as DELETE,
  route as PATCH,
  route as PUT,
};
