const { createWorker } = require("tesseract.js"),
  fs = require("fs"),
  path = require("path"),
  os = require("os");
async function run() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ls-ocr-"));
  try {
    for (const code of ["rus", "eng"]) {
      const data = require("@tesseract.js-data/" + code);
      const name = code + ".traineddata.gz";
      fs.copyFileSync(
        path.join(
          data.langPath,
          process.argv[2] === "fast" ? "../4.0.0_best_int" : ".",
          name,
        ),
        path.join(dir, name),
      );
    }
    const w = await createWorker(["rus", "eng"], 1, {
      langPath: dir,
      cacheMethod: "none",
    });
    try {
      process.stdout.write((await w.recognize(fs.readFileSync(0))).data.text);
    } finally {
      await w.terminate();
    }
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}
run().catch(() => process.exit(1));
