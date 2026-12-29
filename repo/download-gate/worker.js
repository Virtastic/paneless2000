// The door in front of the ISO. Cloudflare runs this; the file itself stays in a private OVHcloud bucket.
// A visitor passes Cloudflare's Turnstile check and is sent to a signed link that stops working after LINK_SECONDS.
const FILES = {
  iso: { key: "release-22/windows-2000-pixelbook-amd64.iso", label: "ISO image, release 22", size: "2.9 GB",
         sha256: "211702e8dfcd143672076045251c4a289007cb802b67a23655323ea25f342c6b" },
  update: { key: "release-22/Windows2000-Update-22.deb", label: "Update 22, for a machine that is already installed", size: "139 MB",
            sha256: "9d75bb7545f7d71bea9ae20c5dc15c545c5cd989713f124f3389f6e5fd981d35" },
};
const LINK_SECONDS = 3600;
const ACTION = "download";
const PAGE = "/paneless2000";

const enc = new TextEncoder();
const hex = (b) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
const sha = async (s) => hex(await crypto.subtle.digest("SHA-256", enc.encode(s)));
async function hmac(key, msg) {
  const k = await crypto.subtle.importKey("raw", key, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return crypto.subtle.sign("HMAC", k, enc.encode(msg));
}
const esc = (s) => encodeURIComponent(s).replace(/[!'()*]/g, (c) => "%" + c.charCodeAt(0).toString(16).toUpperCase());

async function sign({ host, region, key, id, secret, seconds, now }) {
  const stamp = now.toISOString().replace(/[-:]|\.\d{3}/g, "");
  const day = stamp.slice(0, 8);
  const scope = `${day}/${region}/s3/aws4_request`;
  const path = "/" + key.split("/").map(esc).join("/");
  const query = [
    ["X-Amz-Algorithm", "AWS4-HMAC-SHA256"],
    ["X-Amz-Credential", `${id}/${scope}`],
    ["X-Amz-Date", stamp],
    ["X-Amz-Expires", String(seconds)],
    ["X-Amz-SignedHeaders", "host"],
  ].map(([a, b]) => `${esc(a)}=${esc(b)}`).join("&");
  const request = ["GET", path, query, `host:${host}\n`, "host", "UNSIGNED-PAYLOAD"].join("\n");
  const text = ["AWS4-HMAC-SHA256", stamp, scope, await sha(request)].join("\n");
  let k = enc.encode("AWS4" + secret);
  for (const part of [day, region, "s3", "aws4_request"]) k = await hmac(k, part);
  return `https://${host}${path}?${query}&X-Amz-Signature=${hex(await hmac(k, text))}`;
}

const HEADERS = {
  "Content-Type": "text/html; charset=utf-8",
  "Cache-Control": "no-store",
  "X-Robots-Tag": "noindex, nofollow, noarchive",
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer",
  "Strict-Transport-Security": "max-age=31536000",
  "Content-Security-Policy":
    "default-src 'none'; script-src https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; " +
    "style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'",
};

function page(body, status = 200, extra = {}) {
  return new Response(`<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>Download Paneless 2000</title><style>
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#3a6ea5;color:#000;font:14px Tahoma,Verdana,sans-serif}
main{box-sizing:border-box;width:min(520px,calc(100vw - 24px));margin:12px 0;background:#d4d0c8;padding:3px;border:1px solid;border-color:#fff #404040 #404040 #fff}
h1{margin:0;padding:4px 6px;font-size:14px;color:#fff;background:linear-gradient(90deg,#0a246a,#a6caf0)}
form,section{padding:16px}label{display:block;margin:0 0 10px}small{display:block;margin-left:22px;overflow-wrap:anywhere;color:#333}
.cf-turnstile{margin:16px 0;min-height:65px}
button{font:inherit;padding:6px 20px;background:#d4d0c8;border:2px solid;border-color:#fff #404040 #404040 #fff;cursor:pointer}
button:active{border-color:#404040 #fff #fff #404040}a{color:#0a246a}</style></head>
<body><main><h1>Download Paneless 2000</h1>${body}</main></body></html>`, { status, headers: { ...HEADERS, ...extra } });
}
const message = (text, status, extra) => page(`<section><p>${text}</p><p><a href="${PAGE}">Back to the download page</a></p></section>`, status, extra);

function form(env) {
  const rows = Object.entries(FILES).map(([id, f], i) =>
    `<label><input type="radio" name="file" value="${id}"${i ? "" : " checked"}> ${f.label} (${f.size})<small>SHA-256: ${f.sha256}</small></label>`).join("");
  return page(`<form method="post" action="${PAGE}">${rows}
<div class="cf-turnstile" data-sitekey="${env.TURNSTILE_SITEKEY}" data-action="${ACTION}" data-theme="light"></div>
<button type="submit">Download</button>
<p>The check keeps out bots. Your download link stops working after a while.</p>
<noscript><p>Please turn on JavaScript. The check needs it.</p></noscript></form>
<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>`);
}

async function human(token, ip, env) {
  if (typeof token !== "string" || !token || token.length > 2048) return false;
  try {
    const r = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", {
      method: "POST", signal: AbortSignal.timeout(10000),
      body: new URLSearchParams({ secret: env.TURNSTILE_SECRET, response: token, remoteip: ip }),
    });
    const v = await r.json();
    return v.success === true && v.action === ACTION && v.hostname === env.HOSTNAME;
  } catch { return false; }
}

// "" when the link opens, otherwise the storage's own reason, such as AccessDenied.
async function refusal(link) {
  try {
    const r = await fetch(link, { headers: { Range: "bytes=0-0" }, cache: "no-store", signal: AbortSignal.timeout(10000) });
    if (r.status === 206 || r.status === 200) { await r.body?.cancel(); return ""; }
    if (r.status < 400) { await r.body?.cancel(); return `HTTP ${r.status}`; }
    return `HTTP ${r.status} ${/<Code>(\w{1,60})<\/Code>/.exec(await r.text())?.[1] || ""}`.trim();
  } catch { return "no answer"; }
}

async function fromKey(id, env) {
  if (!env.S3_ACCESS_KEY || !env.S3_SECRET_KEY) return { link: "", why: "missing" };
  const link = await sign({ host: env.S3_HOST, region: env.S3_REGION, key: FILES[id].key,
    id: env.S3_ACCESS_KEY.trim(), secret: env.S3_SECRET_KEY.trim(), seconds: LINK_SECONDS, now: new Date() });
  const why = await refusal(link);
  return why ? { link: "", why: `no access (${why})` } : { link, why: "works" };
}

const handler = {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/robots.txt") return new Response("User-agent: *\nDisallow: /\n", { headers: { "Content-Type": "text/plain" } });
    if (url.pathname === "/" || url.pathname === PAGE + "/") return new Response(null, { status: 302, headers: { Location: PAGE } });
    const status = url.pathname === PAGE + "/status";
    if (url.pathname !== PAGE && !status) return message("There is no such page.", 404);
    const ip = request.headers.get("CF-Connecting-IP") || "unknown";
    const post = request.method === "POST";
    if (!post && request.method !== "GET" && request.method !== "HEAD") return message("Not allowed.", 405, { Allow: "GET, HEAD, POST" });
    const { success } = await (post ? env.POST_LIMIT : env.VIEW_LIMIT).limit({ key: ip });
    if (!success) return message("Too many tries. Please wait a minute.", 429, { "Retry-After": "60" });
    if (status) {
      if (post) return message("Not allowed.", 405, { Allow: "GET, HEAD" });
      return new Response(`storage key: ${(await fromKey("iso", env)).why}\n`, { headers: { ...HEADERS, "Content-Type": "text/plain" } });
    }
    if (!post) return form(env);

    if (Number(request.headers.get("Content-Length") || 0) > 8192) return message("Not allowed.", 413);
    let data;
    try { data = await request.formData(); } catch { return message("Not allowed.", 400); }
    const id = data.get("file");
    if (typeof id !== "string" || !Object.hasOwn(FILES, id)) return message("There is no such file.", 400);
    if (!(await human(data.get("cf-turnstile-response"), ip, env))) return message("The check did not pass. Please try again.", 403);
    let { link } = await fromKey(id, env);
    // No storage key, or one without access: the link signed in advance (LINK_ISO, LINK_UPDATE, good until LINKS_END).
    if (!link && Date.now() < Date.parse(env.LINKS_END)) link = env["LINK_" + id.toUpperCase()] || "";
    if (!link) return message("Downloads are switched off at the moment. Please come back later.", 503);
    return new Response(null, { status: 303, headers: { Location: link, "Cache-Control": "no-store", "Referrer-Policy": "no-referrer" } });
  },
};
export default handler;
