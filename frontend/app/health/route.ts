export const dynamic = "force-dynamic";

export async function GET() {
  let ready = false;
  try {
    const root = process.env.NEXUS_API_URL || "http://127.0.0.1:8000";
    const res = await fetch(root + "/health/ready", {
      signal: AbortSignal.timeout(3500),
      cache: "no-store",
      redirect: "error",
    });
    ready = res.ok && (await res.json()).ready === true;
  } catch {
    // Keep upstream hostnames and exception details private.
  }
  return Response.json(
    { ready },
    {
      status: ready ? 200 : 503,
      headers: { "Cache-Control": "no-store" },
    },
  );
}
