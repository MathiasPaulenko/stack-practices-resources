"use strict";

const fs = require("node:fs");
const path = require("node:path");
const { TextEditor } = require("../src/mementoPattern.js");

const ROOT = path.resolve(__dirname, "..");
const DATA_OUT = path.join(ROOT, "results", "data");
const CHART_OUT = path.join(ROOT, "results", "charts");

const FONT = "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
const MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";

const C = {
  ink: "#172033",
  muted: "#617086",
  line: "#d9e1ec",
  grid: "#edf2f7",
  blue: "#2563eb",
  blueSoft: "#eff6ff",
  green: "#15803d",
  greenSoft: "#f0fdf4",
  orange: "#b45309",
  orangeSoft: "#fff7ed",
  dark: "#111827",
  white: "#ffffff",
};

function escapeXml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function text(x, y, value, options = {}, fill, anchor, weight, family) {
  if (typeof options !== "object") {
    options = { size: options, fill, anchor, weight, family };
  }
  const {
    size = 13,
    fill: textFill = C.ink,
    anchor: textAnchor = "start",
    weight: textWeight = 400,
    family: textFamily = FONT,
  } = options;
  return `<text x="${x}" y="${y}" font-size="${size}" fill="${textFill}" text-anchor="${textAnchor}" font-weight="${textWeight}" font-family="${textFamily}">${escapeXml(value)}</text>`;
}

function formatNumber(value, digits, lang) {
  let fixed = value.toFixed(digits);
  if (fixed.includes(".")) fixed = fixed.replace(/0+$/, "").replace(/\.$/, "");
  return lang === "es" ? fixed.replace(".", ",") : fixed;
}

function measureRows() {
  const sizes = [1000, 10000, 50000, 100000, 200000];
  const inversePayload = { op: "delete", offset: 431, length: 12 };
  const inverseSerialized = JSON.stringify(inversePayload);
  const inverseBytes = Buffer.byteLength(inverseSerialized, "utf8");

  if (inverseBytes !== 40) {
    throw new Error(`Unexpected inverse payload size: ${inverseBytes}`);
  }

  return sizes.map((stateBytes) => {
    const editor = new TextEditor();
    editor.type("x".repeat(stateBytes));
    const explicitSnapshot = {
      version: 1,
      state: {
        content: editor.content,
        cursor: editor.cursor,
      },
    };
    const snapshotSerialized = JSON.stringify(explicitSnapshot);
    const snapshotBytes = Buffer.byteLength(snapshotSerialized, "utf8");
    const snapshot50Bytes = snapshotBytes * 50;
    const inverse50Bytes = inverseBytes * 50;

    return {
      state_bytes: stateBytes,
      snapshot_payload_bytes: snapshotBytes,
      inverse_payload_bytes: inverseBytes,
      snapshot_50_bytes: snapshot50Bytes,
      inverse_50_bytes: inverse50Bytes,
      memory_ratio: Number((snapshot50Bytes / inverse50Bytes).toFixed(3)),
    };
  });
}

function writeDataset(rows) {
  fs.mkdirSync(DATA_OUT, { recursive: true });
  const header = "state_bytes,snapshot_payload_bytes,inverse_payload_bytes,snapshot_50_bytes,inverse_50_bytes,memory_ratio";
  const csv = [header]
    .concat(rows.map((row) => [
      row.state_bytes,
      row.snapshot_payload_bytes,
      row.inverse_payload_bytes,
      row.snapshot_50_bytes,
      row.inverse_50_bytes,
      row.memory_ratio,
    ].join(",")))
    .join("\n") + "\n";

  const metadata = {
    model: "50 undo checkpoints; compact JSON payload sizes measured from the companion TextEditor",
    inverse_payload: JSON.stringify({ op: "delete", offset: 431, length: 12 }),
    units: "bytes",
    rows,
  };

  fs.writeFileSync(path.join(DATA_OUT, "memento-memory-model.csv"), csv, "utf8");
  fs.writeFileSync(path.join(DATA_OUT, "memento-memory-model.json"), `${JSON.stringify(metadata, null, 2)}\n`, "utf8");
}

