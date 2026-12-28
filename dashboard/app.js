const $ = (s) => document.querySelector(s);
const pages = [
  "Chat playground",
  "Schema explorer",
  "Query inspector",
  "Evaluation",
  "Databases",
];
const icons = [
  "M3 4h18v13H8l-5 4z M7 9h10M7 13h6",
  "M9 3h6v5H9z M12 8v5M5 16v-3h14v3M2 16h6v5H2z M16 16h6v5h-6z",
  "M3 13h4l3-9 4 16 3-7h4",
  "M4 3v18h17M8 16v-5m5 5V5m5 11V8",
  "M4 6c0-5 16-5 16 0s-16 5-16 0v12c0 5 16 5 16 0V6M4 12c0 5 16 5 16 0",
];
const questions = {
  furniture: [
    "What is your cheapest sofa?",
    "Is the OrthoPlus queen mattress available at Whitefield?",
    "Where is my order 51790?",
  ],
  lodging: [
    "Is Cedar available in Manali?",
    "Lagoon nightly rate",
    "What is the cancellation policy?",
  ],
  academy: [
    "Robotics seats left",
    "Ceramics tuition",
    "When does Robotics start?",
  ],
};
const db = $("#db");
const feed = $("#feed");
let session,
  latest,
  page = 0;
