/* Builds docs/DQuestReview_User_Manual.docx from docs/USER_MANUAL.md.
 *
 *   pandoc -f gfm -t json docs/USER_MANUAL.md -o manual.json
 *   node docs/build_manual_docx.js manual.json <images dir> <out.docx>
 *
 * Pandoc parses the Markdown; this script lays it out with docx (docx-js).
 */
"use strict";
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, ShadingType, BorderStyle,
  AlignmentType, LevelFormat, HeadingLevel, Footer, PageNumber, Bookmark, InternalHyperlink, ExternalHyperlink,
  PositionalTab, PositionalTabAlignment, PositionalTabRelativeTo, PositionalTabLeader, PageBreak, TableLayoutType,
} = require("docx");

const [, , jsonPath, imgDir, outPath] = process.argv;
const ast = JSON.parse(fs.readFileSync(jsonPath, "utf8"));

// ---------------------------------------------------------------- page and colours
const PAGE_W = 11906, PAGE_H = 16838, MARGIN = 1134;         // A4, 2 cm margins
const CONTENT_W = PAGE_W - 2 * MARGIN;                       // 9638 DXA
const PX_W = Math.floor((CONTENT_W / 1440) * 96);            // usable width in px (96 dpi)
const INK = "1D2433", MUTED = "5B6478", ACCENT = "2F5FD0", NAVY = "1B3A8A", LINE = "D0D7E2", HEAD_FILL = "E8EEFB", ZEBRA = "F7F9FC";
const FONT = "Calibri", MONO = "Consolas";

// ---------------------------------------------------------------- PNG size
function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20), data: b };
}

// ---------------------------------------------------------------- bookmarks for internal links
const bm = new Map();
const bmName = (id) => { if (!bm.has(id)) bm.set(id, "bm" + (bm.size + 1)); return bm.get(id); };

// ---------------------------------------------------------------- inlines
const textOf = (inls) => inls.map((x) => {
  switch (x.t) {
    case "Str": return x.c;
    case "Space": case "SoftBreak": return " ";
    case "Code": return x.c[1];
    case "Strong": case "Emph": case "Underline": case "Strikeout": return textOf(x.c);
    case "Link": return textOf(x.c[1]);
    case "Quoted": return "“" + textOf(x.c[1]) + "”";
    default: return "";
  }
}).join("");

function runs(inls, st = {}) {
  const out = [];
  const base = (o) => Object.assign({ font: st.font || FONT, size: st.size, color: st.color, bold: st.bold, italics: st.italics }, o);
  for (const x of inls) {
    switch (x.t) {
      case "Str": out.push(new TextRun(base({ text: x.c }))); break;
      case "Space": case "SoftBreak": out.push(new TextRun(base({ text: " " }))); break;
      case "LineBreak": out.push(new TextRun({ break: 1 })); break;
      case "Strong": out.push(...runs(x.c, { ...st, bold: true })); break;
      case "Emph": out.push(...runs(x.c, { ...st, italics: true })); break;
      case "Quoted": out.push(new TextRun(base({ text: "“" })), ...runs(x.c[1], st), new TextRun(base({ text: "”" }))); break;
      case "Code":
        out.push(new TextRun(base({ text: x.c[1], font: MONO, size: (st.size || 22) - 2, color: "24292F",
          shading: { type: ShadingType.CLEAR, color: "auto", fill: "EEF1F5" } })));
        break;
      case "Link": {
        const url = x.c[2][0], label = textOf(x.c[1]);
        const r = new TextRun({ text: label, style: "Hyperlink", font: FONT, size: st.size, bold: st.bold });
        if (url.startsWith("#")) out.push(new InternalHyperlink({ anchor: bmName(url.slice(1)), children: [r] }));
        else out.push(new ExternalHyperlink({ link: url, children: [r] }));
        break;
      }
      case "RawInline": break;  // <a id> anchors are handled at block level
      default: if (x.c && Array.isArray(x.c)) out.push(...runs(x.c, st));
    }
  }
  return out;
}

