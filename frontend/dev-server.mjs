import { execFileSync, spawn } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const cwd = process.cwd();
const viteCli = fileURLToPath(new URL("./node_modules/vite/bin/vite.js", import.meta.url));
const command = ["build", "preview", "test"].includes(process.argv[2]) ? process.argv[2] : "dev";
const extraArgs = command === "dev" ? process.argv.slice(2) : process.argv.slice(3);
const viteArgs = command === "dev" ? extraArgs : [command, ...extraArgs];
const vitestCli = fileURLToPath(new URL("./node_modules/vitest/vitest.mjs", import.meta.url));
const cli = command === "test" ? vitestCli : viteCli;
const cliArgs = command === "test" ? ["run", ...extraArgs] : viteArgs;

if (process.platform !== "win32" || !cwd.includes("#")) {
  const child = spawn(process.execPath, [cli, ...cliArgs], {
    cwd,
    env: process.env,
    stdio: "inherit",
  });
  child.on("exit", (code) => process.exit(code ?? 0));
} else {
  const projectName = JSON.parse(readFileSync(path.join(cwd, "package.json"), "utf8")).name;
  const letters = [..."SZYXWVUTRQPONMLKJIHGF"];
  const existingAlias = letters.find((letter) => {
    const directPackage = path.join(`${letter}:\\`, "package.json");
    const nestedPackage = path.join(`${letter}:\\`, path.basename(cwd), "package.json");
    return [directPackage, nestedPackage].some((candidate) => {
      if (!existsSync(candidate)) return false;
      try {
        return JSON.parse(readFileSync(candidate, "utf8")).name === projectName;
      } catch {
        return false;
      }
    });
  });

  const availableLetter = existingAlias || letters.find((letter) => !existsSync(`${letter}:\\`));
  if (!availableLetter) {
    console.error("No hay una letra de unidad accesible para iniciar Vite en esta ruta de Windows.");
    process.exit(1);
  }

  const drive = `${availableLetter}:`;
  const workspaceRoot = path.dirname(cwd);
  const directRoot = `${drive}\\`;
  const nestedRoot = path.join(directRoot, path.basename(cwd));
  const mappedRoot = existsSync(path.join(directRoot, "package.json")) ? directRoot : nestedRoot;
  const mappedCli = command === "test"
    ? path.join(mappedRoot, "node_modules", "vitest", "vitest.mjs")
    : path.join(mappedRoot, "node_modules", "vite", "bin", "vite.js");
  const createdMapping = !existingAlias;
  if (createdMapping) execFileSync("subst.exe", [drive, workspaceRoot], { stdio: "inherit" });

  let child;
  try {
    const mappedArgs = command === "test"
      ? ["run", ...extraArgs]
      : command === "dev"
        ? [mappedRoot, ...viteArgs]
        : [command, mappedRoot, ...extraArgs];
    child = spawn(process.execPath, [mappedCli, ...mappedArgs], {
      cwd: mappedRoot,
      env: { ...process.env, SOMBRA_VITE_ROOT: mappedRoot },
      stdio: "inherit",
    });
    await new Promise((resolve) => child.on("exit", resolve));
  } finally {
    if (createdMapping) execFileSync("subst.exe", [drive, "/D"], { stdio: "ignore" });
  }
}
