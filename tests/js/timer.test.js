// Tests for the timer Worker (timer/worker.js). GitHub is never contacted.
import assert from "node:assert/strict";
import { test } from "node:test";
import worker, { DISPATCH_BODY, DISPATCH_URL, startFindLeads } from "../../timer/worker.js";

const answers = (...statuses) => {
  const calls = [];
  const fetcher = async (url, init) => {
    calls.push({ url, init });
    const status = statuses.shift();
    if (status === "offline") throw new Error("offline");
    return { ok: status >= 200 && status < 300, status };
  };
  return { calls, fetcher };
};
const noWait = async () => {};

test("asks GitHub to start Find leads on main, saying the timer started it", async () => {
  const { calls, fetcher } = answers(204);
  assert.equal(await startFindLeads({ GITHUB_DISPATCH_TOKEN: "t" }, { fetcher, sleep: noWait }), 1);
  assert.equal(calls[0].url, DISPATCH_URL);
  assert.match(DISPATCH_URL, /MCRDavid\/UK-POPS\/actions\/workflows\/find-leads\.yml\/dispatches$/);
  assert.deepEqual(JSON.parse(calls[0].init.body), DISPATCH_BODY);
  assert.equal(DISPATCH_BODY.ref, "main");
  assert.equal(calls[0].init.headers.authorization, "Bearer t");
});

test("tries again when GitHub is busy or unreachable, up to three times", async () => {
  const { calls, fetcher } = answers("offline", 503, 204);
  assert.equal(await startFindLeads({ GITHUB_DISPATCH_TOKEN: "t" }, { fetcher, sleep: noWait }), 3);
  assert.equal(calls.length, 3);
});

test("a refusal is not retried and the error never shows the token", async () => {
  const { calls, fetcher } = answers(401, 204);
  await assert.rejects(
    startFindLeads({ GITHUB_DISPATCH_TOKEN: "secret-value" }, { fetcher, sleep: noWait }),
    (error) => error.message.includes("HTTP 401") && !error.message.includes("secret-value"),
  );
  assert.equal(calls.length, 1);
});

test("without a token nothing is sent", async () => {
  const { calls, fetcher } = answers(204);
  await assert.rejects(startFindLeads({}, { fetcher, sleep: noWait }), /not set/);
  assert.equal(calls.length, 0);
});

test("the Worker's web address does nothing", async () => {
  const response = await worker.fetch(new Request("https://example.invalid/anything"));
  assert.equal(response.status, 404);
});