function labels(lang) {
  const es = lang === "es";
  return {
    title: es ? "Memoria retenida por 50 checkpoints" : "Memory retained by 50 undo checkpoints",
    mobileTitleA: es ? "Memoria retenida" : "Memory retained by",
    mobileTitleB: es ? "por 50 checkpoints" : "50 undo checkpoints",
    subtitle: es
      ? "Modelo de payloads JSON compactos medido desde el editor del companion; ambos ejes usan escala log."
      : "Compact JSON payload model measured from the companion editor; both axes use log scale.",
    mobileSubtitle: es
      ? ["Payloads JSON compactos medidos desde", "el editor del companion. Ejes logarítmicos."]
      : ["Compact JSON payloads measured from", "the companion editor. Log-log axes."],
    xLabel: es ? "Tamaño del estado serializado (KB)" : "Serialized editor state size (KB)",
    yLabel: es ? "Memoria retenida (MB)" : "Memory retained (MB)",
    full: es ? "Instantáneas completas" : "Full snapshots",
    inverse: es ? "Operaciones inversas" : "Inverse operations",
    canonical: es ? "Caso de 200 KB × 50" : "200 KB × 50 case",
    fullLabel: es ? "Instantáneas completas" : "Full snapshots",
    inverseLabel: es ? "Operaciones inversas" : "Inverse operations",
    ratio: "≈5001×",
    caveat: es
      ? ["La serie inversa asume ediciones locales", "pequeñas: delete 12 chars @431.", "Un pegado grande cambia ese coste."]
      : ["The inverse series assumes small local", "edits: delete 12 chars @431.", "A large paste changes that cost."],
    overhead: es
      ? "Bytes serializados; excluye overhead runtime."
      : "Serialized bytes only; runtime overhead excluded.",
    footer: es
      ? "Datos: results/data/memento-memory-model.csv · generado por scripts/build_memory_model.cjs"
      : "Data: results/data/memento-memory-model.csv · generated by scripts/build_memory_model.cjs",
    mobileFooter: es
      ? ["Datos: results/data/memento-memory-model.csv", "Generado por scripts/build_memory_model.cjs"]
      : ["Data: results/data/memento-memory-model.csv", "Generated by scripts/build_memory_model.cjs"],
  };
}

function scaler(rows, x0, y0, width, height) {
  const xMin = Math.log10(1000);
  const xMax = Math.log10(200000);
  const yMin = Math.log10(0.001);
  const yMax = Math.log10(20);
  return {
    x(value) {
      return x0 + ((Math.log10(value) - xMin) / (xMax - xMin)) * width;
    },
    y(valueMb) {
      return y0 + height - ((Math.log10(valueMb) - yMin) / (yMax - yMin)) * height;
    },
    x0,
    y0,
    width,
    height,
  };
}

function mb(bytes) {
  return bytes / 1000000;
}

function seriesPoints(rows, scale, key) {
  return rows.map((row) => `${scale.x(row.state_bytes)},${scale.y(mb(row[key]))}`).join(" ");
}

