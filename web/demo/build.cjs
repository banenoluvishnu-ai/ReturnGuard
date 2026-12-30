const { webpack } = require("next/dist/compiled/webpack/webpack")
const fs = require("node:fs")
const path = require("node:path")
const swc = require("@next/swc-linux-x64-gnu")
process.chdir(__dirname)
const output = path.resolve("../../docs")
const tmp = fs.mkdtempSync(path.resolve(".bundle-"))
process.on("exit", () => fs.rmSync(tmp, { recursive: true, force: true }))
for (const name of ["index", "Desk", "Review", "Customer", "shared", "engine"]) {
  const src = fs.readFileSync(name + ".js", "utf8")
  const options = { jsc: { target: "es2021", parser: { syntax: "ecmascript", jsx: true },
    transform: { react: { runtime: "automatic" } } } }
  const result = swc.transformSync(src, false, Buffer.from(JSON.stringify(options)))
  fs.writeFileSync(path.join(tmp, name + ".js"), result.code)
}
fs.copyFileSync("model.json", path.join(tmp, "model.json"))
fs.copyFileSync("../public/catalog.png", path.join(output, "catalog.png"))
webpack({
  mode: "production",
  entry: path.join(tmp, "index.js"),
  output: { path: output, filename: "app.js" },
  optimization: { minimize: false }, devtool: false,
}, (err, stats) => {
  if (err || stats.hasErrors()) {
    console.error(err || stats.toString({ all: false, errors: true }))
    process.exitCode = 1
  } else console.log(stats.toString({ all: false, assets: true }))
})
