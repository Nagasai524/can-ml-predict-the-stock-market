// Builds stock_ml_demo.pptx. Needs results.json (made by compute_results.py) so the
// numbers on the slides are the same ones the notebook and dashboard produce.
// Run (from tools/): npm install && node build_deck.js
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");

const IMG = path.join(__dirname, "..", "slides", "img");
const R = JSON.parse(fs.readFileSync(path.join(__dirname, "results.json"), "utf8"));

const THEME = {
  name: "Market Lab",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "13211E", lt1: "FFFFFF", dk2: "1C3A33", lt2: "EEF4F1",
    accent1: "1FA67A", accent2: "F2B134", accent3: "E4572E",
    accent4: "3E7CB1", accent5: "5B6F68", accent6: "A8D5C2",
    hlink: "1FA67A", folHlink: "5B6F68",
  },
};
const HEX = { ink: "13211E", deep: "1C3A33", mist: "EEF4F1", emerald: "1FA67A", amber: "F2B134", red: "E4572E", blue: "3E7CB1", white: "FFFFFF", accent6: "A8D5C2" };

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.title = "Can Machine Learning Predict the Stock Market?";
pres.author = "Data Science Demo";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
let CURRENT_SECTION;
const _addSection = pres.addSection.bind(pres);
pres.addSection = (o) => { CURRENT_SECTION = o.title; return _addSection(o); };
// Indian-style money formatting for the story slides
const inr = (v) => v >= 1e7 ? "₹" + (v / 1e7 >= 100 ? Math.round(v / 1e7).toLocaleString("en-IN") : (v / 1e7).toFixed(1)) + " crore" : "₹" + (v / 1e5).toFixed(2) + " lakh";

// ---------------------------------------------------------------- layouts
pres.defineSlideMaster({
  title: "DARK_TITLE",
  background: { color: HEX.ink },
  objects: [],
  slideNumber: undefined,
});
pres.defineSlideMaster({
  title: "DARK_SECTION",
  background: { color: HEX.ink },
  objects: [],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.white },
  objects: [
    {
      placeholder: {
        options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 9, h: 0.8, fontSize: 32, bold: true, color: HEX.ink, valign: "middle", align: "left", margin: 0 },
        text: "",
      },
    },
  ],
  slideNumber: { x: 9.2, y: 5.25, w: 0.5, h: 0.25, fontSize: 10, color: HEX.deep, align: "right" },
});

// ---------------------------------------------------------------- helpers
const T = (slide, text, o) => slide.addText(text, Object.assign({ isTextBox: true, margin: 0, fontFace: undefined }, o));

async function icon(name, hex, size = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(fa[name], { color: "#" + hex, size: String(size) }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}
async function iconBadge(slide, name, x, y, d, bg, fg, objectName) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: bg }, line: { color: bg }, objectName: objectName + " badge" });
  const pad = d * 0.26;
  slide.addImage({ data: await icon(name, fg), x: x + pad, y: y + pad, w: d - 2 * pad, h: d - 2 * pad, altText: objectName, objectName });
}

const STAGES = ["Frame", "Collect", "Clean", "Explore", "Features", "Train", "Evaluate"];
function stepper(slide, active) {
  const w = 1.2, gap = 0.1, y = 1.15, h = 0.32;
  STAGES.forEach((s, i) => {
    const on = i === active;
    slide.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x: 0.5 + i * (w + gap), y, w, h, rectRadius: 0.16,
      fill: { color: on ? HEX.emerald : HEX.mist }, line: { color: on ? HEX.emerald : HEX.mist },
      objectName: "Stage " + s,
    });
    T(slide, s, { x: 0.5 + i * (w + gap), y, w, h, align: "center", valign: "middle", fontSize: 12, bold: on, color: on ? HEX.white : HEX.deep });
  });
}

function contentSlide(title, stage, notes) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: CURRENT_SECTION });
  s.addText(title, { placeholder: "title" });
  if (stage !== null && stage !== undefined) stepper(s, stage);
  if (notes) s.addNotes(notes);
  return s;
}

function callout(slide, x, y, w, h, label, text) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x, y, w, h, rectRadius: 0.08, fill: { color: HEX.amber, transparency: 82 }, line: { color: HEX.amber, width: 1 }, objectName: "Demo callout",
  });
  T(slide, label, { x: x + 0.2, y: y + 0.12, w: w - 0.4, h: 0.25, fontSize: 11, bold: true, color: HEX.deep, charSpacing: 2 });
  T(slide, text, { x: x + 0.2, y: y + 0.4, w: w - 0.4, h: h - 0.5, fontSize: 14, color: HEX.ink, valign: "top" });
}
function card(slide, x, y, w, h, fill) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill || HEX.mist }, line: { color: fill || HEX.mist }, objectName: "Card" });
}
const pct = (v, d = 1) => (v * 100).toFixed(d) + "%";