// ---------------------------------------------------------------- figures
let figNo = 0;
function figure(img) {
  const alt = textOf(img.c[1]), src = img.c[2][0];
  const file = path.join(imgDir, path.basename(src));
  const { w, h, data } = pngSize(file);
  let dw = Math.min(PX_W, Math.round(w / 1.5));
  let dh = Math.round((dw * h) / w);
  const MAX_H = 760;
  if (dh > MAX_H) { dw = Math.round((dw * MAX_H) / dh); dh = MAX_H; }
  figNo++;
  const m = alt.match(/^(Figure \d+\.)\s*(.*)$/);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 160, after: 60 },
      children: [new ImageRun({ type: "png", data, transformation: { width: dw, height: dh }, altText: { title: alt, description: alt, name: path.basename(src) } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 },
      children: [new TextRun({ text: (m ? m[1] : "") + " ", bold: true, size: 18, color: MUTED, font: FONT }),
                 new TextRun({ text: m ? m[2] : alt, italics: true, size: 18, color: MUTED, font: FONT })] }),
  ];
}

// ---------------------------------------------------------------- tables
function table(t) {
  const [, , colspecs, head, bodies] = t.c;
  const headRows = head[1], bodyRows = bodies.flatMap((b) => b[3]);
  const ncol = colspecs.length;
  const cellText = (cell) => cell[4].map((b) => (b.c ? textOf(b.c) : "")).join(" ");
  // column widths from content length (square root dampens very long cells)
  const weight = Array.from({ length: ncol }, (_, i) => {
    const lens = [...headRows, ...bodyRows].map((r) => cellText(r[1][i]).length);
    return Math.max(6, Math.sqrt(Math.max(...lens, 1)) * 2 + Math.max(...lens.slice(0, 1), 1) * 0.15);
  });
  const sum = weight.reduce((a, b) => a + b, 0);
  const widths = weight.map((w) => Math.max(900, Math.round((w / sum) * CONTENT_W)));
  const fix = CONTENT_W - widths.reduce((a, b) => a + b, 0);
  widths[widths.indexOf(Math.max(...widths))] += fix;
  const border = { style: BorderStyle.SINGLE, size: 4, color: LINE };
  const borders = { top: border, bottom: border, left: border, right: border };
  const mkRow = (r, isHead, zebra) => new TableRow({
    tableHeader: isHead, cantSplit: true,
    children: r[1].map((cell, i) => new TableCell({
      width: { size: widths[i], type: WidthType.DXA }, borders,
      shading: isHead ? { type: ShadingType.CLEAR, color: "auto", fill: HEAD_FILL } : zebra ? { type: ShadingType.CLEAR, color: "auto", fill: ZEBRA } : undefined,
      margins: { top: 60, bottom: 60, left: 100, right: 100 },
      children: (cell[4].length ? cell[4] : [{ t: "Plain", c: [] }]).map((b) => new Paragraph({
        spacing: { after: 0, line: 252 }, children: runs(b.c || [], { size: 19, bold: isHead || undefined, color: isHead ? NAVY : INK }) })),
    })),
  });
  return [new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: widths, layout: TableLayoutType.FIXED,
    rows: [...headRows.map((r) => mkRow(r, true)), ...bodyRows.map((r, i) => mkRow(r, false, i % 2 === 1))],
  }), new Paragraph({ spacing: { after: 120 }, children: [] })];
}

// ---------------------------------------------------------------- lists
let listInstance = 0;
function list(block, depth, out) {
  const ordered = block.t === "OrderedList";
  const items = ordered ? block.c[1] : block.c;
  const inst = ++listInstance;
  for (const item of items) {
    item.forEach((b, k) => {
      if (b.t === "Plain" || b.t === "Para") {
        if (isFigure(b)) { out.push(...figure(b.c.find((x) => x.t === "Image"))); return; }
        out.push(new Paragraph({
          numbering: k === 0 ? { reference: ordered ? "ordered" : "bullets", level: Math.min(depth, 3), instance: inst } : undefined,
          indent: k === 0 ? undefined : { left: 420 + depth * 400 },
          spacing: { after: 80, line: 276 }, children: runs(b.c),
        }));
      } else if (b.t === "BulletList" || b.t === "OrderedList") list(b, depth + 1, out);
      else blocks([b], out, depth + 1);
    });
  }
}

// ---------------------------------------------------------------- blocks
const isFigure = (b) => (b.t === "Para" || b.t === "Plain") && b.c.filter((x) => x.t !== "Space" && x.t !== "SoftBreak").length === 1 && b.c.some((x) => x.t === "Image");
let pendingAnchors = [];
let firstH2 = true;