function el(tag, parent, text = "", cls = "") {
  const x = document.createElement(tag);
  x.className = cls;
  x.textContent = text;
  parent.append(x);
  return x;
}
function panel(parent, title) {
  const p = el("div", parent, "", "panel");
  el("h3", p, title);
  return p;
}
function row(p, label, value) {
  const r = el("div", p, "", "row");
  el("span", r, label, "hint");
  el("b", r, value);
}
async function api(path, body) {
  const res = await fetch(
    "/demo/" + path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (!res.ok) throw Error("Unavailable");
  return res.json();
}
function inspect() {
  $("#inspect").replaceChildren();
  const details = panel($("#inspect"), "Last request");
  for (const p of [details, $("#preview")]) {
    p.replaceChildren();
    if (!latest) {
      el("p", p, "Send a question to inspect its execution.", "hint");
      continue;
    }
    const { stages: t, reply, ms } = latest;
    row(p, "Intent", t.intent);
    row(p, "Selected tables", t.tables);
    row(p, "SQL generation", t.generated ? "Generated" : "Skipped");
    row(
      p,
      "SQL validation",
      t.validated ? "Passed" : t.generated ? "Blocked" : "Skipped",
    );
    row(p, "Database", t.database_ms.toFixed(1) + " ms");
    row(p, "Corrections", t.retries);
    row(
      p,
      "Evidence",
      t.claims
        ? Math.round(t.coverage * t.claims) + " / " + t.claims + " claims"
        : "Insufficient",
    );
    row(p, "Response time", ms + " ms");
    el(
      "p",
      p,
      reply.handoff ? "Human handoff" : "✓ Verified answer",
      reply.handoff ? "warn" : "tag",
    );
  }
}
function reset() {
  session = crypto.randomUUID();
  latest = null;
  inspect();
  feed.replaceChildren();
  el("h3", feed, db.selectedOptions[0].textContent);
  el("p", feed, "Ask a question or try one of the examples below.", "hint");
  $("#suggest").replaceChildren();
  for (const q of questions[db.value])
    el("button", $("#suggest"), q).onclick = () => {
      $("#question").value = q;
      $("form").requestSubmit();
    };
}
$("form").onsubmit = async (e) => {
  e.preventDefault();
  const input = $("#question"),
    message = input.value.trim(),
    id = session;
  if (!message || input.disabled) return;
  el("div", feed, message, "bubble user");
  const b = el("div", feed, "Checking live data…", "bubble");
  feed.scrollTop = feed.scrollHeight;
  input.value = "";
  input.disabled = true;
  const start = performance.now();
  try {
    const data = await api(db.value + "/ask", { session, message });
    if (id !== session) return;
    const ms = Math.round(performance.now() - start);
    latest = { ...data, ms };
    b.textContent = data.reply.answer;
    el(
      "div",
      b,
      (data.reply.handoff ? "Human handoff" : "✓ Verified answer") +
        " · " +
        ms +
        " ms",
      data.reply.handoff ? "warn" : "tag",
    );
    inspect();
  } catch {
    b.textContent =
      "Unable to reach the local source. Check the development database.";
  } finally {
    input.disabled = false;
    input.focus({ preventScroll: true });
    feed.scrollTop = feed.scrollHeight;
  }
};
async function schema() {
  const root = $("#schema"),
    source = db.value;
  root.textContent = "Loading schema…";
  const data = await api(source + "/schema");
  if (db.value !== source) return;
  root.replaceChildren();
  const graph = panel(root, "Public tables · select a node"),
    details = panel(root, "Columns");
  const names = Object.keys(data.tables),
    height = 90 * Math.ceil(names.length / 2);
  function draw(key) {
    graph.querySelector("svg")?.remove();
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 670 " + height);
    svg.setAttribute("class", "graph");
    graph.append(svg);
    const make = (tag, atts, parent = svg) => {
      const node = document.createElementNS(svg.namespaceURI, tag);
      for (const [name, value] of Object.entries(atts))
        node.setAttribute(name, value);
      parent.append(node);
      return node;
    };
    const pos = (n) => {
      const i = names.indexOf(n);
      return [i % 2 ? 520 : 150, 45 + Math.floor(i / 2) * 90];
    };
    for (const e of data.edges) {
      const [x, y] = pos(e.src),
        [u, v] = pos(e.dst);
      const mid = x === u ? (x < 330 ? 335 : 340) : (x + u) / 2;
      make("path", {
        d:
          "M" +
          x +
          " " +
          y +
          " C" +
          mid +
          " " +
          y +
          " " +
          mid +
          " " +
          v +
          " " +
          u +
          " " +
          v,
        stroke: [e.src, e.dst].includes(key) ? "#078166" : "#b2c4d9",
        "stroke-dasharray": e.inferred ? "5 5" : "none",
      });
    }
    for (const name of names) {
      const [x, y] = pos(name),
        g = make("g", { tabindex: 0, role: "button" });
      make(
        "rect",
        {
          x: x - 112,
          y: y - 23,
          rx: 9,
          width: 224,
          height: 46,
          stroke: key === name ? "#048168" : "#cfdeeb",
          fill: key === name ? "#def7ec" : "#f5f9fc",
        },
        g,
      );
      make("text", { x, y: y + 5, "text-anchor": "middle" }, g).textContent =
        name;
      g.onclick = () => draw(name);
      g.onkeydown = (e) => {
        if (e.key === "Enter") draw(name);
      };
    }
    details.replaceChildren();
    el("h3", details, key);
    const table = data.tables[key];
    for (const [k, v] of Object.entries(table.columns))
      row(
        details,
        k + (table.primary.includes(k) ? " · PK" : ""),
        v.type + (v.nullable ? "" : " · required"),
      );
    for (const edge of data.edges.filter((e) => e.src === key || e.dst === key))
      row(
        details,
        edge.inferred ? "Inferred · coverage checked" : "Foreign key",
        edge.src +
          " → " +
          edge.dst +
          " · " +
          edge.pairs.map((p) => p.join(" → ")).join(", "),
      );
  }
  draw(names[0]);
}
async function analytics() {
  const root = $("#analytics");
  root.replaceChildren();
  const r = await api("report"),
    s = r.summary;
  const cards = el("div", root, "", "grid");
  for (const [k, v] of Object.entries({
    "Practice score": s.score + " / " + s.ceiling,
    "Rubric matches": (s.accuracy * 100).toFixed(1) + "%",
    "Flagged fabrications": s.hallucinations,
    "Mean latency": Math.round(s.mean_ms) + " ms",
  }))
    el("strong", panel(cards, k), v);
  const p = panel(root, "Latency by turn");
  el(
    "p",
    p,
    r.mode +
      " · Provisional local evaluation. Review additional claims manually.",
    "hint",
  );
  const bars = el("div", p, "", "bars");
  for (const x of r.rows) {
    const bar = el("span", bars);
    bar.style.height = Math.max(2, (x.ms / s.max_ms) * 100) + "%";
    bar.title = "Turn " + x.no + " · " + x.ms + " ms";
  }
  row(
    p,
    "Handoff precision / recall",
    [s.precision, s.recall]
      .map((x) => (x === null ? "n/a" : (x * 100).toFixed(1) + "%"))
      .join(" / "),
  );
  row(p, "P50 / P95", s.p50_ms + " / " + s.p95_ms + " ms");
  row(p, "Concurrent matches", r.load.matched + " / " + r.load.requests);
  for (const [name, result] of Object.entries(r.cross))
    row(p, name, (result.accuracy * 100).toFixed(1) + "%");
  const failures = r.rows.filter(
    (x) => !["matched", "correct handoff"].includes(x.result),
  );
  row(
    p,
    "Cases to inspect",
    failures.map((x) => "#" + x.no + " " + x.result).join(", ") ||
      "None flagged",
  );
}
function sources() {
  const root = $("#sources");
  root.replaceChildren();
  for (const opt of db.options) {
    const p = panel(root, opt.textContent);
    el("p", p, questions[opt.value][0], "hint");
    el("button", p, "Open playground").onclick = () => {
      db.value = opt.value;
      reset();
      show(0);
    };
  }
}
function show(i) {
  page = i;
  $("h2").textContent = pages[i];
  $("#reset").hidden = i !== 0;
  document
    .querySelectorAll("nav button")
    .forEach((b, j) => b.classList.toggle("active", j === i));
  document.querySelectorAll("section").forEach((p, j) => (p.hidden = j !== i));
  if (i === 1)
    schema().catch(
      () => ($("#schema").textContent = "Local schema unavailable."),
    );
  if (i === 3)
    analytics().catch(
      () =>
        ($("#analytics").textContent =
          "Run the local evaluation to populate this view."),
    );
  if (i === 4) sources();
}
pages.forEach((name, i) => {
  const button = el("button", $("nav"));
  button.innerHTML =
    '<svg viewBox="0 0 24 24"><path d="' + icons[i] + '"/></svg>';
  const size = window.matchMedia("(max-width:700px)");
  const label = el("span", button);
  function resize() {
    label.textContent = size.matches
      ? ["Chat", "Schema", "Inspector", "Results", "Sources"][i]
      : name;
  }
  size.addEventListener("change", resize);
  resize();
  button.onclick = () => show(i);
});
db.onchange = () => {
  reset();
  show(page);
};
$("#reset").onclick = reset;
fetch("/health")
  .then(
    (r) =>
      ($("#health").textContent = r.ok ? "● API online" : "API unavailable"),
  )
  .catch(() => ($("#health").textContent = "Offline"));
reset();
show(0);