// chart text style kept identical on every chart
const CHART_TXT = { catAxisLabelColor: HEX.ink, valAxisLabelColor: HEX.ink, catAxisLabelFontSize: 12, valAxisLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", dataLabelFontSize: 12, dataLabelColor: HEX.ink, legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: HEX.ink, titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: HEX.ink };

(async () => {
  // ================================================================ 1 TITLE
  {
    pres.addSection({ title: "Intro" });
    const s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: "Intro" });
    s.addNotes("Welcome everyone. Today: the data science workflow, end to end, using the stock market as our running example. Spoiler: the most interesting result is that the model does no better than a coin flip, and understanding why is the real lesson.");
    // abstract price line motif
    const pts = [0.2, 0.35, 0.28, 0.5, 0.42, 0.62, 0.55, 0.78, 0.7, 0.92];
    for (let i = 0; i < pts.length - 1; i++) {
      const x1 = 5.6 + i * 0.45, x2 = 5.6 + (i + 1) * 0.45, y1 = 4.6 - pts[i] * 3.2, y2 = 4.6 - pts[i + 1] * 3.2;
      s.addShape(pres.shapes.LINE, { x: x1, y: Math.min(y1, y2), w: x2 - x1, h: Math.abs(y2 - y1), flipV: y2 < y1, line: { color: HEX.emerald, width: 3 }, objectName: "Price line " + i });
    }
    pts.forEach((p, i) => s.addShape(pres.shapes.OVAL, { x: 5.6 + i * 0.45 - 0.07, y: 4.6 - p * 3.2 - 0.07, w: 0.14, h: 0.14, fill: { color: HEX.amber }, line: { color: HEX.amber }, objectName: "Price point " + i }));
    T(s, "Can Machine Learning Predict the Stock Market?", { x: 0.6, y: 1.2, w: 5.0, h: 1.9, fontFace: "Cambria", fontSize: 38, bold: true, color: HEX.white, valign: "top" });
    T(s, "A data science story in three acts, with a live demo", { x: 0.6, y: 3.3, w: 4.6, h: 0.7, fontSize: 18, color: HEX.accent6 || "A8D5C2", valign: "top" });
    T(s, "Educational demo. Not financial advice.", { x: 0.6, y: 4.95, w: 5, h: 0.3, fontSize: 12, italic: true, color: "A8D5C2" });
  }

  // ================================================================ ABOUT ME
  {
    const s = contentSlide("About me", null, "Quick introduction, keep it to under a minute. I am Nagasai, a data engineer at Metropolis today, and before that I worked as a data scientist. Over the years I have worn three hats: data scientist, data engineer and analyst. That matters for this talk because a real project needs all three: the analyst asks the question and explains the result, the engineer gets the data flowing reliably, and the scientist builds and tests the model. Today you will see all three hats in one demo, applied to the stock market.");
    T(s, "Nagasai Biginepalli  |  Data Engineer at Metropolis  |  Kaggle 3X Expert", { x: 0.5, y: 1.1, w: 9, h: 0.3, fontSize: 14, bold: true, color: HEX.deep });
    const cols = [
      { icon: "FaFlask", head: "Data Scientist", fill: HEX.emerald, fg: HEX.white, items: ["Data Scientist, SP+ (2023 to 2024)", "Data Science Engineer, Tangerine Innovation (2022 to 2023)", "Python, machine learning and deep learning", "Kaggle 3X Expert"] },
      { icon: "FaDatabase", head: "Data Engineer", fill: HEX.deep, fg: HEX.white, items: ["Data Engineer, Metropolis (Dec 2024 to now)", "Apache Airflow pipelines and Snowflake warehouse", "dbt data models", "SnowPro Core certified"] },
      { icon: "FaChartBar", head: "Analyst", fill: HEX.amber, fg: HEX.ink, items: ["Data analysis and statistical modeling", "Microsoft Certified: Power BI Data Analyst Associate", "Early work: COVID-19 case analysis and forecasting"] },
    ];
    for (let i = 0; i < cols.length; i++) {
      const c = cols[i], x = 0.5 + i * 3.05, y = 1.55, w = 2.9, h = 3.05;
      card(s, x, y, w, h, HEX.mist);
      s.addShape(pres.shapes.RECTANGLE, { x, y, w, h: 0.75, fill: { color: c.fill }, line: { color: c.fill }, objectName: c.head + " header" });
      await iconBadge(s, c.icon, x + 0.15, y + 0.1, 0.55, c.fg, c.fill, c.head);
      T(s, c.head, { x: x + 0.85, y, w: w - 0.95, h: 0.75, valign: "middle", fontSize: 18, bold: true, fontFace: "Cambria", color: c.fg });
      s.addText(c.items.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < c.items.length - 1 } })), { x: x + 0.15, y: y + 0.9, w: w - 0.3, h: h - 1.0, isTextBox: true, margin: 0, fontSize: 12, color: HEX.ink, valign: "top", paraSpaceAfter: 6 });
    }
    T(s, "Today you will see all three hats in one demo: ask the question, build the data flow, train and test the model.", { x: 0.5, y: 4.68, w: 8.6, h: 0.3, fontSize: 13, italic: true, color: HEX.deep });
    T(s, "linkedin.com/in/nagasai-biginepalli-64648a146", { x: 0.5, y: 5.05, w: 4.2, h: 0.28, fontSize: 12, bold: true, color: HEX.blue, hyperlink: { url: "https://www.linkedin.com/in/nagasai-biginepalli-64648a146/", tooltip: "Open LinkedIn profile" } });
    T(s, "github.com/Nagasai524", { x: 4.9, y: 5.05, w: 2.5, h: 0.28, fontSize: 12, bold: true, color: HEX.blue, hyperlink: { url: "https://github.com/Nagasai524", tooltip: "Open GitHub profile" } });
  }

  // ================================================================ OPENING QUESTION: IS ML THE ANSWER TO EVERYTHING?
  {
    const s = contentSlide("Can machine learning solve everything?", null, "Open with the question and let the room answer before you show anything: hands up if you think ML can solve every problem. Then: should it be our go-to for everything? Walk the left side first. A leap year check is three lines of rules and is right every single time; a model would only approximate it and needs data. Income tax and GST follow a law, so the rule is the answer. Eligibility checks and thermostats are one if-statement. Now the right side: nobody can write rules for recognising a face, for spam that keeps changing, or for what video you will like next, so there we need to learn from examples. The take-away: try the simple rule first, and a model has to beat it to earn its place. Then land the bridge: our demo asks exactly that question about the stock market. Can a model beat a simple baseline? Keep this slide to about two minutes.");
    T(s, "Is it the go-to solution for every problem? Think of a time when a plain rule was enough.", { x: 0.5, y: 1.1, w: 9, h: 0.3, fontSize: 14, italic: true, color: HEX.deep });
    const cols = [
      { head: "A simple rule is enough", fill: HEX.deep, fg: HEX.white, items: [["Leap year? ", "Divisible by 4, except century years not divisible by 400. Always right."], ["Income tax or GST: ", "the law is the rule. A model would only guess it."], ["Eligible to vote? ", "age >= 18. One if-statement."], ["Thermostat: ", "if temp > 24 C, switch the AC on."]] },
      { head: "ML earns its place", fill: HEX.emerald, fg: HEX.white, items: [["Faces in photos: ", "nobody can hand-write those rules."], ["Spam that keeps changing: ", "rules go stale, a model learns from examples."], ["Next video to recommend: ", "patterns hidden in millions of users."]] },
    ];
    cols.forEach((c, i) => {
      const x = 0.5 + i * 4.6, y = 1.55, w = 4.4, h = 2.7;
      card(s, x, y, w, h, HEX.mist);
      s.addShape(pres.shapes.RECTANGLE, { x, y, w, h: 0.5, fill: { color: c.fill }, line: { color: c.fill }, objectName: c.head + " header" });
      T(s, c.head, { x: x + 0.2, y, w: w - 0.4, h: 0.5, valign: "middle", fontSize: 16, bold: true, fontFace: "Cambria", color: c.fg });
      const runs = [];
      c.items.forEach((it, k) => {
        runs.push({ text: it[0], options: { bold: true, bullet: true } });
        runs.push({ text: it[1], options: { breakLine: k < c.items.length - 1 } });
      });
      s.addText(runs, { x: x + 0.2, y: y + 0.65, w: w - 0.4, h: h - 0.75, isTextBox: true, margin: 0, fontSize: 12, color: HEX.ink, valign: "top", paraSpaceAfter: 8 });
    });
    callout(s, 0.5, 4.4, 9.0, 0.8, "RULE OF THUMB", "Try the simple rule first. A model must beat it to earn its place.");
  }

  // ================================================================ STORY HOOK 1: THOUGHT EXPERIMENT
  {
    const st = R.story;
    const cagr = (Math.pow(st.buy_hold / st.invested, 1 / st.years) - 1) * 100;
    const s = contentSlide("A thought experiment", null, `Start with a story, not a definition. Say: it is ${st.start_date}. You have one lakh rupees and you put it all into the NIFTY 50 index, then you forget about it. ${st.years} years later it is worth about ${inr(st.buy_hold)}. That is roughly ${cagr.toFixed(0)} percent a year, with some scary drops along the way, the big dip in 2020 is visible. Pause and ask the room: is that good? Most will say fine. Then ask: what if you could do better? Move to the next slide.`);
    s.addChart(pres.charts.LINE, [{ name: "Value", labels: st.curve_labels, values: st.curve_values.map((v) => +(v / 1e5).toFixed(2)) }], Object.assign({
      x: 0.5, y: 1.35, w: 5.9, h: 3.7, chartColors: [HEX.emerald], lineSize: 3, lineDataSymbol: "none",
      showLegend: false, showTitle: true, title: "Value of ₹1 lakh invested in the NIFTY 50 (₹ lakh)",
      valAxisLabelFormatCode: "0.0", catAxisLabelFrequency: 12, valGridLine: { color: "D5E0DB", size: 0.5 }, catGridLine: { style: "none" },
    }, CHART_TXT));
    T(s, `You invest, ${st.start_date.slice(3)}`, { x: 6.8, y: 1.5, w: 2.7, h: 0.3, fontSize: 14, color: "5B6F68" });
    T(s, "₹1 lakh", { x: 6.8, y: 1.8, w: 2.7, h: 0.7, fontSize: 36, bold: true, fontFace: "Calibri", color: HEX.ink });
    T(s, `${st.years} years later`, { x: 6.8, y: 2.65, w: 2.7, h: 0.3, fontSize: 14, color: "5B6F68" });
    T(s, inr(st.buy_hold), { x: 6.8, y: 2.95, w: 2.7, h: 0.7, fontSize: 36, bold: true, fontFace: "Calibri", color: HEX.emerald });
    T(s, `About ${cagr.toFixed(0)}% a year, with a few scary drops.`, { x: 6.8, y: 3.8, w: 2.7, h: 0.6, fontSize: 14, color: HEX.ink, valign: "top" });
    T(s, "Not bad. But what if you could do better?", { x: 6.8, y: 4.45, w: 2.7, h: 0.6, fontSize: 14, bold: true, italic: true, color: HEX.deep, valign: "top" });
  }

  // ================================================================ STORY HOOK 2: CRYSTAL BALL
  {
    const st = R.story;
    const s = contentSlide("Now imagine a crystal ball", null, `Same index, same ${st.years} years, one difference: a crystal ball that tells you each evening whether tomorrow will be an up day. You hold the index only on up days and sit in cash otherwise. One lakh becomes about ${inr(st.oracle)}. Be clear this is hypothetical and ignores costs, it is only to show why people are obsessed with prediction. Then ask the question the whole session answers: could machine learning be that crystal ball? Let them guess yes or no by show of hands, and tell them you will come back to it.`);
    const cards2 = [
      ["Buy and hold", inr(st.buy_hold), "What actually happened", HEX.mist, HEX.emerald],
      ["With a crystal ball", inr(st.oracle), "Hold only on days it rises (hypothetical, no costs)", HEX.amber, HEX.ink],
    ];
    cards2.forEach((c, i) => {
      const x = 0.5 + i * 4.6, isOracle = i === 1;
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.5, w: 4.4, h: 2.3, rectRadius: 0.08, fill: { color: c[3], transparency: isOracle ? 75 : 0 }, line: { color: isOracle ? HEX.amber : HEX.mist, width: 1.5 }, objectName: c[0] + " card" });
      T(s, c[0], { x: x + 0.3, y: 1.7, w: 3.8, h: 0.35, fontSize: 18, bold: true, fontFace: "Cambria", color: HEX.ink });
      T(s, "₹1 lakh becomes", { x: x + 0.3, y: 2.15, w: 3.8, h: 0.3, fontSize: 14, color: "5B6F68" });
      T(s, c[1], { x: x + 0.3, y: 2.45, w: 3.8, h: 0.8, fontSize: 40, bold: true, fontFace: "Calibri", color: c[4] });
      T(s, c[2], { x: x + 0.3, y: 3.2, w: 3.8, h: 0.5, fontSize: 14, color: HEX.ink, valign: "top" });
    });
    T(s, `Same index. Same ${st.years} years. The only difference: knowing tomorrow.`, { x: 0.5, y: 4.0, w: 9, h: 0.35, fontSize: 16, color: HEX.ink });
    T(s, "Could machine learning be that crystal ball?", { x: 0.5, y: 4.45, w: 9, h: 0.6, fontSize: 28, bold: true, fontFace: "Cambria", color: HEX.emerald, valign: "middle" });
  }

  // ================================================================ 2 AGENDA: THREE ACTS
  {
    pres.addSection({ title: "Foundations" });
    const s = contentSlide("Our quest, in three acts", null, "Tell them: we will try to build that crystal ball, the way a real data scientist would, and then test it honestly. Act one is the toolkit: the data science workflow, one stage at a time. Act two is the live demo on real NSE data. Act three is the twist: what we found, why, and where machine learning genuinely does work. Each concept slide has a callout showing how it appears in our demo, so the story stays connected.");
    const acts = [
      ["FaTools", "Act 1", "Build the crystal ball", "The data science workflow: frame, collect, clean, explore, engineer features, train, evaluate."],
      ["FaLaptopCode", "Act 2", "Put it to the test", "Live demo on real NSE data: a notebook to learn step by step, a dashboard to experiment."],
      ["FaBolt", "Act 3", "The twist", "What we found, why it happened, and where machine learning genuinely works."],
    ];
    for (let i = 0; i < 3; i++) {
      const x = 0.5 + i * 3.05;
      card(s, x, 1.5, 2.9, 3.4);
      await iconBadge(s, acts[i][0], x + 0.25, 1.7, 0.7, HEX.emerald, HEX.white, acts[i][1]);
      T(s, acts[i][1].toUpperCase(), { x: x + 0.25, y: 2.6, w: 2.4, h: 0.3, fontSize: 12, bold: true, charSpacing: 3, color: "5B6F68" });
      T(s, acts[i][2], { x: x + 0.25, y: 2.9, w: 2.4, h: 0.7, fontSize: 20, bold: true, fontFace: "Cambria", color: HEX.ink, valign: "top" });
      T(s, acts[i][3], { x: x + 0.25, y: 3.75, w: 2.4, h: 1.05, fontSize: 14, color: HEX.deep, valign: "top" });
    }
  }

  // ================================================================ DEMO AT A GLANCE (flowchart)
  {
    const s = contentSlide("The demo at a glance", null, "Before the concepts, here is the whole demo on one page. Data comes from Yahoo Finance and is cached as CSV files so it works offline. One shared Python file, stock_lib.py, does the real work: features, split, models, evaluation. Two front ends use it: a Jupyter notebook for learning step by step, and a Streamlit dashboard for exploring and breaking things. Because both use the same code, the numbers always match. Presenter run order: notebook first (about 15 minutes), then the dashboard (about 10 minutes), finishing on the leakage tab.");
    const arrow = (x1, y1, x2, y2, nm) => s.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.max(Math.abs(x2 - x1), 0.0001), h: Math.max(Math.abs(y2 - y1), 0.0001), flipV: y2 < y1 && x2 >= x1, line: { color: HEX.deep, width: 2, endArrowType: "triangle" }, objectName: nm });
    const box = (x, y, w, h, title, sub, fill, tcol) => {
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: { color: fill }, objectName: title });
      T(s, title, { x: x + 0.1, y: y + 0.12, w: w - 0.2, h: 0.35, align: "center", fontSize: 14, bold: true, color: tcol });
      T(s, sub, { x: x + 0.1, y: y + 0.5, w: w - 0.2, h: h - 0.6, align: "center", fontSize: 12, color: tcol, valign: "top" });
    };
    box(0.5, 2.0, 1.8, 1.15, "Yahoo Finance", "Daily prices via yfinance", HEX.mist, HEX.ink);
    arrow(2.3, 2.575, 2.7, 2.575, "arrow 1");
    box(2.7, 2.0, 1.8, 1.15, "data/ cache", "CSV files, works offline", HEX.mist, HEX.ink);
    arrow(4.5, 2.575, 4.9, 2.575, "arrow 2");
    box(4.9, 2.0, 2.0, 1.15, "stock_lib.py", "Features, split, models, evaluation", HEX.emerald, HEX.white);
    arrow(6.9, 2.575, 7.3, 2.025, "arrow 3");
    arrow(6.9, 2.575, 7.3, 3.125, "arrow 4");
    box(7.3, 1.55, 2.2, 0.95, "Jupyter notebook", "Learn step by step", HEX.deep, HEX.white);
    box(7.3, 2.65, 2.2, 0.95, "Streamlit dashboard", "Explore and experiment", HEX.amber, HEX.ink);
    T(s, "Inside stock_lib.py: the same steps as the lifecycle", { x: 0.5, y: 3.8, w: 9, h: 0.3, fontSize: 14, bold: true, color: HEX.deep });
    const st = ["Load prices", "Build features", "Create label", "Time split", "Train 2 models", "Evaluate", "Backtest"];
    st.forEach((t, i) => {
      s.addShape(pres.shapes.CHEVRON, { x: 0.5 + i * 1.29, y: 4.2, w: 1.35, h: 0.75, fill: { color: i === 5 ? HEX.amber : HEX.accent6 }, line: { color: HEX.white, width: 1 }, objectName: "Step " + t });
      T(s, t, { x: 0.5 + i * 1.29 + 0.3, y: 4.2, w: 0.85, h: 0.75, align: "center", valign: "middle", fontSize: 11, bold: true, color: HEX.ink });
    });
  }

  // ================================================================ ACT 1 DIVIDER
  {
    const s = pres.addSlide({ masterName: "DARK_SECTION", sectionTitle: "Foundations" });
    s.addNotes("Act one: building the crystal ball. Before we write any code we need the toolkit, so the next several slides walk through the workflow every data science project follows.");
    await iconBadge(s, "FaTools", 0.7, 1.35, 1.0, HEX.emerald, HEX.white, "Act 1");
    T(s, "ACT 1", { x: 0.7, y: 0.75, w: 6, h: 0.35, fontSize: 16, bold: true, charSpacing: 4, color: HEX.amber });
    T(s, "Build the crystal ball", { x: 0.7, y: 2.55, w: 8.6, h: 0.9, fontSize: 44, bold: true, fontFace: "Cambria", color: HEX.white });
    T(s, "The toolkit every data science project uses", { x: 0.7, y: 3.55, w: 8.5, h: 0.5, fontSize: 18, color: "A8D5C2" });
  }

  // ================================================================ 3 DS vs ML vs AI
  {
    const s = contentSlide("Data science, ML and AI", null, "Data science is the broadest: getting value from data. ML is the part where computers learn patterns from examples instead of being given rules. AI is the wider goal of machines doing intelligent things. Keep it simple: for this session, ML is a tool inside a data science project.");
    // nested circles
    const cx = 2.6, cy = 3.35;
    s.addShape(pres.shapes.OVAL, { x: cx - 1.9, y: cy - 1.9, w: 3.8, h: 3.8, fill: { color: HEX.mist }, line: { color: HEX.emerald, width: 1.5 }, objectName: "Circle AI" });
    s.addShape(pres.shapes.OVAL, { x: cx - 1.35, y: cy - 1.0, w: 2.7, h: 2.7, fill: { color: HEX.accent6 }, line: { color: HEX.emerald, width: 1.5 }, objectName: "Circle ML" });
    s.addShape(pres.shapes.OVAL, { x: cx - 0.8, y: cy - 0.1, w: 1.6, h: 1.6, fill: { color: HEX.emerald }, line: { color: HEX.emerald }, objectName: "Circle DL" });
    T(s, "AI", { x: cx - 0.5, y: cy - 1.75, w: 1, h: 0.4, align: "center", fontSize: 18, bold: true, color: HEX.deep });
    T(s, "Machine Learning", { x: cx - 1.2, y: cy - 0.8, w: 2.4, h: 0.4, align: "center", fontSize: 16, bold: true, color: HEX.ink });
    T(s, "Deep Learning", { x: cx - 0.75, y: cy + 0.45, w: 1.5, h: 0.4, align: "center", fontSize: 14, bold: true, color: HEX.white });
    const rows = [
      ["Data Science", "Extract insight from data: collect, clean, analyse, visualise, model, communicate."],
      ["Machine Learning", "Learn patterns from examples instead of hand-written rules. Spam filters, price forecasts."],
      ["Deep Learning", "Neural networks with many layers. Image recognition, chatbots, speech."],
    ];
    rows.forEach((r, i) => {
      const y = 1.5 + i * 1.2;
      T(s, r[0], { x: 5.2, y, w: 4.3, h: 0.35, fontSize: 18, bold: true, color: HEX.deep, fontFace: "Cambria" });
      T(s, r[1], { x: 5.2, y: y + 0.4, w: 4.3, h: 0.7, fontSize: 14, color: HEX.ink, valign: "top" });
    });
    T(s, "Real examples: fraud alerts, Netflix picks, Google Maps ETA, dynamic pricing", { x: 5.2, y: 4.85, w: 4.3, h: 0.45, fontSize: 14, italic: true, color: HEX.accent5 === undefined ? HEX.deep : "5B6F68", valign: "top" });
  }

  // ================================================================ 4 LIFECYCLE
  {
    const s = contentSlide("The project lifecycle", null, "This is our map. Seven stages. We'll visit each, and in each we'll point to the stock demo. In real projects you loop back constantly: EDA finds data issues, evaluation sends you back to features.");
    const w = 1.12, gap = 0.19, y0 = 1.8;
    const items = [
      ["FaQuestionCircle", "Frame", "Define the question"],
      ["FaDatabase", "Collect", "Get the data"],
      ["FaBroom", "Clean", "Fix gaps and errors"],
      ["FaSearch", "Explore", "Look before modelling"],
      ["FaWrench", "Features", "Build model inputs"],
      ["FaBrain", "Train", "Fit a model"],
      ["FaCheckCircle", "Evaluate", "Is it any good?"],
    ];
    for (let i = 0; i < 7; i++) {
      const x = 0.5 + i * (w + gap);
      card(s, x, y0, w, 2.3, i % 2 ? HEX.mist : HEX.mist);
      await iconBadge(s, items[i][0], x + (w - 0.62) / 2, y0 + 0.2, 0.62, HEX.emerald, HEX.white, items[i][1]);
      T(s, String(i + 1), { x, y: y0 + 0.92, w, h: 0.3, align: "center", fontSize: 12, bold: true, color: "5B6F68" });
      T(s, items[i][1], { x, y: y0 + 1.2, w, h: 0.35, align: "center", fontSize: 14, bold: true, color: HEX.ink });
      T(s, items[i][2], { x: x + 0.08, y: y0 + 1.58, w: w - 0.16, h: 0.65, align: "center", fontSize: 12, color: HEX.deep, valign: "top" });
    }
    // loop-back arrow note
    s.addShape(pres.shapes.RIGHT_ARROW, { x: 0.5, y: 4.4, w: 9, h: 0.0001, line: { color: HEX.white }, objectName: "spacer" });
    T(s, "Real projects loop: findings in later stages send you back to earlier ones.", { x: 0.5, y: 4.4, w: 9, h: 0.4, align: "center", fontSize: 16, italic: true, color: HEX.deep });
    T(s, "Our running example: predict whether a stock closes higher tomorrow.", { x: 0.5, y: 4.85, w: 9, h: 0.4, align: "center", fontSize: 16, bold: true, color: HEX.emerald });
  }

  // ================================================================ 5 FRAME
  {
    const s = contentSlide("1. Frame the problem", 0, "Most failed projects fail here. 'Use ML on stocks' is not a problem. 'Will tomorrow's close be above today's' is. The choice of question decides whether it's classification or regression, and which metrics make sense. We pick classification: it's easier to evaluate honestly.");
    const cols = [
      ["Classification", "Predict a category", "Will the stock go up or down tomorrow?", "Output: Up / Down", HEX.emerald],
      ["Regression", "Predict a number", "What will the closing price be tomorrow?", "Output: 2,847.30", HEX.blue],
    ];
    cols.forEach((c, i) => {
      const x = 0.5 + i * 2.95;
      card(s, x, 1.7, 2.8, 2.2);
      T(s, c[0], { x: x + 0.2, y: 1.85, w: 2.4, h: 0.4, fontSize: 20, bold: true, color: c[4], fontFace: "Cambria" });
      T(s, c[1], { x: x + 0.2, y: 2.3, w: 2.4, h: 0.3, fontSize: 14, bold: true, color: HEX.ink });
      T(s, c[2], { x: x + 0.2, y: 2.7, w: 2.4, h: 0.7, fontSize: 14, color: HEX.deep, valign: "top" });
      T(s, c[3], { x: x + 0.2, y: 3.45, w: 2.4, h: 0.3, fontSize: 14, italic: true, color: "5B6F68" });
    });
    T(s, [
      { text: "A good question is:", options: { bold: true, color: HEX.ink, breakLine: true } },
      { text: "Specific: next-day direction of one stock", options: { bullet: true, breakLine: true } },
      { text: "Measurable: accuracy against a baseline", options: { bullet: true, breakLine: true } },
      { text: "Actionable: the answer changes a decision", options: { bullet: true } },
    ], { x: 0.5, y: 4.0, w: 5.75, h: 1.1, fontSize: 14, color: HEX.ink, valign: "top" });
    callout(s, 6.5, 1.7, 3.0, 3.2, "IN OUR DEMO", "We chose classification: given today's data, will tomorrow's close be higher?\n\nWe avoid predicting the exact price. It looks accurate because tomorrow's price is always near today's, but it tells you nothing.");
  }

  // ================================================================ 6 COLLECT
  {
    const s = contentSlide("2. Collect the data", 1, "Data comes from many places. In industry you will often spend more time finding and accessing data than modelling. For the demo we use Yahoo Finance via the yfinance Python library. We cache to CSV so the demo works offline.");
    const src = [["FaPlug", "APIs", "Yahoo Finance, weather, payments"], ["FaDatabase", "Databases", "SQL, data warehouses"], ["FaFileCsv", "Files", "CSV, Excel, JSON, logs"], ["FaGlobe", "The web", "Scraping, open data portals"]];
    for (let i = 0; i < 4; i++) {
      const y = 1.7 + i * 0.85;
      await iconBadge(s, src[i][0], 0.5, y, 0.6, HEX.emerald, HEX.white, src[i][1]);
      T(s, src[i][1], { x: 1.3, y: y - 0.02, w: 3.3, h: 0.32, fontSize: 18, bold: true, color: HEX.ink });
      T(s, src[i][2], { x: 1.3, y: y + 0.3, w: 3.3, h: 0.3, fontSize: 14, color: HEX.deep });
    }
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 5.0, y: 1.7, w: 4.5, h: 1.65, rectRadius: 0.08, fill: { color: HEX.ink }, line: { color: HEX.ink }, objectName: "Code block" });
    T(s, [
      { text: "import yfinance as yf", options: { breakLine: true } },
      { text: "", options: { breakLine: true } },
      { text: 'df = yf.download(', options: { breakLine: true } },
      { text: '    "RELIANCE.NS",', options: { breakLine: true } },
      { text: '    start="2015-01-01")' },
    ], { x: 5.25, y: 1.85, w: 4.1, h: 1.4, fontFace: "Courier New", fontSize: 14, color: "A8D5C2", valign: "top" });
    callout(s, 5.0, 3.55, 4.5, 1.45, "IN OUR DEMO", `Daily prices for ${R.headline.rows ? R.headline.rows.toLocaleString() : "~2,500"} trading days: Open, High, Low, Close, Volume.`);
  }

  // ================================================================ 7 CLEAN
  {
    const s = contentSlide("3. Clean and preprocess", 2, "Real data is messy. Missing values, outliers, different scales, text categories. Models can't handle NaN, and scale-sensitive models like logistic regression need standardised inputs. In our case, rolling averages produce NaNs in the first 50 rows, so we drop them.");
    const tiles = [
      ["FaQuestion", "Missing values", "Drop rows, or fill with mean, median or previous value."],
      ["FaExclamationTriangle", "Outliers", "Check if extreme values are errors or real events."],
      ["FaBalanceScale", "Scaling", "Put features on the same scale (e.g. standardise)."],
      ["FaTags", "Encoding", "Turn categories like city names into numbers."],
    ];
    for (let i = 0; i < 4; i++) {
      const x = 0.5 + (i % 2) * 3.0, y = 1.7 + Math.floor(i / 2) * 1.65;
      card(s, x, y, 2.85, 1.5);
      await iconBadge(s, tiles[i][0], x + 0.2, y + 0.2, 0.5, HEX.emerald, HEX.white, tiles[i][1]);
      T(s, tiles[i][1], { x: x + 0.85, y: y + 0.22, w: 1.9, h: 0.45, fontSize: 16, bold: true, color: HEX.ink, valign: "middle" });
      T(s, tiles[i][2], { x: x + 0.2, y: y + 0.8, w: 2.5, h: 0.65, fontSize: 14, color: HEX.deep, valign: "top" });
    }
    callout(s, 6.7, 1.7, 2.8, 3.15, "IN OUR DEMO", "Rolling averages need history, so the first ~50 days have gaps. We drop them.\n\nLogistic regression gets its features standardised inside a pipeline.");
  }

  // ================================================================ 8 EDA
  {
    const s = contentSlide("4. Explore the data (EDA)", 3, "EDA means looking before modelling. For stocks, prices trend, which makes them awkward for ML, so we switch to returns, the daily percentage change. The histogram shows most days are small moves with a few extreme days. And the key check: does yesterday's return tell us anything about today's? Correlation is basically zero.");
    s.addChart(pres.charts.BAR, [{ name: "Days", labels: R.hist.labels, values: R.hist.counts }], Object.assign({
      x: 0.5, y: 1.65, w: 5.6, h: 3.4, barDir: "col", barGapWidthPct: 5,
      chartColors: [HEX.emerald], showLegend: false, showTitle: true, title: `${R.headline.name}: daily returns (%)`,
      valGridLine: { color: "D5E0DB", size: 0.5 }, catGridLine: { style: "none" }, showValue: false,
    }, CHART_TXT));
    const pts = [
      ["Shape", "Bell-like with fat tails"],
      ["Average day", `${R.headline.mean_ret.toFixed(3)}% (tiny)`],
      ["Typical swing", `±${R.headline.std_ret.toFixed(2)}% per day`],
    ];
    pts.forEach((p, i) => {
      T(s, p[0], { x: 6.4, y: 1.7 + i * 0.62, w: 3.1, h: 0.25, fontSize: 12, bold: true, color: "5B6F68" });
      T(s, p[1], { x: 6.4, y: 1.95 + i * 0.62, w: 3.1, h: 0.3, fontSize: 16, bold: true, color: HEX.ink });
    });
    callout(s, 6.4, 3.65, 3.1, 1.4, "IN OUR DEMO", `Yesterday vs today correlation: ${R.headline.autocorr.toFixed(3)}. Almost no signal.`);
  }

  // ================================================================ 9 FEATURES
  {
    const s = contentSlide("5. Engineer features", 4, "Features are the inputs the model learns from, built from raw data using domain knowledge. Each group captures a different idea traders talk about. Important: every feature uses only information available at the close today. The target uses tomorrow's close, so it must never be used as an input.");
    const rows = [
      ["Group", "Features", "Idea"],
      ["Momentum", "1, 2, 5, 10-day returns", "Is it trending?"],
      ["Trend", "5/20 and 10/50 moving-average ratios", "Short vs long term"],
      ["Volatility", "10-day std of returns", "How jumpy lately?"],
      ["RSI", "Relative strength index (14)", "Overbought or oversold"],
      ["Volume", "Daily volume change", "Unusual activity"],
    ];
    const hdr = { bold: true, color: HEX.white, fill: { color: HEX.deep }, fontSize: 14, valign: "middle" };
    const cell = (t, b) => ({ text: t, options: { fontSize: 14, color: HEX.ink, bold: !!b, valign: "middle", fill: { color: HEX.mist } } });
    const tbl = rows.map((r, i) => (i === 0 ? r.map((t) => ({ text: t, options: hdr })) : r.map((t, j) => cell(t, j === 0))));
    s.addTable(tbl, { x: 0.5, y: 1.7, w: 9, colW: [1.7, 4.3, 3.0], rowH: 0.42, border: { type: "solid", color: HEX.white, pt: 2 } });
    T(s, [
      { text: "Target  ", options: { bold: true, color: HEX.emerald } },
      { text: "1 if tomorrow's close is above today's, else 0.   ", options: { color: HEX.ink } },
      { text: "Only past data goes in as inputs.", options: { italic: true, color: "5B6F68" } },
    ], { x: 0.5, y: 4.4, w: 9, h: 0.6, fontSize: 16, valign: "middle" });
  }

  // ================================================================ WORKED EXAMPLE
  {
    const s = contentSlide("Worked example: one row of data", 4, "Here are five real consecutive trading days for Reliance. Each row is one training example: the columns on the left are what we know at the close today, and the last column is the answer we are trying to predict, whether tomorrow closed higher. Walk through one row: pick a day, compute the return by hand from the closes if you like, and point out that nothing in the input columns looks at tomorrow.");
    const hdrO = { bold: true, color: HEX.white, fill: { color: HEX.deep }, fontSize: 14, valign: "middle", align: "center" };
    const cO = (t, extra) => ({ text: t, options: Object.assign({ fontSize: 14, color: HEX.ink, valign: "middle", align: "center", fill: { color: HEX.mist } }, extra || {}) });
    const rows = [["Date", "Close", "1-day return", "5/20 MA ratio", "RSI", "Tomorrow up?"].map((t) => ({ text: t, options: hdrO }))];
    R.example_rows.forEach((r) => rows.push([
      cO(r.date), cO(r.close.toFixed(1)), cO((r.ret_1d >= 0 ? "+" : "") + r.ret_1d.toFixed(2) + "%"),
      cO((r.ma_ratio >= 0 ? "+" : "") + r.ma_ratio.toFixed(2) + "%"), cO(r.rsi.toFixed(0)),
      cO(r.target ? "1  (yes)" : "0  (no)", { bold: true, color: r.target ? "13805C" : HEX.red }),
    ]));
    s.addTable(rows, { x: 0.5, y: 1.6, w: 9, colW: [1.6, 1.1, 1.6, 1.9, 0.9, 1.9], rowH: 0.36, border: { type: "solid", color: HEX.white, pt: 2 } });
    const defs = [
      ["1-day return", "Today's close ÷ yesterday's close − 1."],
      ["5/20 MA ratio", "5-day average ÷ 20-day average − 1. Above 0 means a rising trend."],
      ["RSI (0 to 100)", "Above 70 is often called overbought, below 30 oversold."],
    ];
    defs.forEach((d, i) => {
      const x = 0.5 + i * 3.05;
      card(s, x, 3.95, 2.9, 1.15);
      T(s, d[0], { x: x + 0.15, y: 4.02, w: 2.6, h: 0.3, fontSize: 14, bold: true, color: HEX.emerald });
      T(s, d[1], { x: x + 0.15, y: 4.32, w: 2.6, h: 0.75, fontSize: 14, color: HEX.ink, valign: "top" });
    });
  }

  // ================================================================ 10 TYPES OF ML
  {
    const s = contentSlide("Types of machine learning", null, "Three families. Supervised learning has labelled examples: inputs with known answers. That's what we use. Unsupervised has no labels: find structure, like customer segments. Reinforcement learning learns by trial and reward: game-playing AI and robotics. Within supervised: classification predicts a category, regression predicts a number.");
    const cols = [
      ["FaTag", "Supervised", "Learn from labelled examples", "Spam detection, house prices, our stock demo", true],
      ["FaProjectDiagram", "Unsupervised", "Find structure without labels", "Customer segments, anomaly detection", false],
      ["FaGamepad", "Reinforcement", "Learn by trial, error and reward", "Game AI, robotics, ad bidding", false],
    ];
    for (let i = 0; i < 3; i++) {
      const x = 0.5 + i * 3.05, c = cols[i];
      card(s, x, 1.5, 2.9, 3.0, c[4] ? HEX.accent6 : HEX.mist);
      await iconBadge(s, c[0], x + 0.25, 1.7, 0.65, c[4] ? HEX.deep : HEX.emerald, HEX.white, c[1]);
      T(s, c[1], { x: x + 0.25, y: 2.5, w: 2.4, h: 0.4, fontSize: 20, bold: true, color: HEX.ink, fontFace: "Cambria" });
      T(s, c[2], { x: x + 0.25, y: 2.95, w: 2.4, h: 0.6, fontSize: 14, bold: true, color: HEX.deep, valign: "top" });
      T(s, c[3], { x: x + 0.25, y: 3.6, w: 2.4, h: 0.8, fontSize: 14, color: HEX.ink, valign: "top" });
    }
    T(s, [
      { text: "Our demo: ", options: { bold: true, color: HEX.emerald } },
      { text: "supervised learning, specifically classification.", options: { color: HEX.ink } },
    ], { x: 0.5, y: 4.75, w: 9, h: 0.4, fontSize: 16 });
  }

  // ================================================================ 11 TRAIN
  {
    const s = contentSlide("6. Train a model", 5, "Training means showing the model many examples so it adjusts internal numbers to fit the pattern. We hold back a test set, data the model never sees during training, to check how it does on new data. Logistic regression is a weighted sum squashed into a probability. Random forest is many decision trees voting. Both simple enough to explain on a whiteboard.");
    T(s, "Split the data: train on the past, test on the future", { x: 0.5, y: 1.65, w: 9, h: 0.35, fontSize: 16, bold: true, color: HEX.ink });
    s.addShape(pres.shapes.RECTANGLE, { x: 0.5, y: 2.1, w: 7.2, h: 0.65, fill: { color: HEX.emerald }, line: { color: HEX.emerald }, objectName: "Train block" });
    s.addShape(pres.shapes.RECTANGLE, { x: 7.7, y: 2.1, w: 1.8, h: 0.65, fill: { color: HEX.amber }, line: { color: HEX.amber }, objectName: "Test block" });
    T(s, "Train (80%): learn patterns", { x: 0.5, y: 2.1, w: 7.2, h: 0.65, align: "center", valign: "middle", fontSize: 16, bold: true, color: HEX.white });
    T(s, "Test (20%)", { x: 7.7, y: 2.1, w: 1.8, h: 0.65, align: "center", valign: "middle", fontSize: 16, bold: true, color: HEX.ink });
    T(s, "2015", { x: 0.5, y: 2.8, w: 1, h: 0.25, fontSize: 12, color: "5B6F68" });
    T(s, "today", { x: 8.5, y: 2.8, w: 1, h: 0.25, fontSize: 12, color: "5B6F68", align: "right" });
    const models = [
      ["Logistic regression", "Weighted sum of features, squashed into a probability. Simple and fast."],
      ["Random forest", "Hundreds of decision trees voting together. Handles non-linear patterns."],
    ];
    models.forEach((m, i) => {
      const x = 0.5 + i * 2.95;
      card(s, x, 3.25, 2.8, 1.75);
      T(s, m[0], { x: x + 0.2, y: 3.4, w: 2.4, h: 0.35, fontSize: 16, bold: true, color: HEX.ink, fontFace: "Cambria" });
      T(s, m[1], { x: x + 0.2, y: 3.8, w: 2.4, h: 1.1, fontSize: 14, color: HEX.deep, valign: "top" });
    });
    callout(s, 6.5, 3.25, 3.0, 1.75, "IN OUR DEMO", "Both models, same features, same split. Then we compare.");
  }

  // ================================================================ HOW THE MODELS DECIDE
  {
    const s = contentSlide("How the two models decide", 5, "Logistic regression: each feature gets a weight, we add them up into a score, and squash the score into a probability between 0 and 1. Above 0.5 we predict up. Training means finding the weights that fit the past best. Random forest: build many small decision trees, each asking simple yes/no questions about the features and each trained on a random slice of the data. They vote and the majority wins. Neither model is magic: both only find patterns that are in the data, and for next-day stock moves there are very few.");
    // left card
    card(s, 0.5, 1.6, 4.4, 3.45);
    T(s, "Logistic regression", { x: 0.7, y: 1.7, w: 4.0, h: 0.35, fontSize: 18, bold: true, fontFace: "Cambria", color: HEX.ink });
    T(s, "score = w1 × return + w2 × trend + w3 × RSI + …", { x: 0.7, y: 2.08, w: 4.0, h: 0.55, fontSize: 14, italic: true, color: HEX.deep, valign: "top" });
    const steps = ["Weighted sum of the features", "Squash into a probability (0 to 1)", "Above 0.5: predict UP, else DOWN"];
    steps.forEach((t, i) => {
      const y = 2.7 + i * 0.7;
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.8, y, w: 3.8, h: 0.48, rectRadius: 0.08, fill: { color: i === 2 ? HEX.emerald : HEX.accent6 }, line: { color: i === 2 ? HEX.emerald : HEX.accent6 }, objectName: "LR step " + i });
      T(s, t, { x: 0.8, y, w: 3.8, h: 0.48, align: "center", valign: "middle", fontSize: 14, bold: true, color: i === 2 ? HEX.white : HEX.ink });
      if (i < 2) s.addShape(pres.shapes.DOWN_ARROW, { x: 2.55, y: y + 0.49, w: 0.3, h: 0.2, fill: { color: HEX.deep }, line: { color: HEX.deep }, objectName: "LR arrow " + i });
    });
    T(s, "Training = finding the weights that fit the past best.", { x: 0.7, y: 4.72, w: 4.0, h: 0.28, fontSize: 12, italic: true, color: "5B6F68" });
    // right card
    card(s, 5.1, 1.6, 4.4, 3.45);
    T(s, "Random forest", { x: 5.3, y: 1.7, w: 4.0, h: 0.35, fontSize: 18, bold: true, fontFace: "Cambria", color: HEX.ink });
    T(s, "Many small decision trees each cast a vote.", { x: 5.3, y: 2.08, w: 4.0, h: 0.3, fontSize: 14, italic: true, color: HEX.deep });
    const trees = [["RSI > 55?", "UP", HEX.emerald], ["Trend > 0?", "UP", HEX.emerald], ["Volatility high?", "DOWN", HEX.red]];
    trees.forEach((t, i) => {
      const x = 5.3 + i * 1.33;
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 2.5, w: 1.25, h: 1.25, rectRadius: 0.08, fill: { color: HEX.white }, line: { color: HEX.accent6, width: 1.5 }, objectName: "Tree " + (i + 1) });
      T(s, "Tree " + (i + 1), { x, y: 2.56, w: 1.25, h: 0.25, align: "center", fontSize: 12, bold: true, color: "5B6F68" });
      T(s, t[0], { x: x + 0.05, y: 2.82, w: 1.15, h: 0.4, align: "center", valign: "middle", fontSize: 12, color: HEX.ink });
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 0.1, y: 3.3, w: 1.05, h: 0.32, rectRadius: 0.1, fill: { color: t[2] }, line: { color: t[2] }, objectName: "Vote " + (i + 1) });
      T(s, "votes " + t[1], { x: x + 0.1, y: 3.3, w: 1.05, h: 0.32, align: "center", valign: "middle", fontSize: 12, bold: true, color: HEX.white });
    });
    s.addShape(pres.shapes.DOWN_ARROW, { x: 7.15, y: 3.8, w: 0.3, h: 0.22, fill: { color: HEX.deep }, line: { color: HEX.deep }, objectName: "Forest arrow" });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 5.6, y: 4.08, w: 3.4, h: 0.48, rectRadius: 0.08, fill: { color: HEX.emerald }, line: { color: HEX.emerald }, objectName: "Majority vote" });
    T(s, "Majority: 2 of 3 say UP, predict UP", { x: 5.6, y: 4.08, w: 3.4, h: 0.48, align: "center", valign: "middle", fontSize: 14, bold: true, color: HEX.white });
    T(s, "Real forests use hundreds of trees. This one is simplified.", { x: 5.3, y: 4.72, w: 4.0, h: 0.28, fontSize: 12, italic: true, color: "5B6F68" });
  }

  // ================================================================ 12 EVALUATE
  {
    const s = contentSlide("7. Evaluate honestly", 6, "A confusion matrix shows the four outcomes: true positive, false positive, false negative, true negative. Accuracy is the share correct. Precision: when the model says up, how often is it right? Recall: of the real up days, how many did it catch? But the most important idea: compare with a baseline. If the market goes up 53% of days, a model that always says up is 53% accurate for free.");
    const g = [["True negative", "Said down, was down", HEX.accent6], ["False positive", "Said up, was down", "F6C9BD"], ["False negative", "Said down, was up", "F6C9BD"], ["True positive", "Said up, was up", HEX.accent6]];
    T(s, "Predicted: down", { x: 1.55, y: 1.65, w: 1.6, h: 0.3, align: "center", fontSize: 12, bold: true, color: "5B6F68" });
    T(s, "Predicted: up", { x: 3.2, y: 1.65, w: 1.6, h: 0.3, align: "center", fontSize: 12, bold: true, color: "5B6F68" });
    T(s, "Actual: down", { x: 0.3, y: 2.0, w: 1.2, h: 1.4, align: "right", valign: "middle", fontSize: 12, bold: true, color: "5B6F68" });
    T(s, "Actual: up", { x: 0.3, y: 3.45, w: 1.2, h: 1.4, align: "right", valign: "middle", fontSize: 12, bold: true, color: "5B6F68" });
    g.forEach((c, i) => {
      const x = 1.55 + (i % 2) * 1.65, y = 2.0 + Math.floor(i / 2) * 1.45;
      s.addShape(pres.shapes.RECTANGLE, { x, y, w: 1.6, h: 1.4, fill: { color: c[2] }, line: { color: HEX.white, width: 2 }, objectName: c[0] });
      T(s, c[0], { x: x + 0.08, y: y + 0.25, w: 1.44, h: 0.4, align: "center", fontSize: 14, bold: true, color: HEX.ink });
      T(s, c[1], { x: x + 0.08, y: y + 0.7, w: 1.44, h: 0.6, align: "center", fontSize: 12, color: HEX.ink, valign: "top" });
    });
    const defs = [["Accuracy", "Share of all predictions that were right"], ["Precision", "When it says up, how often is it right?"], ["Recall", "Of the real up days, how many did it catch?"]];
    defs.forEach((d, i) => {
      T(s, d[0], { x: 5.2, y: 1.65 + i * 0.75, w: 4.3, h: 0.3, fontSize: 16, bold: true, color: HEX.emerald });
      T(s, d[1], { x: 5.2, y: 1.95 + i * 0.75, w: 4.3, h: 0.35, fontSize: 14, color: HEX.ink });
    });
    callout(s, 5.2, 3.95, 4.3, 1.05, "ALWAYS USE A BASELINE", "If the market rises 53% of days, 'always say up' scores 53% for free.");
  }

  // ================================================================ READING OUR CONFUSION MATRIX
  {
    const cmx = R.confusion, n = cmx.tn + cmx.fp + cmx.fn + cmx.tp;
    const upShare = (cmx.fp + cmx.tp) / n;
    const s = contentSlide("Reading our own results", 6, "These are the real counts from the random forest on Reliance, on days it had never seen. Walk the arithmetic: accuracy is the two green boxes divided by everything. Then point at the false positives: the model says 'up' on most days. When a stock rises about half the time, 'up' is a safe guess, but it is no insight. High recall here is not skill, it's what you get from saying up a lot. That is why we always compare with a baseline.");
    const cells = [
      ["True negative", cmx.tn, HEX.accent6], ["False positive", cmx.fp, "F6C9BD"],
      ["False negative", cmx.fn, "F6C9BD"], ["True positive", cmx.tp, HEX.accent6],
    ];
    T(s, "Predicted: down", { x: 1.6, y: 1.6, w: 1.7, h: 0.3, align: "center", fontSize: 12, bold: true, color: "5B6F68" });
    T(s, "Predicted: up", { x: 3.35, y: 1.6, w: 1.7, h: 0.3, align: "center", fontSize: 12, bold: true, color: "5B6F68" });
    T(s, "Actual: down", { x: 0.3, y: 1.95, w: 1.25, h: 1.5, align: "right", valign: "middle", fontSize: 12, bold: true, color: "5B6F68" });
    T(s, "Actual: up", { x: 0.3, y: 3.5, w: 1.25, h: 1.5, align: "right", valign: "middle", fontSize: 12, bold: true, color: "5B6F68" });
    cells.forEach((c, i) => {
      const x = 1.6 + (i % 2) * 1.75, y = 1.95 + Math.floor(i / 2) * 1.55;
      s.addShape(pres.shapes.RECTANGLE, { x, y, w: 1.7, h: 1.5, fill: { color: c[2] }, line: { color: HEX.white, width: 2 }, objectName: c[0] });
      T(s, String(c[1]), { x, y: y + 0.2, w: 1.7, h: 0.7, align: "center", valign: "middle", fontSize: 36, bold: true, fontFace: "Cambria", color: HEX.ink });
      T(s, c[0], { x, y: y + 0.95, w: 1.7, h: 0.3, align: "center", fontSize: 14, color: HEX.ink });
    });
    const maths = [
      ["Accuracy", `(${cmx.tn} + ${cmx.tp}) ÷ ${n} = ${pct((cmx.tn + cmx.tp) / n)}`],
      ["Precision", `${cmx.tp} ÷ (${cmx.tp} + ${cmx.fp}) = ${pct(cmx.precision)}`],
      ["Recall", `${cmx.tp} ÷ (${cmx.tp} + ${cmx.fn}) = ${pct(cmx.recall)}`],
    ];
    maths.forEach((m, i) => {
      T(s, m[0], { x: 5.4, y: 1.6 + i * 0.7, w: 4.1, h: 0.28, fontSize: 14, bold: true, color: HEX.emerald });
      T(s, m[1], { x: 5.4, y: 1.9 + i * 0.7, w: 4.1, h: 0.32, fontSize: 16, color: HEX.ink });
    });
    callout(s, 5.4, 3.8, 4.1, 1.25, "WHAT THIS TELLS US", `The model says "up" on ${pct(upShare, 0)} of days. That inflates recall but gives no real edge over the baseline.`);
  }

  // ================================================================ 13 OVERFIT
  {
    const s = contentSlide("Overfitting and underfitting", null, "Underfitting: the model is too simple to capture the pattern, bad on both train and test. Overfitting: the model memorises noise in the training data: great on train, poor on test. The tell-tale sign is a large gap between train and test accuracy. Noisy data like stock returns is especially prone to overfitting, because there's so much noise to memorise.");
    const cards3 = [
      ["Underfit", "Too simple", "Misses the pattern", "Train 55% / Test 54%", HEX.blue],
      ["Good fit", "Just right", "Captures the signal", "Train 82% / Test 80%", HEX.emerald],
      ["Overfit", "Too complex", "Memorises the noise", "Train 99% / Test 52%", HEX.red],
    ];
    cards3.forEach((c, i) => {
      const x = 0.5 + i * 3.05;
      card(s, x, 1.45, 2.9, 3.0);
      // mini curve drawing with line segments
      const pts = [[0.2, 0.6], [0.7, 0.4], [1.2, 0.55], [1.8, 0.25], [2.4, 0.4]];
      pts.forEach((p) => s.addShape(pres.shapes.OVAL, { x: x + 0.25 + p[0] - 0.05, y: 1.65 + p[1] * 1.0 - 0.05 + 0.1, w: 0.1, h: 0.1, fill: { color: HEX.deep }, line: { color: HEX.deep }, objectName: "data point" }));
      const shapes = [
        [[0.2, 0.55], [2.4, 0.45]],
        [[0.2, 0.62], [0.7, 0.45], [1.2, 0.45], [1.8, 0.35], [2.4, 0.42]],
        [[0.2, 0.6], [0.7, 0.4], [1.2, 0.55], [1.8, 0.25], [2.4, 0.4]],
      ][i];
      for (let k = 0; k < shapes.length - 1; k++) {
        const [a, b] = [shapes[k], shapes[k + 1]];
        const x1 = x + 0.25 + a[0], x2 = x + 0.25 + b[0], y1 = 1.75 + a[1], y2 = 1.75 + b[1];
        s.addShape(pres.shapes.LINE, { x: x1, y: Math.min(y1, y2), w: x2 - x1, h: Math.max(Math.abs(y2 - y1), 0.0001), flipV: y2 < y1, line: { color: c[4], width: 3 }, objectName: c[0] + " curve " + k });
      }
      T(s, c[0], { x: x + 0.25, y: 2.95, w: 2.4, h: 0.35, fontSize: 20, bold: true, color: c[4], fontFace: "Cambria" });
      T(s, c[1] + ": " + c[2].toLowerCase(), { x: x + 0.25, y: 3.35, w: 2.4, h: 0.55, fontSize: 14, color: HEX.ink, valign: "top" });
      T(s, c[3], { x: x + 0.25, y: 3.95, w: 2.4, h: 0.3, fontSize: 12, italic: true, color: "5B6F68" });
    });
    T(s, [
      { text: "Spot it: ", options: { bold: true, color: HEX.emerald } },
      { text: "a big gap between training and test accuracy. (Illustrative numbers.)", options: { color: HEX.ink } },
    ], { x: 0.5, y: 4.75, w: 9, h: 0.4, fontSize: 16 });
  }

  // ================================================================ 14 LEAKAGE
  {
    const s = contentSlide("Data leakage: peeking at the future", null, "Leakage means information from outside the training window sneaks into training. The classic version for time series: shuffle the rows before splitting. Neighbouring days look alike, so the model has effectively seen the answers. Scores look great, then collapse in real use. We'll demonstrate this live.");
    const drawRow = (y, label, pattern, ok) => {
      T(s, label, { x: 0.5, y, w: 9, h: 0.35, fontSize: 16, bold: true, color: ok ? HEX.emerald : HEX.red });
      for (let i = 0; i < 25; i++) {
        const isTest = pattern(i);
        s.addShape(pres.shapes.RECTANGLE, { x: 0.5 + i * 0.36, y: y + 0.42, w: 0.32, h: 0.5, fill: { color: isTest ? HEX.amber : HEX.emerald }, line: { color: HEX.white, width: 0.5 }, objectName: `${label} day ${i}` });
      }
    };
    const randTest = new Set([2, 5, 9, 12, 16, 19, 22]);
    drawRow(1.5, "Time-based split (correct): train on the past, test on the future", (i) => i >= 20, true);
    drawRow(2.85, "Random split (leaky): test days are surrounded by training days", (i) => randTest.has(i), false);
    s.addShape(pres.shapes.RECTANGLE, { x: 0.5, y: 4.4, w: 0.3, h: 0.2, fill: { color: HEX.emerald }, line: { color: HEX.emerald }, objectName: "Legend train" });
    T(s, "Train", { x: 0.9, y: 4.37, w: 0.8, h: 0.25, fontSize: 12, color: HEX.ink });
    s.addShape(pres.shapes.RECTANGLE, { x: 1.8, y: 4.4, w: 0.3, h: 0.2, fill: { color: HEX.amber }, line: { color: HEX.amber }, objectName: "Legend test" });
    T(s, "Test", { x: 2.2, y: 4.37, w: 0.8, h: 0.25, fontSize: 12, color: HEX.ink });
    T(s, "Too-good-to-be-true accuracy? Check for leakage first.", { x: 0.5, y: 4.75, w: 9, h: 0.4, fontSize: 16, bold: true, color: HEX.ink });
  }

  // ================================================================ DEMO PREVIEW: NOTEBOOK
  {
    const s = contentSlide("What you'll see: the notebook", null, "This is a real screenshot of the notebook. It runs top to bottom in about 15 minutes. Each section has a markdown explanation, then the code, then the chart. Encourage students to rerun it later with a different stock by changing two lines at the top.");
    s.addImage({ path: path.join(IMG, "nb_eda.png"), x: 0.5, y: 1.45, w: 4.1, h: 3.35, altText: "Screenshot of the Jupyter notebook showing return charts", objectName: "Notebook screenshot" });
    s.addShape(pres.shapes.RECTANGLE, { x: 0.5, y: 1.45, w: 4.1, h: 3.35, fill: { type: "none" }, line: { color: HEX.deep, width: 1 }, objectName: "Screenshot frame" });
    const steps = [
      ["Load and clean real NSE prices", ""],
      ["Explore: price, returns, signal check", ""],
      ["Engineer features and the up/down label", ""],
      ["Train two models on the past, test on the future", ""],
      ["Compare against the baseline, then run a backtest", ""],
      ["Break it on purpose: the leakage experiment", ""],
    ];
    steps.forEach((st, i) => {
      const y = 1.45 + i * 0.58;
      s.addShape(pres.shapes.OVAL, { x: 5.0, y, w: 0.38, h: 0.38, fill: { color: HEX.emerald }, line: { color: HEX.emerald }, objectName: "step num " + i });
      T(s, String(i + 1), { x: 5.0, y, w: 0.38, h: 0.38, align: "center", valign: "middle", fontSize: 14, bold: true, color: HEX.white });
      T(s, st[0], { x: 5.55, y: y - 0.05, w: 3.95, h: 0.48, fontSize: 14, color: HEX.ink, valign: "middle" });
    });
    T(s, "About 15 minutes. Markdown explanations sit between the code cells.", { x: 0.5, y: 4.9, w: 9, h: 0.3, fontSize: 12, italic: true, color: "5B6F68" });
  }

  // ================================================================ DEMO PREVIEW: DASHBOARD
  {
    const s = contentSlide("What you'll see: the dashboard", null, "The dashboard has a sidebar with controls: pick the market and stock, the model, how much data to test on, and crucially the split type. Four tabs follow the lifecycle. Tab 1 explores the data. Tab 2 shows features. Tab 3 trains the model live and shows accuracy against the baseline, a confusion matrix and a toy backtest. Tab 4 is the punchline: the leakage comparison. Tell students to flip the split radio button and watch the accuracy jump.");
    const shots = [
      ["dash_explore.png", "1  Explore", "Price, volume, return distribution"],
      ["dash_model.png", "3  Model", "Accuracy vs baseline, confusion matrix"],
      ["dash_leak.png", "4  Leakage trap", "Same model, honest vs leaky split"],
    ];
    shots.forEach((sh, i) => {
      const x = 0.5 + i * 3.05;
      s.addImage({ path: path.join(IMG, sh[0]), x, y: 1.4, w: 2.9, h: 1.81, altText: "Dashboard tab: " + sh[1], objectName: "Dashboard " + sh[1] });
      s.addShape(pres.shapes.RECTANGLE, { x, y: 1.4, w: 2.9, h: 1.81, fill: { type: "none" }, line: { color: HEX.deep, width: 1 }, objectName: "Frame " + sh[1] });
      T(s, sh[1], { x, y: 3.3, w: 2.9, h: 0.35, fontSize: 16, bold: true, fontFace: "Cambria", color: HEX.emerald });
      T(s, sh[2], { x, y: 3.68, w: 2.9, h: 0.55, fontSize: 14, color: HEX.ink, valign: "top" });
    });
    callout(s, 0.5, 4.3, 9, 0.8, "TRY THIS", "Sidebar: switch the split from time-based to random shuffle and watch accuracy rise. Then ask why.");
  }

  // ================================================================ 15 DEMO DIVIDER
  {
    pres.addSection({ title: "Live demo" });
    const s = pres.addSlide({ masterName: "DARK_SECTION", sectionTitle: "Live demo" });
    s.addNotes("Switch to Jupyter now. Run the notebook top to bottom: it follows the same seven stages as the slides. Then switch to the Streamlit dashboard and play with the controls, especially the split toggle.");
    await iconBadge(s, "FaLaptopCode", 0.7, 1.35, 1.0, HEX.emerald, HEX.white, "Demo");
    T(s, "ACT 2", { x: 0.7, y: 0.75, w: 6, h: 0.35, fontSize: 16, bold: true, charSpacing: 4, color: HEX.amber });
    T(s, "Live demo", { x: 0.7, y: 2.55, w: 8, h: 0.9, fontSize: 44, bold: true, fontFace: "Cambria", color: HEX.white });
    T(s, [
      { text: "1  Jupyter notebook: the full pipeline, cell by cell", options: { breakLine: true } },
      { text: "2  Streamlit dashboard: explore, train, break it", options: {} },
    ], { x: 0.7, y: 3.55, w: 8.5, h: 1.0, fontSize: 18, color: "A8D5C2", valign: "top", paraSpaceAfter: 6 });
  }

  // ================================================================ ACT 3 DIVIDER
  {
    const s = pres.addSlide({ masterName: "DARK_SECTION", sectionTitle: "Live demo" });
    s.addNotes("Act three: the twist. Return from the demo to the slides. Ask: so did the crystal ball work? Let them predict, then reveal the numbers on the next slide.");
    await iconBadge(s, "FaBolt", 0.7, 1.35, 1.0, HEX.amber, HEX.ink, "Act 3");
    T(s, "ACT 3", { x: 0.7, y: 0.75, w: 6, h: 0.35, fontSize: 16, bold: true, charSpacing: 4, color: HEX.amber });
    T(s, "The twist", { x: 0.7, y: 2.55, w: 8.6, h: 0.9, fontSize: 44, bold: true, fontFace: "Cambria", color: HEX.white });
    T(s, "Did the crystal ball work?", { x: 0.7, y: 3.55, w: 8.5, h: 0.5, fontSize: 18, color: "A8D5C2" });
  }

  // ================================================================ 16 RESULTS
  {
    const s = contentSlide("Result: the model vs the baseline", null, "Here's the result for a random forest on each stock, using the correct time-based split. Green is the model, amber is the baseline of always guessing the more common direction. The two bars are very close and the sign of the difference is not consistent across stocks. That's what noise looks like.");
    const labels = R.stocks.map((x) => x.name);
    s.addChart(pres.charts.BAR, [
      { name: "Random forest", labels, values: R.stocks.map((x) => +(x.acc * 100).toFixed(1)) },
      { name: "Baseline (always guess one side)", labels, values: R.stocks.map((x) => +(x.base * 100).toFixed(1)) },
    ], Object.assign({
      x: 0.5, y: 1.4, w: 6.2, h: 3.7, barDir: "col", barGapWidthPct: 60,
      chartColors: [HEX.emerald, HEX.amber], showLegend: true, legendPos: "b",
      showTitle: true, title: `Test accuracy (%), ${R.market}`,
      showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0",
      valAxisMinVal: 40, valAxisMaxVal: 65, valGridLine: { color: "D5E0DB", size: 0.5 }, catGridLine: { style: "none" },
    }, CHART_TXT));
    const wins = R.stocks.filter((x) => x.acc > x.base).length;
    T(s, `${wins} of ${R.stocks.length}`, { x: 7.0, y: 1.7, w: 2.5, h: 0.8, fontSize: 40, bold: true, fontFace: "Cambria", color: HEX.emerald });
    T(s, "stocks where the model beat the baseline", { x: 7.0, y: 2.5, w: 2.5, h: 0.65, fontSize: 14, color: HEX.ink, valign: "top" });
    const avg = R.stocks.reduce((a, x) => a + (x.acc - x.base) * 100, 0) / R.stocks.length;
    T(s, (avg >= 0 ? "+" : "") + avg.toFixed(1) + " pts", { x: 7.0, y: 3.3, w: 2.5, h: 0.8, fontSize: 36, bold: true, fontFace: "Cambria", color: HEX.deep });
    T(s, "average edge over baseline", { x: 7.0, y: 4.1, w: 2.5, h: 0.5, fontSize: 14, color: HEX.ink, valign: "top" });
  }

  // ================================================================ 17 LEAK REVEAL
  {
    const s = contentSlide("Same model, two splits", null, "Same data, same model. The only thing that changed is how we split. The random split looks better, but it's cheating: it can't be reproduced in real life because you cannot train on the future. This is why 'it worked in my notebook' is not evidence.");
    const labels = Object.keys(R.leak);
    s.addChart(pres.charts.BAR, [
      { name: "Time-based (correct)", labels, values: labels.map((k) => +(R.leak[k].time * 100).toFixed(1)) },
      { name: "Random shuffle (leaky)", labels, values: labels.map((k) => +(R.leak[k].random * 100).toFixed(1)) },
    ], Object.assign({
      x: 0.5, y: 1.4, w: 5.8, h: 3.7, barDir: "col", barGapWidthPct: 70,
      chartColors: [HEX.emerald, HEX.red], showLegend: true, legendPos: "b",
      showTitle: true, title: `Test accuracy (%), ${R.headline.name}`,
      showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0",
      valAxisMinVal: 40, valAxisMaxVal: 80, valGridLine: { color: "D5E0DB", size: 0.5 }, catGridLine: { style: "none" },
    }, CHART_TXT));
    const gain = Math.max(...labels.map((k) => (R.leak[k].random - R.leak[k].time) * 100));
    T(s, "+" + gain.toFixed(1) + " pts", { x: 6.7, y: 1.7, w: 2.8, h: 0.8, fontSize: 40, bold: true, fontFace: "Cambria", color: HEX.red });
    T(s, "apparent boost from leakage alone", { x: 6.7, y: 2.5, w: 2.8, h: 0.6, fontSize: 14, color: HEX.ink, valign: "top" });
    callout(s, 6.7, 3.3, 2.8, 1.75, "THE LESSON", "Nothing about the model changed. Only the evaluation did. Be suspicious of great scores.");
  }

  // ================================================================ 18 STAT TAKEAWAY
  {
    const s = contentSlide("So, is ML the crystal ball?", null, "Callback to the opening: remember the crystal ball that turned one lakh into hundreds of crores? Honest answer: no, not in any way that survives costs and scrutiny with these simple methods. That is itself a data science result. Markets are competitive: any easy pattern gets traded away. Our model's edge is within noise, and the toy backtest shows trading costs would erase it. Knowing when a problem is not suited to ML is a valuable skill.");
    const stats = [
      [pct(R.headline.acc), "model accuracy", HEX.emerald],
      [pct(R.headline.base), "baseline accuracy", HEX.amber],
      [(R.headline.edge >= 0 ? "+" : "") + R.headline.edge.toFixed(1) + " pts", "edge, within noise", HEX.deep],
    ];
    stats.forEach((st, i) => {
      const x = 0.5 + i * 3.05;
      card(s, x, 1.5, 2.9, 1.7);
      T(s, st[0], { x, y: 1.7, w: 2.9, h: 0.85, align: "center", fontSize: 40, bold: true, fontFace: "Cambria", color: st[2] });
      T(s, st[1], { x, y: 2.6, w: 2.9, h: 0.4, align: "center", fontSize: 14, color: HEX.ink });
    });
    T(s, `${R.headline.name}, random forest, time-based split`, { x: 0.5, y: 3.3, w: 9, h: 0.3, fontSize: 12, italic: true, color: "5B6F68" });
    const why = [
      "Markets are competitive: easy patterns get traded away",
      "Signal is weak and changes over time; noise dominates",
      `After trading costs the toy strategy ends at ${R.headline.strat.toFixed(2)}x vs ${R.headline.bh.toFixed(2)}x for buy and hold`,
    ];
    T(s, why.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < why.length - 1 } })), { x: 0.5, y: 3.75, w: 9, h: 1.3, fontSize: 16, color: HEX.ink, valign: "top", paraSpaceAfter: 6 });
  }

  // ================================================================ 19 WHERE ML WORKS
  {
    pres.addSection({ title: "Real world" });
    const s = contentSlide("Where ML does work", null, "ML works when the pattern is stable and there is lots of data. Fraud: fraudsters behave in recognisable ways. Recommendations: your taste is consistent. Demand and occupancy forecasting: strong daily and weekly seasonality. Medical imaging: the pattern is physical and doesn't adapt. Stocks are the opposite: a competitive, adaptive system. Mention parking occupancy and pricing if it fits the audience.");
    const rows = [
      ["Problem", "Why", "ML fit"],
      ["Stock direction", "Competitive, signal weak and shifting", "Hard"],
      ["Fraud detection", "Fraud has recognisable patterns, huge data", "Strong"],
      ["Recommendations", "Tastes are consistent and data is plentiful", "Strong"],
      ["Demand / parking occupancy", "Clear daily and weekly seasonality", "Strong"],
      ["Medical imaging", "Stable physical patterns", "Strong"],
    ];
    const hdr = { bold: true, color: HEX.white, fill: { color: HEX.deep }, fontSize: 14, valign: "middle" };
    const tbl = rows.map((r, i) =>
      i === 0 ? r.map((t) => ({ text: t, options: hdr })) :
      r.map((t, j) => ({ text: t, options: { fontSize: 14, bold: j !== 1, valign: "middle", color: j === 2 ? (t === "Hard" ? HEX.red : "13805C") : HEX.ink, fill: { color: i === 1 ? "FBE3DB" : HEX.mist } } })));
    s.addTable(tbl, { x: 0.5, y: 1.5, w: 9, colW: [2.9, 4.8, 1.3], rowH: 0.5, border: { type: "solid", color: HEX.white, pt: 2 } });
    T(s, "Rule of thumb: ML pays off when patterns are stable and data is plentiful.", { x: 0.5, y: 4.75, w: 9, h: 0.4, fontSize: 16, bold: true, color: HEX.emerald });
  }

  // ================================================================ 20 DEPLOY
  {
    const s = contentSlide("After the notebook: production", null, "A notebook is not a product. In industry, the model sits at the end of a data pipeline, gets served through an API or dashboard, and must be monitored: data changes, the world changes, and models decay, which is called drift. This is where data engineering, the pipelines feeding the models, matters as much as the model itself.");
    const steps = [["FaDatabase", "Data pipeline", "Reliable, automated ingestion"], ["FaCogs", "Train", "Reproducible training runs"], ["FaCloud", "Deploy", "API or dashboard"], ["FaEye", "Monitor", "Accuracy, drift, data quality"], ["FaSyncAlt", "Retrain", "Refresh when it decays"]];
    for (let i = 0; i < 5; i++) {
      const x = 0.5 + i * 1.82;
      card(s, x, 1.6, 1.68, 2.2);
      await iconBadge(s, steps[i][0], x + 0.5, 1.8, 0.68, HEX.emerald, HEX.white, steps[i][1]);
      T(s, steps[i][1], { x, y: 2.65, w: 1.68, h: 0.35, align: "center", fontSize: 16, bold: true, color: HEX.ink });
      T(s, steps[i][2], { x: x + 0.1, y: 3.05, w: 1.48, h: 0.65, align: "center", fontSize: 14, color: HEX.deep, valign: "top" });
    }
    callout(s, 0.5, 4.0, 9, 1.0, "KEY IDEA", "Models decay as the world changes (drift). In real teams, most of the work is the pipeline and monitoring around the model.");
  }

  // ================================================================ GLOSSARY
  {
    const s = contentSlide("Key terms to remember", null, "A one-page cheat sheet. If students remember only these eight terms they can follow most conversations about machine learning projects. Suggest they screenshot this slide.");
    const terms = [
      ["Feature", "An input the model learns from"],
      ["Label (target)", "The answer we want to predict"],
      ["Train / test split", "Learn on one part, judge on another"],
      ["Overfitting", "Memorising noise, not patterns"],
      ["Data leakage", "Future information sneaking into training"],
      ["Baseline", "The simple guess your model must beat"],
      ["Backtest", "Replaying a strategy on past data"],
      ["Drift", "The world changes, so the model decays"],
    ];
    terms.forEach((t, i) => {
      const x = 0.5 + (i % 2) * 4.6, y = 1.4 + Math.floor(i / 2) * 0.9;
      card(s, x, y, 4.4, 0.78);
      T(s, t[0], { x: x + 0.2, y: y + 0.08, w: 4.0, h: 0.3, fontSize: 14, bold: true, color: HEX.emerald });
      T(s, t[1], { x: x + 0.2, y: y + 0.4, w: 4.0, h: 0.3, fontSize: 14, color: HEX.ink });
    });
  }

  // ================================================================ 21 TAKEAWAYS
  {
    pres.addSection({ title: "Wrap-up" });
    const s = pres.addSlide({ masterName: "DARK_SECTION", sectionTitle: "Wrap-up" });
    s.addNotes("Recap the five points, then point to next steps. Invite questions. Mention the notebook and dashboard are shared so they can rerun everything.");
    T(s, "Takeaways", { x: 0.6, y: 0.4, w: 8.8, h: 0.8, fontSize: 36, bold: true, fontFace: "Cambria", color: HEX.white });
    const tk = [
      "The workflow matters more than the model",
      "Always compare against a baseline",
      "Respect time: train on the past, test on the future",
      "Too good to be true usually is. Check for leakage",
      "Not every problem suits ML. Know which ones do",
    ];
    for (let i = 0; i < tk.length; i++) {
      const y = 1.4 + i * 0.58;
      s.addShape(pres.shapes.OVAL, { x: 0.6, y, w: 0.4, h: 0.4, fill: { color: HEX.emerald }, line: { color: HEX.emerald }, objectName: "num " + i });
      T(s, String(i + 1), { x: 0.6, y, w: 0.4, h: 0.4, align: "center", valign: "middle", fontSize: 14, bold: true, color: HEX.white });
      T(s, tk[i], { x: 1.2, y, w: 4.4, h: 0.4, fontSize: 14, color: HEX.white, valign: "middle" });
    }
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 6.0, y: 1.4, w: 3.4, h: 2.8, rectRadius: 0.1, fill: { color: HEX.deep }, line: { color: HEX.deep }, objectName: "Next steps card" });
    T(s, "Next steps", { x: 6.25, y: 1.55, w: 3, h: 0.4, fontSize: 18, bold: true, fontFace: "Cambria", color: HEX.amber });
    T(s, ["Rerun the notebook with another stock", "Add your own feature", "Try Kaggle: Titanic, House Prices", "Build a small project end to end"].map((t, i, a) => ({ text: t, options: { bullet: true, breakLine: i < a.length - 1 } })),
      { x: 6.25, y: 2.05, w: 3.0, h: 2.0, fontSize: 14, color: HEX.white, valign: "top", paraSpaceAfter: 6 });
    T(s, "Questions?", { x: 0.6, y: 4.55, w: 8.8, h: 0.6, fontSize: 28, bold: true, fontFace: "Cambria", color: "A8D5C2" });
  }

  const OUT = path.join(__dirname, "..", "slides", "stock_ml_demo.pptx");
  await pres.writeFile({ fileName: OUT });
  console.log("wrote", OUT);
})();