function heading(b) {
  const [level, attr, inl] = b.c;
  const ids = [attr[0], ...pendingAnchors].filter(Boolean);
  pendingAnchors = [];
  const textRuns = runs(inl, { color: level === 2 ? NAVY : level === 3 ? ACCENT : INK, bold: true });
  const children = ids.length
    ? [new Bookmark({ id: bmName(ids[0]), children: textRuns }),
       ...ids.slice(1).map((id) => new Bookmark({ id: bmName(id), children: [new TextRun("")] }))]
    : textRuns;
  const lv = { 2: HeadingLevel.HEADING_1, 3: HeadingLevel.HEADING_2, 4: HeadingLevel.HEADING_3 }[level] || HeadingLevel.HEADING_3;
  const isContents = textOf(inl) === "Contents";
  const pb = level === 2 && !isContents && !firstH2;
  if (level === 2) firstH2 = false;
  return new Paragraph({ heading: lv, pageBreakBefore: pb, children });
}

function blocks(bs, out, depth = 0) {
  for (const b of bs) {
    switch (b.t) {
      case "Header": out.push(heading(b)); break;
      case "Para": case "Plain": {
        const raw = b.c.filter((x) => x.t === "RawInline").map((x) => x.c[1]).join("");
        const anchor = raw.match(/<a id="([^"]+)"/);
        if (anchor && b.c.every((x) => x.t === "RawInline" || x.t === "Space" || x.t === "SoftBreak")) { pendingAnchors.push(anchor[1]); break; }
        if (isFigure(b)) { out.push(...figure(b.c.find((x) => x.t === "Image"))); break; }
        out.push(new Paragraph({ spacing: { after: 140, line: 276 }, indent: depth ? { left: 420 + (depth - 1) * 400 } : undefined, children: runs(b.c) }));
        break;
      }
      case "BulletList": case "OrderedList": list(b, depth, out); out.push(new Paragraph({ spacing: { after: 60 }, children: [] })); break;
      case "Table": out.push(...table(b)); break;
      case "CodeBlock":
        out.push(...b.c[1].split("\n").map((line, i, a) => new Paragraph({
          spacing: { after: i === a.length - 1 ? 160 : 0, before: i === 0 ? 60 : 0 }, indent: { left: 240, right: 240 },
          shading: { type: ShadingType.CLEAR, color: "auto", fill: "F3F5F8" },
          border: { left: { style: BorderStyle.SINGLE, size: 12, color: LINE, space: 6 } },
          children: [new TextRun({ text: line || " ", font: MONO, size: 19, color: "24292F" })] })));
        break;
      case "BlockQuote":
        for (const q of b.c) out.push(new Paragraph({
          spacing: { before: 120, after: 160, line: 276 }, indent: { left: 240, right: 240 },
          shading: { type: ShadingType.CLEAR, color: "auto", fill: "EEF3FD" },
          border: { left: { style: BorderStyle.SINGLE, size: 24, color: ACCENT, space: 8 } },
          children: runs(q.c || []) }));
        break;
      case "HorizontalRule": break;   // sections already start on a new page
      case "RawBlock": {
        const anchor = (b.c[1] || "").match(/<a id="([^"]+)"/);
        if (anchor) pendingAnchors.push(anchor[1]);
        break;
      }
      default: break;
    }
  }
}

// ---------------------------------------------------------------- cover + body
const all = ast.blocks;
const titleIdx = all.findIndex((b) => b.t === "Header" && b.c[0] === 1);
const intro = [];   // paragraphs before Contents go under the cover's "About this manual"
let i = titleIdx + 1;
const coverParas = [];
while (i < all.length && !(all[i].t === "Header" && all[i].c[0] === 2)) {
  if (all[i].t === "Para") coverParas.push(all[i]);
  i++;
}
const versionPara = coverParas.shift();       // "Version 1.0 · ..."
const examplePara = coverParas.shift();       // "Screenshots show example reviews ..."
const body = [];
blocks(all.slice(i), body);

