// Deploys the OBS share cleaner (index.html next to this file) as a Cloudflare
// Worker on its own hostname. The page runs in the browser only; the Worker
// just serves it. Same API pattern as infra/arcanum/cloud/discord-oauth/deploy.mjs.
//
// Usage: node deploy.mjs <path to .env with CLOUDFLARE_API_KEY, CLOUDFLARE_EMAIL,
//        CLOUDFLARE_ACCOUNT_ID> [hostname]
// Credentials are read from the file and never printed.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const envPath = process.argv[2];
const hostname = process.argv[3] ?? "obs-cleaner.nomnomz.bot";
const scriptName = "obs-cleaner";
if (!envPath) throw new Error("Pass the path of the .env file that holds the Cloudflare credentials.");

const env = {};
for (const line of readFileSync(envPath, "utf8").split(/\r?\n/)) {
  const match = /^\s*([A-Z0-9_]+)\s*=\s*(.*?)\s*$/.exec(line);
  if (match) env[match[1]] = match[2].replace(/^(["'])(.*)\1$/, "$2");
}
for (const key of ["CLOUDFLARE_API_KEY", "CLOUDFLARE_EMAIL", "CLOUDFLARE_ACCOUNT_ID"]) {
  if (!env[key]) throw new Error(`${key} is missing in the .env file.`);
}

const api = "https://api.cloudflare.com/client/v4";
const auth = { "X-Auth-Key": env.CLOUDFLARE_API_KEY, "X-Auth-Email": env.CLOUDFLARE_EMAIL };

async function call(method, path, body, headers = {}) {
  const res = await fetch(api + path, { method, headers: { ...auth, ...headers }, body });
  const json = await res.json().catch(() => ({}));
  if (!res.ok || !json.success) {
    const problem = (json.errors ?? []).map((e) => `${e.code} ${String(e.message).slice(0, 120)}`).join("; ");
    throw new Error(`${method} ${path.split("?")[0]} failed: HTTP ${res.status} ${problem}`);
  }
  return json.result;
}

const html = readFileSync(join(here, "index.html"), "utf8");
const worker = `const HTML = ${JSON.stringify(html)};
export default {
  fetch(request) {
    // The source download is the same page, so it runs offline exactly as served.
    const download = new URL(request.url).pathname === "/obs-cleaner.html";
    return new Response(HTML, {
      headers: {
        ...(download ? { "content-disposition": 'attachment; filename="obs-cleaner.html"' } : {}),
        "content-type": "text/html; charset=utf-8",
        "cache-control": "public, max-age=300",
        "x-content-type-options": "nosniff",
        "referrer-policy": "no-referrer",
        "content-security-policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; img-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'",
      },
    });
  },
};
`;

const account = env.CLOUDFLARE_ACCOUNT_ID;
const zoneName = hostname.split(".").slice(-2).join(".");
const [zone] = await call("GET", `/zones?name=${zoneName}`);
if (!zone) throw new Error(`Zone ${zoneName} is not on this Cloudflare account.`);
console.log(`step 1 zone ${zoneName} found`);

const form = new FormData();
form.append("metadata", new Blob([JSON.stringify({ main_module: "worker.mjs", compatibility_date: "2026-12-01" })], { type: "application/json" }));
form.append("worker.mjs", new Blob([worker], { type: "application/javascript+module" }), "worker.mjs");
await call("PUT", `/accounts/${account}/workers/scripts/${scriptName}`, form);
console.log(`step 2 worker ${scriptName} uploaded (${html.length} characters of page)`);

await call(
  "PUT",
  `/accounts/${account}/workers/domains`,
  JSON.stringify({ hostname, service: scriptName, zone_id: zone.id, environment: "production" }),
  { "content-type": "application/json" },
);
console.log(`step 3 https://${hostname}/ attached`);
