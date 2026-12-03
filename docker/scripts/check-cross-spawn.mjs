import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

// Build-time gate over the immutable image, never over productive state mounts.
const [expected, ...roots] = process.argv.slice(2);
assert(expected && roots.length, "expected version and installation roots are required");
const rootDirectories = new Set(roots.map((root) => fs.realpathSync(root)));
const visited = new Set();
const copies = new Set();
const consumers = [];

function inspect(directory) {
  const real = fs.realpathSync(directory);
  if (visited.has(real)) return;
  visited.add(real);
  const manifest = path.join(real, "package.json");
  if (fs.existsSync(manifest)) {
    const metadata = JSON.parse(fs.readFileSync(manifest, "utf8"));
    if (metadata.name === "cross-spawn") {
      assert.equal(metadata.version, expected, `cross-spawn version mismatch: ${manifest}`);
      copies.add(manifest);
    }
    // Source trees also retain package manifests for build recipes; only root
    // applications and installed node_modules packages are runtime consumers.
    if ((rootDirectories.has(real) || real.includes(`${path.sep}node_modules${path.sep}`))
      && [metadata.dependencies, metadata.optionalDependencies, metadata.peerDependencies]
      .some((dependencies) => Object.hasOwn(dependencies ?? {}, "cross-spawn"))) {
      consumers.push(manifest);
    }
  }
  for (const entry of fs.readdirSync(real, { withFileTypes: true })) {
    const child = path.join(real, entry.name);
    if (entry.isDirectory() || (entry.isSymbolicLink()
      && fs.statSync(child, { throwIfNoEntry: false })?.isDirectory())) {
      inspect(child);
    }
  }
}

async function smoke(manifest) {
  const spawn = createRequire(manifest)(path.dirname(manifest));
  const values = ["space separated", 'quote"value', "&|%^", "line\nbreak", ""];
  const args = ["-e", "process.stdout.write(JSON.stringify(process.argv.slice(1)))", "--", ...values];
  const output = JSON.stringify(values);
  const result = spawn.sync(process.execPath, args, { encoding: "utf8", timeout: 10000 });
  assert(!result.error && result.status === 0 && result.stdout === output,
    `spawnSync argument preservation failed: ${manifest}`);
  const asyncOutput = await new Promise((resolve, reject) => {
    const child = spawn(process.execPath, args, { timeout: 10000 });
    let stdout = "";
    child.stdout.setEncoding("utf8");
    child.stdout.on("data", (chunk) => { stdout += chunk; });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code === 0) resolve(stdout);
      else reject(new Error(`spawn child exited with ${code}: ${manifest}`));
    });
  });
  assert.equal(asyncOutput, output, `spawn argument preservation failed: ${manifest}`);
  const missing = spawn.sync("/cross-spawn-smoke/nonexistent", [], { timeout: 10000 });
  assert.equal(missing.error?.code, "ENOENT", `spawnSync missing-command result failed: ${manifest}`);
}

for (const root of roots) inspect(root);
assert(copies.size > 0, "no cross-spawn installation found");
for (const manifest of consumers) {
  const resolved = fs.realpathSync(createRequire(manifest).resolve("cross-spawn/package.json"));
  assert(copies.has(resolved), `cross-spawn resolved outside scanned installations: ${manifest}`);
}
for (const manifest of copies) await smoke(manifest);
console.log(JSON.stringify({ version: expected, copies: copies.size, consumers: consumers.length, spawn_smoke: true }));
