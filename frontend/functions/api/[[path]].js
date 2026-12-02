export async function onRequest(context) {
  const { request, env, params } = context;
  const origin = (env.WORKER_ORIGIN || "").replace(/\/$/, "");
  if (!origin) {
    return new Response(JSON.stringify({
      error: "WORKER_ORIGIN is not configured for Pages Functions proxy",
      hint: "Set WORKER_ORIGIN in Cloudflare Pages environment variables, or configure frontend API base URL to your Worker origin."
    }, null, 2), { status: 502, headers: { "Content-Type": "application/json; charset=utf-8" } });
  }

  const pathParts = params.path ? (Array.isArray(params.path) ? params.path : [params.path]) : [];
  const subpath = pathParts.map(encodeURIComponent).join("/");
  const url = new URL(request.url);
  const target = `${origin}/api/${subpath}${url.search}`;

  const headers = new Headers(request.headers);
  headers.delete("host");
  const init = {
    method: request.method,
    headers,
    body: ["GET", "HEAD"].includes(request.method) ? undefined : await request.arrayBuffer(),
    redirect: "manual",
  };
  return fetch(target, init);
}