function grid(scale, lang, mobile) {
  const parts = [];
  const yTicks = [0.001, 0.01, 0.1, 1, 10];
  for (const tick of yTicks) {
    const y = scale.y(tick);
    parts.push(`<line x1="${scale.x0}" y1="${y}" x2="${scale.x0 + scale.width}" y2="${y}" stroke="${C.grid}" stroke-width="1"/>`);
    parts.push(text(scale.x0 - 8, y + 4, formatNumber(tick, tick < 1 ? 3 : 0, lang), {
      size: mobile ? 9.5 : 10.5,
      fill: C.muted,
      anchor: "end",
      family: MONO,
    }));
  }

  const xTicks = mobile ? [1000, 10000, 100000, 200000] : [1000, 10000, 50000, 100000, 200000];
  for (const tick of xTicks) {
    const x = scale.x(tick);
    parts.push(`<line x1="${x}" y1="${scale.y0}" x2="${x}" y2="${scale.y0 + scale.height}" stroke="${C.grid}" stroke-width="1"/>`);
    parts.push(text(x, scale.y0 + scale.height + (mobile ? 18 : 20), `${tick / 1000}`, {
      size: mobile ? 9.5 : 10.5,
      fill: C.muted,
      anchor: "middle",
      family: MONO,
    }));
  }
  return parts.join("");
}

function markers(rows, scale, key, color, radius) {
  return rows.map((row) => {
    const x = scale.x(row.state_bytes);
    const y = scale.y(mb(row[key]));
    return `<circle cx="${x}" cy="${y}" r="${radius}" fill="${C.white}" stroke="${color}" stroke-width="2"/>`;
  }).join("");
}

function legend(x, y, t, mobile) {
  return [
    `<line x1="${x}" y1="${y}" x2="${x + 28}" y2="${y}" stroke="${C.blue}" stroke-width="3"/>`,
    text(x + 36, y + 4, t.full, mobile ? 10.5 : 11.5, C.ink, "start", 600),
    `<line x1="${x}" y1="${y + 24}" x2="${x + 28}" y2="${y + 24}" stroke="${C.green}" stroke-width="3"/>`,
    text(x + 36, y + 28, t.inverse, mobile ? 10.5 : 11.5, C.ink, "start", 600),
  ].join("");
}

function canonicalCard(x, y, width, height, rows, lang, t, mobile) {
  const row = rows[rows.length - 1];
  const fullMb = formatNumber(mb(row.snapshot_50_bytes), 3, lang);
  const inverseMb = formatNumber(mb(row.inverse_50_bytes), 3, lang);
  const line = mobile ? 24 : 27;
  return [
    `<rect x="${x}" y="${y}" width="${width}" height="${height}" rx="12" fill="${C.orangeSoft}" stroke="${C.orange}" stroke-width="1.5"/>`,
    text(x + 18, y + 28, t.canonical, mobile ? 13 : 14.5, C.orange, "start", 700),
    text(x + 18, y + 62, t.ratio, mobile ? 29 : 34, C.ink, "start", 800),
    text(x + 18, y + 62 + line, `${t.fullLabel}: ${fullMb} MB`, mobile ? 11.5 : 12.5, C.ink, "start", 600),
    text(x + 18, y + 62 + line * 2, `${t.inverseLabel}: ${inverseMb} MB`, mobile ? 11.5 : 12.5, C.ink, "start", 600),
    text(x + 18, y + 62 + line * 3 + 5, t.caveat[0], mobile ? 9.9 : 10.8, C.muted),
    text(x + 18, y + 62 + line * 3 + 20, t.caveat[1], mobile ? 9.9 : 10.8, C.muted, "start", 500, MONO),
    text(x + 18, y + 62 + line * 3 + 35, t.caveat[2], mobile ? 9.9 : 10.8, C.muted),
    text(x + 18, y + (mobile ? height - 8 : height - 22), t.overhead, mobile ? 9.5 : 10.4, C.muted),
  ].join("");
}

