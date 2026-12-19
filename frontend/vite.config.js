import { execFileSync } from "node:child_process";
import path from "node:path";
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

const physicalRoot = fileURLToPath(new URL(".", import.meta.url));
const launchRoot = process.cwd();
const projectRoot = process.env.SOMBRA_VITE_ROOT || (process.platform === "win32" && launchRoot.includes("#")
  ? execFileSync("cmd.exe", ["/d", "/c", "for %I in (.) do @echo %~sI"], {
    cwd: physicalRoot,
    encoding: "utf8",
  }).trim()
  : launchRoot);

if (projectRoot !== physicalRoot) process.chdir(projectRoot);

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, projectRoot, "VITE_");
  return {
    root: projectRoot,
    plugins: [react()],
    // Resolve Vite's virtual client modules without preserving Windows symlinks.
    resolve: { preserveSymlinks: true },
    define: {
      "globalThis.__SOMBRA_API_URL__": JSON.stringify(env.VITE_API_URL || "http://localhost:8000"),
      "globalThis.__SOMBRA_DEV__": JSON.stringify(mode !== "production"),
    },
    server: {
      host: "127.0.0.1",
      fs: { strict: false },
      proxy: {
        "/api": {
          target: env.VITE_API_URL || "http://localhost:8000",
          changeOrigin: true,
        },
        "/uploads": {
          target: env.VITE_API_URL || "http://localhost:8000",
          changeOrigin: true,
        },
      },
    },
    test: {
      setupFiles: path.join(projectRoot, "src", "test", "setup.js"),
      clearMocks: true,
    },
  };
});
