// Load a Pi extension or an OpenCode plugin with a fake host API, play a
// scenario in the current directory, and print what the host received.
// usage: node harness.mjs <pi|opencode-v2|opencode-v1> <file.ts> <scenario.json>
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const [kind, file, scenarioFile] = process.argv.slice(2);
const steps = JSON.parse(readFileSync(scenarioFile, "utf8"));
const mod = (await import(pathToFileURL(file).href)).default;
const out = [];

async function attempt(fn) {
  try {
    return { value: (await fn()) ?? null };
  } catch (error) {
    return { error: String(error.message) };
  }
}

if (kind === "pi") {
  const handlers = {};
  mod({ on: (name, fn) => (handlers[name] = fn) });
  for (const [event, payload] of steps) out.push(await attempt(() => handlers[event](payload, {})));
} else if (kind === "opencode-v2") {
  const hooks = {};
  const synthetic = [];
  let release;
  const stepsDone = new Promise((resolve) => (release = resolve));
  const ends = steps.filter(([event]) => event === "end").length;
  const ctx = {
    location: { directory: process.cwd() },
    tool: { hook: async (name, fn) => (hooks[name] = fn) },
    session: { synthetic: async (message) => synthetic.push(message) },
    event: {
      subscribe: () => ({
        async *[Symbol.asyncIterator]() {
          await stepsDone;
          for (let i = 0; i < ends; i++) yield { data: { sessionID: "s1" } };
        },
      }),
    },
  };
  const dispose = await mod.setup(ctx);
  for (const [event, payload] of steps) {
    if (event === "end") continue;
    out.push(await attempt(() => hooks[event](payload)));
    if (event === "execute.after") out.push({ value: payload.result ?? null });
  }
  release();
  await new Promise((resolve) => setTimeout(resolve, 3000));
  dispose();
  out.push({ synthetic });
} else {
  const hooks = await mod.server({ directory: process.cwd() });
  for (const [event, input, output] of steps) {
    out.push(await attempt(() => hooks[event](input, output)));
    out.push({ value: output });
  }
}
console.log(JSON.stringify(out));
