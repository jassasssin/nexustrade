#!/usr/bin/env node
/** Merges the mochawesome JSON of a run, renders reports/html/index.html (screenshots embedded) and writes a results summary. */
const fs = require("fs");
const path = require("path");
const { merge } = require("mochawesome-merge");
const generator = require("mochawesome-report-generator");

const HERE = path.resolve(__dirname, "..");

(async () => {
  const jsonDir = path.join(HERE, "reports", "json");
  if (!fs.existsSync(jsonDir) || fs.readdirSync(jsonDir).length === 0) {
    console.error("no mochawesome JSON found - nothing to report");
    process.exit(1);
  }
  const merged = await merge({ files: [path.join(jsonDir, "*.json")] });

  // Attach the evidence Cypress produced (screenshots embedded as data URIs, video as a relative link) to every test of its spec.
  const attachEvidence = (suite, specFile) => {
    const spec = path.basename(suite.file || specFile || "");
    const shotDir = path.join(HERE, "screenshots", spec);
    const videoFile = path.join(HERE, "videos", `${spec}.mp4`);
    (suite.tests || []).forEach((t) => {
      const ctx = [];
      if (fs.existsSync(shotDir)) {
        fs.readdirSync(shotDir).filter((f) => f.endsWith(".png")).sort().forEach((f) => {
          const b64 = fs.readFileSync(path.join(shotDir, f)).toString("base64");
          ctx.push({ title: `Screenshot: ${f.replace(/\.png$/, "")}`, value: `data:image/png;base64,${b64}` });
        });
      }
      if (fs.existsSync(videoFile)) ctx.push({ title: "Video of the run", value: `../../videos/${spec}.mp4` });
      if (ctx.length) t.context = JSON.stringify(ctx);
    });
    (suite.suites || []).forEach((sub) => attachEvidence(sub, spec));
  };
  (merged.results || []).forEach((r) => (r.suites || []).forEach((sub) => attachEvidence(sub, r.file)));
  fs.writeFileSync(path.join(HERE, "reports", "merged.json"), JSON.stringify(merged, null, 2));
  await generator.create(merged, {
    reportDir: path.join(HERE, "reports", "html"),
    reportFilename: "index",
    reportTitle: "NexusTrade - Cypress report",
    reportPageTitle: "NexusTrade - Cypress report",
    inline: true,
    inlineAssets: true,
    charts: true,
    saveJson: false,
    code: false,
  });

  const tests = [];
  const walk = (suite) => {
    (suite.tests || []).forEach((t) => tests.push({ id: "CYP-01", title: t.fullTitle, status: t.pass ? "PASS" : t.fail ? "FAIL" : "SKIP",
                                                    durationMs: t.duration, error: t.err && t.err.message ? t.err.message : "" }));
    (suite.suites || []).forEach(walk);
  };
  (merged.results || []).forEach(walk);
  const out = path.join(HERE, "reports", "cypress-results.json");
  fs.writeFileSync(out, JSON.stringify({ tool: "cypress", stats: merged.stats, results: tests }, null, 2));
  console.log(`Cypress report: ${path.join(HERE, "reports", "html", "index.html")}`);
  console.log(`Cypress results: ${out}  (${tests.filter((t) => t.status === "PASS").length}/${tests.length} passed)`);
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
