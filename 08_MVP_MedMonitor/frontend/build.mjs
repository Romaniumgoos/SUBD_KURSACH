// Сборка клиентского приложения: node build.mjs [--watch]
import * as esbuild from "esbuild";
import { cpSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";

mkdirSync("dist", { recursive: true });
cpSync("public", "dist", { recursive: true });
const stamp = Date.now();
const html = readFileSync("dist/index.html", "utf8")
  .replace('"/app.css"', `"/app.css?v=${stamp}"`)
  .replace('"/app.js"', `"/app.js?v=${stamp}"`);
writeFileSync("dist/index.html", html);
const ctx = await esbuild.context({
  entryPoints: { app: "src/main.tsx" },
  bundle: true, minify: !process.argv.includes("--watch"), sourcemap: true,
  outdir: "dist", target: "es2020", jsx: "automatic",
  define: { "process.env.NODE_ENV": '"production"' },
  nodePaths: process.env.NODE_PATH ? process.env.NODE_PATH.split(":") : [],
});
if (process.argv.includes("--watch")) { await ctx.watch(); console.log("watching..."); }
else { await ctx.rebuild(); await ctx.dispose(); console.log("dist/ готов"); }
