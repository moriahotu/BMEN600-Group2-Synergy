// Step 12: Build the editable Results section (.docx) from results/results_content.json.
// Usage: node code/12_build_results_docx.js
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell, WidthType,
  ShadingType, AlignmentType, ImageRun, PageBreak, BorderStyle,
} = require("docx");

const ROOT = path.resolve(__dirname, "..");
const content = JSON.parse(fs.readFileSync(path.join(ROOT, "results", "results_content.json"), "utf8"));
const FONT = "Calibri";
const PAGE_W = 12240, MARGIN = 1440, BODY_W = PAGE_W - 2 * MARGIN;

const body = [];
let first = true;
for (const [style, text] of content.paragraphs) {
  if (style === "heading") {
    body.push(new Paragraph({ heading: first ? HeadingLevel.HEADING_1 : HeadingLevel.HEADING_2, children: [new TextRun(text)] }));
    first = false;
  } else if (style === "pending") {
    body.push(new Paragraph({
      spacing: { after: 160 },
      shading: { type: ShadingType.CLEAR, fill: "FFF2CC", color: "auto" },
      children: [new TextRun({ text, bold: true, color: "7F6000" })],
    }));
  } else {
    body.push(new Paragraph({ spacing: { after: 160, line: 276 }, children: [new TextRun(text)] }));
  }
}

function makeTable(t) {
  const ncol = t.rows[0].length;
  const firstW = Math.round(BODY_W * (ncol > 4 ? 0.32 : 0.46));
  const restW = Math.floor((BODY_W - firstW) / (ncol - 1));
  const widths = [firstW, ...Array(ncol - 1).fill(restW)];
  widths[ncol - 1] = BODY_W - firstW - restW * (ncol - 2);
  const border = { style: BorderStyle.SINGLE, size: 4, color: "808080" };
  const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const rows = t.rows.map((r, i) => new TableRow({
    tableHeader: i === 0,
    children: r.map((cell, j) => new TableCell({
      width: { size: widths[j], type: WidthType.DXA },
      borders: { top: i === 0 ? border : none, bottom: i === 0 || i === t.rows.length - 1 ? border : none, left: none, right: none },
      shading: i === 0 ? { type: ShadingType.CLEAR, fill: "E8EEF7", color: "auto" } : undefined,
      margins: { top: 40, bottom: 40, left: 80, right: 80 },
      children: [new Paragraph({
        alignment: j === 0 ? AlignmentType.LEFT : AlignmentType.CENTER,
        children: [new TextRun({ text: String(cell).replace(/^ +/, ""), size: 17, bold: i === 0 || (j === 0 && r.slice(1).every(c => c === "")) })],
        indent: j === 0 && /^ +/.test(String(cell)) ? { left: 200 } : undefined,
      })],
    })),
  }));
  return [
    new Paragraph({ spacing: { before: 240, after: 80 }, keepNext: true, children: [new TextRun({ text: t.title, bold: true, size: 20 })] }),
    new Table({ width: { size: BODY_W, type: WidthType.DXA }, columnWidths: widths, rows }),
    new Paragraph({ spacing: { before: 60, after: 240 }, children: [new TextRun({ text: t.note, size: 16, italics: true })] }),
  ];
}

body.push(new Paragraph({ children: [new PageBreak()] }));
body.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun("Tables")] }));
for (const t of content.tables) body.push(...makeTable(t));

body.push(new Paragraph({ children: [new PageBreak()] }));
body.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun("Figures")] }));
for (const [name, cap] of Object.entries(content.captions)) {
  const img = path.join(ROOT, "figures", "docx_preview", `${name}.png`);
  const meta = JSON.parse(fs.readFileSync(img.replace(".png", ".json"), "utf8"));
  const w = 600, h = Math.round(600 * meta.h / meta.w);
  body.push(new Paragraph({ keepNext: true, spacing: { before: 240 }, children: [new ImageRun({ type: "png", data: fs.readFileSync(img), transformation: { width: w, height: h } })] }));
  body.push(new Paragraph({ spacing: { after: 240 }, children: [new TextRun({ text: cap, size: 18 })] }));
}

const doc = new Document({
  creator: "BMEN 600 Group 2 (Synergy)",
  title: "Results: silicone and saline breast implant reports in FDA MAUDE, 2020 to 2025",
  styles: {
    default: { document: { run: { font: FONT, size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 32, bold: true }, paragraph: { spacing: { before: 240, after: 160 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 26, bold: true }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  sections: [{ properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } } }, children: body }],
});
Packer.toBuffer(doc).then(buf => {
  const out = path.join(ROOT, "results", "Results_Section_BMEN600_Synergy.docx");
  fs.writeFileSync(out, buf);
  console.log("Wrote", out);
});
