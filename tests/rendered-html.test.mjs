import assert from "node:assert/strict";
import test from "node:test";

const developmentPreviewMeta = /name=["']codex-preview["']/i;

async function render(path = "/") {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}-${path}`);
  const { default: worker } = await import(workerUrl.href);
  return worker.fetch(new Request(`http://localhost${path}`, { headers: { accept: "text/html" } }), {
    ASSETS: { fetch: async () => new Response("Not found", { status: 404 }) },
  }, { waitUntil() {}, passThroughOnException() {} });
}

for (const [path, title, marker] of [
  ["/", "Fire Risk Explorer", "Wildland fire risk"],
  ["/methodology", "Methodology", "Occurrence risk, not physical fire spread"],
  ["/report", "Technical Report", "No fabricated performance claims"],
]) {
  test(`server-renders ${path}`, async () => {
    const response = await render(path);
    assert.equal(response.status, 200);
    assert.match(response.headers.get("content-type") ?? "", /^text\/html\b/i);
    const html = await response.text();
    assert.match(html, new RegExp(`<title>[^<]*${title}[^<]*<\\/title>`, "i"));
    assert.match(html, new RegExp(marker, "i"));
    assert.doesNotMatch(html, developmentPreviewMeta);
    assert.doesNotMatch(html, /react-loading-skeleton|Your site is taking shape/i);
    assert.match(html, /Research software|validation gate|research fixture/i);
  });
}

test("health route exposes probability gate", async () => {
  const response = await render("/api/health");
  assert.equal(response.status, 200);
  const payload = await response.json();
  assert.equal(payload.probabilityReleaseEligible, false);
  assert.equal(payload.modelVersion, "global-v1-research-fixture.1");
});

test("FIRMS proxy never requires a browser-visible key", async () => {
  const response = await render("/api/firms?bbox=-112,56,-110,58&days=2");
  assert.equal(response.status, 200);
  const payload = await response.json();
  assert.equal(payload.configured, false);
  assert.deepEqual(payload.detections, []);
  assert.match(payload.warning, /not configured/i);
});