function chartBody(rows, lang, mobile) {
  const t = labels(lang);
  const scale = mobile ? scaler(rows, 62, 122, 318, 260) : scaler(rows, 92, 132, 680, 332);
  const yAxisX = scale.x0;
  const xAxisY = scale.y0 + scale.height;
  const parts = [
    grid(scale, lang, mobile),
    `<line x1="${yAxisX}" y1="${scale.y0}" x2="${yAxisX}" y2="${xAxisY}" stroke="${C.line}" stroke-width="1.4"/>`,
    `<line x1="${yAxisX}" y1="${xAxisY}" x2="${scale.x0 + scale.width}" y2="${xAxisY}" stroke="${C.line}" stroke-width="1.4"/>`,
    `<polyline points="${seriesPoints(rows, scale, "snapshot_50_bytes")}" fill="none" stroke="${C.blue}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>`,
    `<polyline points="${seriesPoints(rows, scale, "inverse_50_bytes")}" fill="none" stroke="${C.green}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>`,
    markers(rows, scale, "snapshot_50_bytes", C.blue, mobile ? 4 : 4.5),
    markers(rows, scale, "inverse_50_bytes", C.green, mobile ? 4 : 4.5),
  ];

  if (mobile) {
    parts.push(text(scale.x0 + scale.width / 2, 440, t.xLabel, 10.5, C.muted, "middle", 600));
    parts.push(text(17, 250, "MB", 10, C.muted, "middle", 600));
    parts.push(legend(66, 460, t, true));
    parts.push(canonicalCard(34, 516, 352, 192, rows, lang, t, true));
  } else {
    parts.push(text(scale.x0 + scale.width / 2, 520, t.xLabel, 11.5, C.muted, "middle", 600));
    parts.push(text(28, 292, "MB", 10.5, C.muted, "middle", 600));
    parts.push(legend(98, 86, t, false));
    parts.push(canonicalCard(826, 132, 234, 332, rows, lang, t, false));
  }
  return parts.join("");
}

function svgShell(width, height, body, title) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img">\n<title>${escapeXml(title)}</title>\n<rect width="${width}" height="${height}" fill="#ffffff"/>\n${body}\n</svg>\n`;
}

function desktop(rows, lang) {
  const t = labels(lang);
  const body = [
    text(44, 42, t.title, 24, C.ink, "start", 700),
    text(44, 68, t.subtitle, 12.6, C.muted),
    chartBody(rows, lang, false),
    `<line x1="44" y1="552" x2="1056" y2="552" stroke="${C.line}"/>`,
    text(44, 584, t.footer, 11.8, C.muted),
  ].join("");
  return svgShell(1100, 620, body, t.title);
}

function mobile(rows, lang) {
  const t = labels(lang);
  const body = [
    text(24, 34, t.mobileTitleA, 20, C.ink, "start", 700),
    text(24, 58, t.mobileTitleB, 20, C.ink, "start", 700),
    text(24, 82, t.mobileSubtitle[0], 10.8, C.muted),
    text(24, 98, t.mobileSubtitle[1], 10.8, C.muted),
    chartBody(rows, lang, true),
    text(24, 742, t.mobileFooter[0], 9.6, C.muted),
    text(24, 756, t.mobileFooter[1], 9.6, C.muted),
  ].join("");
  return svgShell(420, 760, body, t.title);
}

function writeCharts(rows) {
  fs.mkdirSync(CHART_OUT, { recursive: true });
  const files = {
    "memento-memory-tradeoff.svg": desktop(rows, "en"),
    "memento-memory-tradeoff.es.svg": desktop(rows, "es"),
    "memento-memory-tradeoff-mobile.svg": mobile(rows, "en"),
    "memento-memory-tradeoff-mobile.es.svg": mobile(rows, "es"),
  };
  for (const [name, content] of Object.entries(files)) {
    fs.writeFileSync(path.join(CHART_OUT, name), content, "utf8");
    console.log(name, Buffer.byteLength(content, "utf8"));
  }
}

function main() {
  const rows = measureRows();
  const canonical = rows[rows.length - 1];
  if (canonical.snapshot_50_bytes !== 10002600 || canonical.memory_ratio !== 5001.3) {
    throw new Error(`Unexpected canonical memory model row: ${JSON.stringify(canonical)}`);
  }
  writeDataset(rows);
  writeCharts(rows);
  console.log("memento-memory-model.csv");
  console.log("memento-memory-model.json");
}

main();
