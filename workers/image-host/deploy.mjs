// Deploys image.nomercy.tv: worker.mjs next to this file, with the R2 bucket
// "media" bound as MEDIA, on the route image.nomercy.tv/*. A route (not a
// custom domain) because the proxied DNS record already exists; the route
// answers before Cloudflare tries the record's origin.
//
// Usage: node deploy.mjs <path to .env with CLOUDFLARE_API_KEY, CLOUDFLARE_EMAIL,
//        CLOUDFLARE_ACCOUNT_ID>
// Credentials are read from the file and never printed.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const envPath = process.argv[2];
const scriptName = "nomercy-image-host";
const pattern = "image.nomercy.tv/*";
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

const account = env.CLOUDFLARE_ACCOUNT_ID;
const [zone] = await call("GET", "/zones?name=nomercy.tv");
console.log("step 1 zone nomercy.tv found");

const form = new FormData();
form.append("metadata", new Blob([JSON.stringify({
  main_module: "worker.mjs",
  compatibility_date: "2026-12-01",
  bindings: [{ type: "r2_bucket", name: "MEDIA", bucket_name: "media" }],
})], { type: "application/json" }));
form.append("worker.mjs", new Blob([readFileSync(join(here, "worker.mjs"), "utf8")], { type: "application/javascript+module" }), "worker.mjs");
await call("PUT", `/accounts/${account}/workers/scripts/${scriptName}`, form);
console.log(`step 2 worker ${scriptName} uploaded`);

const routes = await call("GET", `/zones/${zone.id}/workers/routes`);
if (routes.some((r) => r.pattern === pattern && r.script === scriptName)) {
  console.log(`step 3 route ${pattern} already bound`);
} else {
  await call("POST", `/zones/${zone.id}/workers/routes`, JSON.stringify({ pattern, script: scriptName }), { "content-type": "application/json" });
  console.log(`step 3 route ${pattern} bound`);
}
