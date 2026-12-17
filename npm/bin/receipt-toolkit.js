#!/usr/bin/env node
// Node wrapper: forwards to the Python receipt-toolkit CLI (PyPI).
// Tries the CLI on PATH, then `python3 -m receipt_toolkit`, then installs
// the package with pip --user and retries. Requires Python 3.10+.
const { spawnSync } = require("child_process");
const args = process.argv.slice(2);
function run(cmd, cmdArgs) {
  const r = spawnSync(cmd, cmdArgs, { stdio: "inherit" });
  if (r.error && r.error.code === "ENOENT") return null;
  process.exit(r.status === null ? 1 : r.status);
}
run("receipt-toolkit", args);
run("python3", ["-m", "receipt_toolkit", ...args]);
console.error("receipt-toolkit: installing the Python package (pip install --user receipt-toolkit)...");
const pip = spawnSync("python3", ["-m", "pip", "install", "--user", "receipt-toolkit"], { stdio: "inherit" });
if (pip.status !== 0) {
  console.error("receipt-toolkit: pip install failed. Install manually: pip install receipt-toolkit (Python 3.10+ required)");
  process.exit(1);
}
run("python3", ["-m", "receipt_toolkit", ...args]);
console.error("receipt-toolkit: could not run the Python CLI. See https://buildreceipt.com/receipt-maker");
process.exit(1);
