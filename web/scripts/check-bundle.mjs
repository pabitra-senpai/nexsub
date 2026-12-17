// Verify that the bundle committed into the Python package matches the sources.
// CI runs this so `pip install nexsub[web] @ git+...` always serves current code.
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, readdirSync, rmSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const staticDir = resolve(root, "../src/nexsub/web/static");
const checkDir = resolve(root, "../src/nexsub/web/static.check");

function files(folder, base = folder) {
  if (!existsSync(folder)) return [];
  const found = [];
  for (const entry of readdirSync(folder)) {
    const path = join(folder, entry);
    if (statSync(path).isDirectory()) found.push(...files(path, base));
    else found.push(relative(base, path));
  }
  return found.sort();
}

rmSync(checkDir, { recursive: true, force: true });
execFileSync(process.platform === "win32" ? "npx.cmd" : "npx", ["vite", "build", "--outDir", checkDir], {
  cwd: root,
  stdio: "inherit",
});

const committed = files(staticDir).filter((name) => !name.startsWith("."));
const rebuilt = files(checkDir);
let ok = JSON.stringify(committed) === JSON.stringify(rebuilt);
if (!ok) {
  console.error("Bundle file list differs. Run: npm run build");
} else {
  for (const name of committed) {
    if (!readFileSync(join(staticDir, name)).equals(readFileSync(join(checkDir, name)))) {
      console.error(`Bundle file differs: ${name}. Run: npm run build`);
      ok = false;
    }
  }
}
rmSync(checkDir, { recursive: true, force: true });
if (!ok) process.exit(1);
console.log("Frontend bundle is up to date.");
