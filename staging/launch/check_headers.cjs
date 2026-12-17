const assert = require("node:assert/strict");
const headers = require("../../frontend/security.cjs");
const preview = headers({});
assert.match(preview["Content-Security-Policy"], /frame-ancestors 'self' https:\/\/app\.emergent\.sh$/);
assert.equal(preview["X-Frame-Options"], undefined);
assert.equal(preview["X-Content-Type-Options"], "nosniff");
assert.equal(preview["Referrer-Policy"], "no-referrer");
assert.equal(headers({STUDIO_FRAME_ANCESTORS:"'self'"})["X-Frame-Options"],"SAMEORIGIN");
for (const origin of ["https://*.invalid","http://example.invalid","https://example.invalid/path","https://example.invalid;","https://user@example.invalid"]) {
  assert.throws(()=>headers({STUDIO_FRAME_ANCESTORS:origin}));
}
console.log("Preview policy checks passed");
