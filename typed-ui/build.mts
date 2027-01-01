// Run with Node 24 from any directory. TypeScript 5.9.3 must be on PATH.
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from "node:fs";
import { dirname, resolve, join } from "node:path";
import { fileURLToPath } from "node:url";
import { tmpdir } from "node:os";
import { execFileSync } from "node:child_process";

const dir = dirname(fileURLToPath(import.meta.url));
const read = (file: string) => readFileSync(file, "utf8");
const target: { path: string; start: string; end: string } = JSON.parse(read(join(dir, "target.json")));
const file = resolve(dir, "..", target.path);
const tmp = mkdtempSync(join(tmpdir(), "typed-ui-"));
try {
  const js = join(tmp, "output.js");
  execFileSync("tsc", ["-p", dir, "--outFile", js], { stdio: "inherit" });
  const original = read(file);
  const open = "/* Begin generated typed-ui */";
  const close = "/* End generated typed-ui */";
  let next = "// Generated from typed-ui/source.ts. Run node typed-ui/build.mts to refresh.\n" + read(js);
  if (target.start) {
    const marked = original.includes(open);
    const start = original.indexOf(marked ? open : target.start);
    const end = original.indexOf(marked ? close : target.end, start);
    if (start < 0 || end <= start) throw Error("Cannot locate the generated section");
    next = original.slice(0, start) + open + "\n" + read(js) + close +
      original.slice(marked ? end + close.length : end);
  }
  if (next !== original) {
    if (process.argv.includes("--check")) throw Error("Browser output is stale");
    writeFileSync(file, next);
  }
} finally {
  rmSync(tmp, { recursive: true, force: true });
}