const coverImg = pngSize(path.join(imgDir, "09_records.png"));
const cw = PX_W - 20, ch = Math.round((cw * coverImg.h) / coverImg.w);
const cover = [
  new Paragraph({ spacing: { before: 1400, after: 0 }, children: [new TextRun({ text: "DQuestReview", font: FONT, size: 72, bold: true, color: NAVY })] }),
  new Paragraph({ spacing: { after: 120 }, children: [new TextRun({ text: "User Manual", font: FONT, size: 52, color: ACCENT })] }),
  new Paragraph({ spacing: { after: 360 }, border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: ACCENT, space: 8 } },
    children: [new TextRun({ text: "A step-by-step guide to systematic reviews, scoping reviews and meta-analyses", font: FONT, size: 26, color: MUTED })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 360 },
    children: [new ImageRun({ type: "png", data: coverImg.data, transformation: { width: cw, height: ch }, altText: { title: "Records view", description: "DQuestReview Records view", name: "cover" } })] }),
  new Paragraph({ spacing: { after: 80 }, children: runs(versionPara.c, { size: 22, color: INK }) }),
  new Paragraph({ spacing: { after: 80 }, children: runs(examplePara.c, { size: 20, color: MUTED, italics: true }) }),
  new Paragraph({ children: [new TextRun({ text: "December 2026", font: FONT, size: 22, color: MUTED })] }),
  new Paragraph({ children: [new PageBreak()] }),
  ...coverParas.map((p) => new Paragraph({ spacing: { after: 140, line: 276 }, children: runs(p.c) })),
];

const bullets = ["•", "◦", "▪", "–"], orderedFmt = [LevelFormat.DECIMAL, LevelFormat.LOWER_LETTER, LevelFormat.LOWER_ROMAN, LevelFormat.DECIMAL];
const doc = new Document({
  creator: "DQuestReview",
  title: "DQuestReview User Manual",
  description: "Step-by-step user manual for DQuestReview",
  styles: {
    default: { document: { run: { font: FONT, size: 22, color: INK } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 36, bold: true, color: NAVY },
        paragraph: { spacing: { before: 0, after: 240 }, keepNext: true, keepLines: true, outlineLevel: 0,
          border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: ACCENT, space: 6 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 28, bold: true, color: ACCENT },
        paragraph: { spacing: { before: 320, after: 120 }, keepNext: true, keepLines: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, color: INK },
        paragraph: { spacing: { before: 240, after: 100 }, keepNext: true, keepLines: true, outlineLevel: 2 } },
    ],
    characterStyles: [{ id: "Hyperlink", name: "Hyperlink", basedOn: "DefaultParagraphFont", run: { color: ACCENT, underline: { type: "single" } } }],
  },
  numbering: {
    config: [
      { reference: "bullets", levels: bullets.map((t, l) => ({ level: l, format: LevelFormat.BULLET, text: t, alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 420 + l * 400, hanging: 280 } } } })) },
      { reference: "ordered", levels: orderedFmt.map((f, l) => ({ level: l, format: f, text: `%${l + 1}.`, alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 420 + l * 400, hanging: 340 } }, run: { bold: l === 0, color: l === 0 ? NAVY : INK } } })) },
    ],
  },
  sections: [{
    properties: { titlePage: true, page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN, footer: 560 } } },
    footers: {
      default: new Footer({ children: [new Paragraph({
        border: { top: { style: BorderStyle.SINGLE, size: 4, color: LINE, space: 6 } },
        children: [
          new TextRun({ text: "DQuestReview User Manual", size: 17, color: MUTED }),
          new TextRun({ children: [new PositionalTab({ alignment: PositionalTabAlignment.RIGHT, relativeTo: PositionalTabRelativeTo.MARGIN, leader: PositionalTabLeader.NONE })], size: 17 }),
          new TextRun({ children: ["Page ", PageNumber.CURRENT, " of ", PageNumber.TOTAL_PAGES], size: 17, color: MUTED }),
        ] })] }),
      first: new Footer({ children: [new Paragraph({ children: [] })] }),
    },
    children: [...cover, ...body],
  }],
});

// docx-js gives every Bookmark the same numeric id; renumber them so Word's ids are unique.
async function fixBookmarkIds(buf) {
  const JSZip = require("jszip");
  const zip = await JSZip.loadAsync(buf);
  let xml = await zip.file("word/document.xml").async("string");
  let n = 0, m = 0;
  xml = xml.replace(/<w:bookmarkStart([^>]*?)w:id="\d+"/g, (_, a) => `<w:bookmarkStart${a}w:id="${++n}"`);
  xml = xml.replace(/<w:bookmarkEnd w:id="\d+"/g, () => `<w:bookmarkEnd w:id="${++m}"`);
  zip.file("word/document.xml", xml);
  return zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" });
}

Packer.toBuffer(doc).then(fixBookmarkIds).then((buf) => { fs.writeFileSync(outPath, buf); console.log("wrote", outPath, (buf.length / 1e6).toFixed(1) + " MB", figNo, "figures"); });
