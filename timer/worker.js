// UK-POPS timer, a Cloudflare Worker (docs/adr/0005-nightly-lead-finders.md).
//
// GitHub's own schedule can start workflows hours late, or not at all, when GitHub is busy
// (as OEVM found; its ADR 0024). So at the time in wrangler.toml ([triggers] crons) this
// Worker asks GitHub to start the "Find leads" workflow on main. It only starts the
// workflow: it never contacts PlanIt or a council. The workflow itself checks that it is
// inside PlanIt's overnight window and that tonight's run has not already happened.
//
// It uses one Worker secret, GITHUB_DISPATCH_TOKEN: a fine-grained GitHub token for this
// repository only, with Actions read and write and nothing else. It has no web address of
// its own that does anything: every request gets 404.
//
// Cloudflare deploys this folder from main through its Git integration
// (docs/GITHUB_SETTINGS.md, "The nightly timer").

export const DISPATCH_URL =
  "https://api.github.com/repos/MCRDavid/UK-POPS/actions/workflows/find-leads.yml/dispatches";
export const DISPATCH_BODY = { ref: "main", inputs: { started_by: "timer" } };
// GitHub may be briefly unavailable: try up to three times, a minute apart. A refusal such
// as a wrong or expired token is not retried.
const ATTEMPTS = 3;
const RETRY_AFTER_MS = 60_000;
const RETRIED = new Set([429, 500, 502, 503, 504]);

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// Asks GitHub to start Find leads. Throws if it could not, so the failure shows in the
// Worker's Cron Events; the message never includes the token.
export async function startFindLeads(env, { sleep = wait, fetcher = fetch } = {}) {
  const token = env?.GITHUB_DISPATCH_TOKEN;
  if (typeof token !== "string" || token === "") {
    throw new Error("GITHUB_DISPATCH_TOKEN is not set, so Find leads was not started.");
  }
  let problem = "";
  for (let attempt = 1; attempt <= ATTEMPTS; attempt += 1) {
    if (attempt > 1) await sleep(RETRY_AFTER_MS);
    let response;
    try {
      response = await fetcher(DISPATCH_URL, {
        method: "POST",
        headers: {
          accept: "application/vnd.github+json",
          authorization: `Bearer ${token}`,
          "content-type": "application/json",
          "user-agent": "UK-POPS timer (+https://github.com/MCRDavid/UK-POPS)",
          "x-github-api-version": "2022-11-28",
        },
        body: JSON.stringify(DISPATCH_BODY),
      });
    } catch {
      problem = "GitHub could not be reached";
      continue;
    }
    if (response.ok) return attempt;
    problem = `GitHub answered HTTP ${response.status}`;
    if (!RETRIED.has(response.status)) break;
  }
  throw new Error(`Find leads was not started: ${problem}.`);
}

export default {
  // Awaited, so a failure marks the invocation as failed in the Worker's Cron Events.
  async scheduled(_controller, env) {
    await startFindLeads(env);
  },

  async fetch() {
    return new Response("Not found\n", {
      status: 404,
      headers: { "content-type": "text/plain; charset=utf-8" },
    });
  },
};
