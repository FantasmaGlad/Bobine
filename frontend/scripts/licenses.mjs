import { cpSync, mkdirSync, readFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const frontend = join(dirname(fileURLToPath(import.meta.url)), "..");
const repository = join(frontend, "..");

function dependencyLicenses() {
  const { dependencies } = JSON.parse(readFileSync(join(frontend, "package.json"), "utf8"));
  return Object.keys(dependencies).sort().map((name) => {
    const folder = join(frontend, "node_modules", name);
    const file = readdirSync(folder).find((entry) => /^licen[cs]e(\.\w+)?$/i.test(entry));
    if (!file) throw new Error(`${name} ships no license text`);
    return [join(folder, file), `${name}.txt`];
  });
}

export function writeLicenses(target) {
  const texts = join(repository, "packaging", "licenses", "texts");
  const files = [
    [join(repository, "LICENSE"), "Bobine-MIT.txt"],
    [join(repository, "docs", "NOTICE.md"), "NOTICE.md"],
    ...readdirSync(texts).sort().map((name) => [join(texts, name), name]),
    ...dependencyLicenses(),
  ];
  mkdirSync(target, { recursive: true });
  for (const [source, name] of files) cpSync(source, join(target, name));
  return files.map(([, name]) => name);
}
