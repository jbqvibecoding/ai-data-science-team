# Pardus d3.js Components — Copy-Paste-Ready Reference

> Workers and the synthesizer read this file when they need to render any of the five canonical Pardus visualizations. Every component is a pure function: `pardusXxx(container, config)`. No global state. No internal data fetching. Drop in, call once, done.
>
> All components target **d3.js v7**. Sankey additionally requires **d3-sankey** (inline that script alongside d3 in the host HTML).

---

## 0. Shared foundation

Every component reads from the same palette, fonts, and frame helpers. **Put §0.1, §0.2, §0.3 in the host HTML once — globally — before invoking any component.**

### 0.1 Required script tags (host HTML head)

```html
<script src="https://d3js.org/d3.v7.min.js"></script>
<script src="https://unpkg.com/d3-sankey@0.12.3/dist/d3-sankey.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
```

> **Pardus output contract reminder:** the *delivered* report has all of the above inlined (d3 source pasted into a `<script>`, fonts as base64). The CDN form above is for development only.

### 0.2 The Pardus palette and typography (canonical constants)

```js
// ============================================================
// Pardus design tokens — single source of truth
// ============================================================
const PARDUS = {
  // 4-tier risk palette (named tiers, not a continuous gradient)
  tiers: {
    safe:     { color: "#2E7D5B", label: "安全 / Safe" },
    watch:    { color: "#C9A227", label: "关注 / Watch" },
    elevated: { color: "#C7611B", label: "风险较高 / Elevated" },
    critical: { color: "#B0202B", label: "极度危险 / Critical" }
  },

  // Categorical palette — publication-style, not d3 default category10
  categorical: [
    "#2E5C8A", // deep blue
    "#C7611B", // burnt orange
    "#2E7D5B", // forest green
    "#8B3A62", // mulberry
    "#C9A227", // mustard
    "#5C8A2E", // olive
    "#4A4A8B", // slate purple
    "#8A4A2E"  // terracotta
  ],

  // Sequential — for heatmaps. Built from RdYlGn but quantized to 4 tiers.
  // Quantization is non-negotiable: continuous heatmaps are pretty but
  // make every cell ambiguous. Pardus heatmaps tell you which BUCKET
  // each cell belongs to, and the bucket is named in the legend.
  sequential4: ["#2E7D5B", "#C9A227", "#C7611B", "#B0202B"],

  // Threshold-line styling
  threshold: {
    color: "#B0202B",
    dasharray: "6 4",
    width: 1.5
  },

  // Typography
  font: {
    ui:  "'Inter', system-ui, -apple-system, sans-serif",
    num: "'JetBrains Mono', 'SF Mono', Menlo, monospace"
  },

  // Standard sizes
  type: {
    title:    { size: 18, weight: 600 },
    takeaway: { size: 13, weight: 400, style: "italic" },
    axis:     { size: 11, weight: 500 },
    label:    { size: 10, weight: 400 },
    source:   { size: 10, weight: 400, color: "#8A8A8A" }
  },

  // Default chart geometry
  geom: {
    width: 720,
    height: 420,
    margin: { top: 24, right: 32, bottom: 56, left: 64 },
    moneyChartScale: 1.5  // Exhibit A is rendered 1.5× larger
  }
};
```

### 0.3 The chart frame helper

Every Pardus chart is wrapped in the same DOM structure: title → takeaway → svg → source. Use this helper instead of hand-rolling the wrapper in each component.

```js
/**
 * Build the standard Pardus chart frame inside `container`.
 * Returns the inner <svg> selection ready for the component to draw into.
 *
 * @param {string|HTMLElement} container — selector or DOM node
 * @param {Object} cfg
 * @param {string} cfg.title       — chart title (required)
 * @param {string} cfg.takeaway    — one-line decision-grade takeaway (required)
 * @param {string} cfg.source      — source line (required)
 * @param {number} [cfg.width]     — defaults to PARDUS.geom.width
 * @param {number} [cfg.height]    — defaults to PARDUS.geom.height
 * @param {boolean}[cfg.moneyChart]— if true, scale up by PARDUS.geom.moneyChartScale
 */
function pardusFrame(container, cfg) {
  pardusInjectStyles();  // idempotent

  const root = (typeof container === "string")
    ? d3.select(container)
    : d3.select(container);

  const scale = cfg.moneyChart ? PARDUS.geom.moneyChartScale : 1;
  const w = (cfg.width  || PARDUS.geom.width)  * scale;
  const h = (cfg.height || PARDUS.geom.height) * scale;

  const wrap = root.append("div")
    .attr("class", "pardus-chart" + (cfg.moneyChart ? " pardus-exhibit-a" : ""));

  wrap.append("div").attr("class", "pardus-title").text(cfg.title);
  wrap.append("div").attr("class", "pardus-takeaway").text(cfg.takeaway);

  const svg = wrap.append("svg")
    .attr("viewBox", `0 0 ${w} ${h}`)
    .attr("width", w)
    .attr("height", h)
    .attr("preserveAspectRatio", "xMidYMid meet");

  wrap.append("div").attr("class", "pardus-source").text("Source: " + cfg.source);

  return { svg, width: w, height: h, wrap };
}

// One-shot CSS injection — safe to call from every component.
function pardusInjectStyles() {
  if (document.getElementById("pardus-styles")) return;
  const css = `
    .pardus-chart {
      font-family: ${PARDUS.font.ui};
      color: #1A1A1A;
      margin: 32px 0;
      max-width: 100%;
    }
    .pardus-exhibit-a {
      padding: 24px;
      border: 1px solid #E5E5E5;
      border-radius: 4px;
      background: #FAFAF7;
    }
    .pardus-title {
      font-size: ${PARDUS.type.title.size}px;
      font-weight: ${PARDUS.type.title.weight};
      letter-spacing: -0.01em;
      margin-bottom: 4px;
    }
    .pardus-takeaway {
      font-size: ${PARDUS.type.takeaway.size}px;
      font-style: italic;
      color: #4A4A4A;
      margin-bottom: 12px;
      max-width: 720px;
    }
    .pardus-source {
      font-size: ${PARDUS.type.source.size}px;
      color: ${PARDUS.type.source.color};
      margin-top: 8px;
    }
    .pardus-chart .axis text {
      font-family: ${PARDUS.font.num};
      font-size: ${PARDUS.type.axis.size}px;
      fill: #4A4A4A;
    }
    .pardus-chart .axis-label {
      font-family: ${PARDUS.font.ui};
      font-size: ${PARDUS.type.axis.size}px;
      font-weight: 500;
      fill: #1A1A1A;
    }
    .pardus-chart .axis path,
    .pardus-chart .axis line {
      stroke: #C8C8C8;
      shape-rendering: crispEdges;
    }
    .pardus-chart .threshold-label {
      font-family: ${PARDUS.font.ui};
      font-size: ${PARDUS.type.label.size}px;
      font-weight: 600;
      fill: ${PARDUS.threshold.color};
    }
    .pardus-chart .legend text {
      font-family: ${PARDUS.font.ui};
      font-size: ${PARDUS.type.label.size}px;
      fill: #1A1A1A;
    }
    .pardus-tooltip {
      position: absolute;
      pointer-events: none;
      background: #1A1A1A;
      color: #FFF;
      padding: 6px 10px;
      border-radius: 3px;
      font-family: ${PARDUS.font.ui};
      font-size: 11px;
      line-height: 1.4;
      opacity: 0;
      transition: opacity 120ms;
      z-index: 1000;
    }
    .pardus-tooltip .num { font-family: ${PARDUS.font.num}; }
    /* Ranked table */
    .pardus-table {
      width: 100%;
      border-collapse: collapse;
      font-family: ${PARDUS.font.ui};
      font-size: 13px;
    }
    .pardus-table th {
      text-align: left;
      font-weight: 600;
      border-bottom: 2px solid #1A1A1A;
      padding: 8px 12px;
    }
    .pardus-table td {
      padding: 8px 12px;
      border-bottom: 1px solid #EEE;
    }
    .pardus-table tbody tr:nth-child(even) { background: #FAFAF7; }
    .pardus-table td.num {
      font-family: ${PARDUS.font.num};
      text-align: right;
      font-variant-numeric: tabular-nums;
    }
    .pardus-table tr.total td {
      font-weight: 700;
      border-top: 2px solid #1A1A1A;
      border-bottom: none;
      background: #F0EFE8 !important;
    }
    .pardus-table .bar-cell {
      position: relative;
    }
    .pardus-table .bar-cell .bar-bg {
      position: absolute; left: 0; top: 0; bottom: 0;
      background: rgba(46, 92, 138, 0.12);
      z-index: 0;
    }
    .pardus-table .bar-cell .bar-val {
      position: relative;
      z-index: 1;
      font-family: ${PARDUS.font.num};
      font-variant-numeric: tabular-nums;
    }
    @media print {
      .pardus-chart { break-inside: avoid; }
      .pardus-tooltip { display: none; }
    }
  `;
  const style = document.createElement("style");
  style.id = "pardus-styles";
  style.textContent = css;
  document.head.appendChild(style);
}

// Single shared tooltip — components call show()/hide()/move().
const pardusTooltip = (() => {
  let el;
  return {
    el: () => el || (el = d3.select("body").append("div").attr("class", "pardus-tooltip").node()),
    show(html, evt) {
      const node = this.el();
      node.innerHTML = html;
      node.style.opacity = 1;
      this.move(evt);
    },
    move(evt) {
      const node = this.el();
      node.style.left = (evt.pageX + 12) + "px";
      node.style.top  = (evt.pageY + 12) + "px";
    },
    hide() { if (el) el.style.opacity = 0; }
  };
})();
```

---

## 1. `pardusHeatmap` — chapter 5

**Purpose.** Show a matrix (entity × time, entity × cohort, region × metric) where every cell is binned into one of 4 named tiers. The legend names the tiers; cells are not interpreted from a continuous gradient.

### Signature

```js
pardusHeatmap(container, {
  title, takeaway, source,
  data,            // array of {row, col, value}
  rowOrder,        // optional explicit row order; otherwise inferred
  colOrder,        // optional explicit col order; otherwise inferred
  thresholds,      // [t1, t2, t3] cutoffs for safe→watch→elevated→critical
  valueFormat,     // d3.format string, default ".0%"
  cellLabel,       // optional fn(d) → string shown inside cell
  rowLabel,        // optional fn(rowKey) → display string
  colLabel,        // optional fn(colKey) → display string
  moneyChart       // bool
});
```

### Implementation

```js
function pardusHeatmap(container, cfg) {
  const fmt = d3.format(cfg.valueFormat || ".0%");
  const { svg, width, height } = pardusFrame(container, cfg);

  // Infer rows/cols if not provided
  const rows = cfg.rowOrder || Array.from(new Set(cfg.data.map(d => d.row)));
  const cols = cfg.colOrder || Array.from(new Set(cfg.data.map(d => d.col)));

  // Margins (heatmap needs more on the right for the named legend)
  const m = { top: 16, right: 180, bottom: 48, left: 110 };
  const innerW = width  - m.left - m.right;
  const innerH = height - m.top  - m.bottom;

  const x = d3.scaleBand().domain(cols).range([0, innerW]).padding(0.04);
  const y = d3.scaleBand().domain(rows).range([0, innerH]).padding(0.04);

  // Tier the values
  const t = cfg.thresholds; // e.g. [0.4, 0.2, 0.1] meaning ≥.4 safe, ≥.2 watch, ≥.1 elevated, else critical
  const tierOf = v => {
    if (v >= t[0]) return "safe";
    if (v >= t[1]) return "watch";
    if (v >= t[2]) return "elevated";
    return "critical";
  };
  const colorOf = v => PARDUS.tiers[tierOf(v)].color;

  const g = svg.append("g").attr("transform", `translate(${m.left},${m.top})`);

  // ---------- Cells ----------
  const cells = g.selectAll("g.cell")
    .data(cfg.data)
    .join("g")
    .attr("class", "cell")
    .attr("transform", d => `translate(${x(d.col)},${y(d.row)})`);

  cells.append("rect")
    .attr("width",  x.bandwidth())
    .attr("height", y.bandwidth())
    .attr("fill", d => colorOf(d.value))
    .attr("stroke", "#FFF")
    .attr("stroke-width", 1)
    .on("mouseenter", (e, d) => {
      const rowL = cfg.rowLabel ? cfg.rowLabel(d.row) : d.row;
      const colL = cfg.colLabel ? cfg.colLabel(d.col) : d.col;
      pardusTooltip.show(
        `<strong>${rowL} · ${colL}</strong><br>` +
        `<span class="num">${fmt(d.value)}</span> · ${PARDUS.tiers[tierOf(d.value)].label}`,
        e
      );
    })
    .on("mousemove", e => pardusTooltip.move(e))
    .on("mouseleave", () => pardusTooltip.hide());

  // Optional in-cell labels
  if (cfg.cellLabel !== false) {
    cells.append("text")
      .attr("x", x.bandwidth() / 2)
      .attr("y", y.bandwidth() / 2)
      .attr("text-anchor", "middle")
      .attr("dominant-baseline", "central")
      .attr("font-family", PARDUS.font.num)
      .attr("font-size", 11)
      .attr("font-weight", 500)
      .attr("fill", d => tierOf(d.value) === "safe" ? "#FFF" : "#FFF")
      .text(d => cfg.cellLabel ? cfg.cellLabel(d) : fmt(d.value));
  }

  // ---------- Axes (no axis lines, just labels) ----------
  g.append("g")
    .attr("class", "axis")
    .attr("transform", `translate(0,${innerH})`)
    .call(d3.axisBottom(x).tickSize(0))
    .call(s => s.select(".domain").remove())
    .selectAll("text")
    .attr("dy", "1.4em")
    .text(d => cfg.colLabel ? cfg.colLabel(d) : d);

  g.append("g")
    .attr("class", "axis")
    .call(d3.axisLeft(y).tickSize(0))
    .call(s => s.select(".domain").remove())
    .selectAll("text")
    .attr("dx", "-0.5em")
    .text(d => cfg.rowLabel ? cfg.rowLabel(d) : d);

  // ---------- Named-tier legend (right side) ----------
  const legendG = svg.append("g")
    .attr("class", "legend")
    .attr("transform", `translate(${width - m.right + 24},${m.top + 8})`);

  const tierKeys = ["safe", "watch", "elevated", "critical"];
  const lh = 22;

  legendG.append("text")
    .attr("y", -6)
    .attr("font-weight", 600)
    .attr("font-size", 11)
    .text("Tier");

  legendG.selectAll("g.legend-item")
    .data(tierKeys)
    .join("g")
    .attr("class", "legend-item")
    .attr("transform", (_, i) => `translate(0,${i * lh + 8})`)
    .each(function(k) {
      const sel = d3.select(this);
      sel.append("rect")
        .attr("width", 16).attr("height", 16)
        .attr("fill", PARDUS.tiers[k].color);
      sel.append("text")
        .attr("x", 22).attr("y", 12)
        .text(PARDUS.tiers[k].label);
    });
}
```

### Usage

```js
pardusHeatmap("#chapter5", {
  title: "净资产热力图 / Net Equity Heatmap",
  takeaway: "2023–24 年购入的所有六城样本都已落入红色区间；早年队列仍稳。",
  source: "Centaline 6-city + Pardus T_RE_03",
  data: [
    { row: "北京", col: "2019", value: 0.58 },
    { row: "北京", col: "2020", value: 0.45 },
    // ... full matrix
  ],
  rowOrder: ["北京","上海","广州","深圳","天津","成都"],
  colOrder: ["2019","2020","2021","2022","2023","2024"],
  thresholds: [0.40, 0.20, 0.10],   // safe ≥40%, watch ≥20%, elevated ≥10%
  valueFormat: ".0%"
});
```

---

## 2. `pardusThresholdCurve` — chapter 6 (usually Exhibit A)

**Purpose.** Show a single non-linear curve where the slope visibly inflects at a critical value. The threshold is a dashed red vertical line with an inline label. Each data point is colored by tier so the eye sees the transition.

### Signature

```js
pardusThresholdCurve(container, {
  title, takeaway, source,
  data,             // [{x, y}, …] sorted by x
  threshold,        // numeric x-value where the critical line is drawn
  thresholdLabel,   // text shown next to the threshold line
  tierFn,           // optional fn(d) → "safe"|"watch"|"elevated"|"critical"
  xLabel, yLabel,
  xFormat, yFormat, // d3.format strings
  moneyChart        // typically true — this is the report's hero
});
```

### Implementation

```js
function pardusThresholdCurve(container, cfg) {
  const xFmt = d3.format(cfg.xFormat || "+.0%");
  const yFmt = d3.format(cfg.yFormat || ".0%");
  const { svg, width, height } = pardusFrame(container, {
    ...cfg, moneyChart: cfg.moneyChart !== false
  });

  const m = { top: 24, right: 48, bottom: 56, left: 64 };
  const innerW = width  - m.left - m.right;
  const innerH = height - m.top  - m.bottom;

  const data = cfg.data.slice().sort((a, b) => a.x - b.x);

  const x = d3.scaleLinear()
    .domain(d3.extent(data, d => d.x)).nice()
    .range([0, innerW]);

  const y = d3.scaleLinear()
    .domain([0, d3.max(data, d => d.y) * 1.1]).nice()
    .range([innerH, 0]);

  // Default tier fn: bins relative to maximum
  const yMax = d3.max(data, d => d.y);
  const defaultTier = d => {
    const r = d.y / yMax;
    if (r < 0.1) return "safe";
    if (r < 0.3) return "watch";
    if (r < 0.6) return "elevated";
    return "critical";
  };
  const tierFn = cfg.tierFn || defaultTier;

  const g = svg.append("g").attr("transform", `translate(${m.left},${m.top})`);

  // ---------- Axes ----------
  g.append("g").attr("class", "axis")
    .attr("transform", `translate(0,${innerH})`)
    .call(d3.axisBottom(x).ticks(7).tickFormat(xFmt));

  g.append("g").attr("class", "axis")
    .call(d3.axisLeft(y).ticks(6).tickFormat(yFmt));

  // Axis labels
  g.append("text").attr("class", "axis-label")
    .attr("x", innerW / 2).attr("y", innerH + 40)
    .attr("text-anchor", "middle").text(cfg.xLabel);

  g.append("text").attr("class", "axis-label")
    .attr("transform", "rotate(-90)")
    .attr("x", -innerH / 2).attr("y", -48)
    .attr("text-anchor", "middle").text(cfg.yLabel);

  // ---------- The curve ----------
  const line = d3.line()
    .curve(d3.curveMonotoneX)
    .x(d => x(d.x))
    .y(d => y(d.y));

  g.append("path")
    .datum(data)
    .attr("fill", "none")
    .attr("stroke", "#2E5C8A")
    .attr("stroke-width", 2)
    .attr("d", line);

  // ---------- Tier-colored points ----------
  g.selectAll("circle.point")
    .data(data)
    .join("circle")
    .attr("class", "point")
    .attr("cx", d => x(d.x))
    .attr("cy", d => y(d.y))
    .attr("r", 6)
    .attr("fill", d => PARDUS.tiers[tierFn(d)].color)
    .attr("stroke", "#FFF").attr("stroke-width", 1.5)
    .on("mouseenter", (e, d) => {
      pardusTooltip.show(
        `<span class="num">${xFmt(d.x)} → ${yFmt(d.y)}</span><br>` +
        PARDUS.tiers[tierFn(d)].label,
        e
      );
    })
    .on("mousemove", e => pardusTooltip.move(e))
    .on("mouseleave", () => pardusTooltip.hide());

  // ---------- Threshold line ----------
  if (cfg.threshold !== undefined) {
    const tx = x(cfg.threshold);
    g.append("line")
      .attr("x1", tx).attr("x2", tx)
      .attr("y1", 0).attr("y2", innerH)
      .attr("stroke", PARDUS.threshold.color)
      .attr("stroke-width", PARDUS.threshold.width)
      .attr("stroke-dasharray", PARDUS.threshold.dasharray);

    g.append("text")
      .attr("class", "threshold-label")
      .attr("x", tx + 6).attr("y", 14)
      .text(cfg.thresholdLabel || `Threshold: ${xFmt(cfg.threshold)}`);
  }
}
```

### Usage

```js
pardusThresholdCurve("#chapter6", {
  title: "非线性阈值效应：2026 年房价 vs. 负资产比例",
  takeaway: "10% 跌幅是关键拐点。低于此线影响有限，越线则负资产比例陡升。",
  source: "Goldman Sachs + Pardus T_RE_04",
  data: [
    { x:  0.02, y: 0.005 },
    { x:  0.00, y: 0.012 },
    { x: -0.05, y: 0.028 },
    { x: -0.10, y: 0.085 },
    { x: -0.15, y: 0.185 },
    { x: -0.20, y: 0.320 }
  ],
  threshold: -0.10,
  thresholdLabel: "10% 跌幅阈值 / 10% threshold",
  xLabel: "2026 房价变化",
  yLabel: "负资产比例",
  xFormat: "+.0%",
  yFormat: ".1%",
  moneyChart: true
});
```

---

## 3. `pardusSankey` — chapter 8

**Purpose.** Show how an input shock propagates through intermediate states to a final outcome. Node colors encode tier; edge widths encode flow; the rightmost column is the outcome.

> **Dependency:** requires `d3-sankey` to be loaded.

### Signature

```js
pardusSankey(container, {
  title, takeaway, source,
  nodes,         // [{ id, label, tier? }]
  links,         // [{ source, target, value }]   ids reference node.id
  nodeWidth,     // default 16
  nodePadding,   // default 14
  moneyChart
});
```

### Implementation

```js
function pardusSankey(container, cfg) {
  const { svg, width, height } = pardusFrame(container, cfg);
  const m = { top: 16, right: 140, bottom: 16, left: 16 };
  const innerW = width  - m.left - m.right;
  const innerH = height - m.top  - m.bottom;

  // d3-sankey wants id-indexed nodes — rebuild lookup
  const nodeById = new Map(cfg.nodes.map((n, i) => [n.id, { ...n, index: i }]));
  const nodes = Array.from(nodeById.values());
  const links = cfg.links.map(l => ({
    source: nodeById.get(l.source).index,
    target: nodeById.get(l.target).index,
    value: l.value
  }));

  const sankey = d3.sankey()
    .nodeWidth(cfg.nodeWidth || 16)
    .nodePadding(cfg.nodePadding || 14)
    .extent([[m.left, m.top], [m.left + innerW, m.top + innerH]]);

  const layout = sankey({ nodes, links });

  const colorOf = n => n.tier ? PARDUS.tiers[n.tier].color : PARDUS.categorical[0];

  // ---------- Links (drawn first so nodes overlay) ----------
  svg.append("g")
    .attr("fill", "none")
    .selectAll("path")
    .data(layout.links)
    .join("path")
    .attr("d", d3.sankeyLinkHorizontal())
    .attr("stroke", d => colorOf(d.source))
    .attr("stroke-opacity", 0.35)
    .attr("stroke-width", d => Math.max(1, d.width))
    .on("mouseenter", function(e, d) {
      d3.select(this).attr("stroke-opacity", 0.6);
      pardusTooltip.show(
        `${d.source.label} → ${d.target.label}<br>` +
        `<span class="num">${d3.format(",.0f")(d.value)}</span>`,
        e
      );
    })
    .on("mousemove", e => pardusTooltip.move(e))
    .on("mouseleave", function() {
      d3.select(this).attr("stroke-opacity", 0.35);
      pardusTooltip.hide();
    });

  // ---------- Nodes ----------
  const nodeG = svg.append("g")
    .selectAll("g")
    .data(layout.nodes)
    .join("g")
    .attr("transform", d => `translate(${d.x0},${d.y0})`);

  nodeG.append("rect")
    .attr("width", d => d.x1 - d.x0)
    .attr("height", d => d.y1 - d.y0)
    .attr("fill", colorOf)
    .attr("stroke", "#1A1A1A")
    .attr("stroke-width", 0.5);

  // Node labels — to the right of the node, except on the last column
  // where we put them to the left so they don't fall off the canvas.
  const lastX = d3.max(layout.nodes, n => n.x0);
  nodeG.append("text")
    .attr("font-family", PARDUS.font.ui)
    .attr("font-size", 12)
    .attr("font-weight", 500)
    .attr("fill", "#1A1A1A")
    .attr("y", d => (d.y1 - d.y0) / 2)
    .attr("dominant-baseline", "central")
    .each(function(d) {
      const sel = d3.select(this);
      if (d.x0 === lastX) {
        sel.attr("x", d => (d.x1 - d.x0) + 6).attr("text-anchor", "start");
      } else {
        sel.attr("x", -6).attr("text-anchor", "end");
      }
      sel.text(d.label);
    });
}
```

### Usage

```js
pardusSankey("#chapter8", {
  title: "风险传导路径 / Risk Transmission Path",
  takeaway: "10% 以上跌幅的样本几乎全数沉淀到高风险终态。",
  source: "Pardus T_RE_TRANSMIT",
  nodes: [
    { id: "drop_lt5",  label: "跌幅 <5%",  tier: "safe" },
    { id: "drop_5_10", label: "跌幅 5–10%",tier: "watch" },
    { id: "drop_gt10", label: "跌幅 >10%", tier: "critical" },
    { id: "low",   label: "低风险", tier: "safe" },
    { id: "mid",   label: "中风险", tier: "watch" },
    { id: "high",  label: "高风险", tier: "critical" },
    { id: "ne_lt3",  label: "负资产 <3%",   tier: "safe" },
    { id: "ne_3_10", label: "负资产 3–10%", tier: "elevated" },
    { id: "ne_gt10", label: "负资产 >10%",  tier: "critical" }
  ],
  links: [
    { source: "drop_lt5",  target: "low",  value: 60 },
    { source: "drop_5_10", target: "mid",  value: 25 },
    { source: "drop_gt10", target: "high", value: 15 },
    { source: "low",  target: "ne_lt3",  value: 60 },
    { source: "mid",  target: "ne_3_10", value: 25 },
    { source: "high", target: "ne_gt10", value: 15 }
  ]
});
```

---

## 4. `pardusBubbleScatter` — chapter 9

**Purpose.** Multi-dimensional risk map. Five dimensions: x = exposure, y = severity, bubble size = scale, fill color = a 5th variable, label = entity name. Median lines split the canvas into the four quadrants that chapter 10 names.

### Signature

```js
pardusBubbleScatter(container, {
  title, takeaway, source,
  data,            // [{ name, x, y, size, color }]
  xLabel, yLabel,
  sizeLabel,       // for legend
  colorLabel,      // for legend
  xFormat, yFormat,
  colorScale,      // optional fn(value) → color; default sequential4 quantized
  drawQuadrants,   // bool, default true
  moneyChart
});
```

### Implementation

```js
function pardusBubbleScatter(container, cfg) {
  const xFmt = d3.format(cfg.xFormat || ".1f");
  const yFmt = d3.format(cfg.yFormat || ".0%");
  const { svg, width, height } = pardusFrame(container, cfg);

  const m = { top: 24, right: 160, bottom: 56, left: 64 };
  const innerW = width  - m.left - m.right;
  const innerH = height - m.top  - m.bottom;

  const x = d3.scaleLinear().domain(d3.extent(cfg.data, d => d.x)).nice().range([0, innerW]);
  const y = d3.scaleLinear().domain(d3.extent(cfg.data, d => d.y)).nice().range([innerH, 0]);
  const r = d3.scaleSqrt().domain([0, d3.max(cfg.data, d => d.size)]).range([4, 38]);

  const colorDomain = d3.extent(cfg.data, d => d.color);
  const colorScale = cfg.colorScale || (v => {
    const t = (v - colorDomain[0]) / (colorDomain[1] - colorDomain[0]);
    if (t < 0.25) return PARDUS.sequential4[0];
    if (t < 0.50) return PARDUS.sequential4[1];
    if (t < 0.75) return PARDUS.sequential4[2];
    return PARDUS.sequential4[3];
  });

  const g = svg.append("g").attr("transform", `translate(${m.left},${m.top})`);

  // ---------- Axes ----------
  g.append("g").attr("class", "axis")
    .attr("transform", `translate(0,${innerH})`)
    .call(d3.axisBottom(x).ticks(6).tickFormat(xFmt));
  g.append("g").attr("class", "axis")
    .call(d3.axisLeft(y).ticks(6).tickFormat(yFmt));

  g.append("text").attr("class", "axis-label")
    .attr("x", innerW / 2).attr("y", innerH + 40)
    .attr("text-anchor", "middle").text(cfg.xLabel);
  g.append("text").attr("class", "axis-label")
    .attr("transform", "rotate(-90)")
    .attr("x", -innerH / 2).attr("y", -48)
    .attr("text-anchor", "middle").text(cfg.yLabel);

  // ---------- Quadrant lines ----------
  if (cfg.drawQuadrants !== false) {
    const xMed = d3.median(cfg.data, d => d.x);
    const yMed = d3.median(cfg.data, d => d.y);
    g.append("line")
      .attr("x1", x(xMed)).attr("x2", x(xMed))
      .attr("y1", 0).attr("y2", innerH)
      .attr("stroke", "#C8C8C8").attr("stroke-dasharray", "3 3");
    g.append("line")
      .attr("x1", 0).attr("x2", innerW)
      .attr("y1", y(yMed)).attr("y2", y(yMed))
      .attr("stroke", "#C8C8C8").attr("stroke-dasharray", "3 3");
  }

  // ---------- Bubbles ----------
  const bubbles = g.selectAll("g.bubble")
    .data(cfg.data)
    .join("g")
    .attr("class", "bubble")
    .attr("transform", d => `translate(${x(d.x)},${y(d.y)})`);

  bubbles.append("circle")
    .attr("r", d => r(d.size))
    .attr("fill", d => colorScale(d.color))
    .attr("fill-opacity", 0.75)
    .attr("stroke", "#1A1A1A")
    .attr("stroke-width", 0.8)
    .on("mouseenter", (e, d) => {
      pardusTooltip.show(
        `<strong>${d.name}</strong><br>` +
        `${cfg.xLabel}: <span class="num">${xFmt(d.x)}</span><br>` +
        `${cfg.yLabel}: <span class="num">${yFmt(d.y)}</span><br>` +
        `${cfg.sizeLabel || "Size"}: <span class="num">${d3.format(",.0f")(d.size)}</span><br>` +
        `${cfg.colorLabel || "Color"}: <span class="num">${d.color}</span>`,
        e
      );
    })
    .on("mousemove", e => pardusTooltip.move(e))
    .on("mouseleave", () => pardusTooltip.hide());

  bubbles.append("text")
    .attr("text-anchor", "middle")
    .attr("dy", "0.35em")
    .attr("font-family", PARDUS.font.ui)
    .attr("font-size", 11)
    .attr("font-weight", 600)
    .attr("fill", "#FFF")
    .attr("pointer-events", "none")
    .text(d => d.name);

  // ---------- Size + color legend ----------
  const lg = svg.append("g")
    .attr("class", "legend")
    .attr("transform", `translate(${width - m.right + 24},${m.top + 8})`);

  // Size legend
  lg.append("text").attr("font-weight", 600).attr("font-size", 11).text(cfg.sizeLabel || "Scale");
  const sizeBins = [d3.min(cfg.data, d => d.size), d3.median(cfg.data, d => d.size), d3.max(cfg.data, d => d.size)];
  let sy = 22;
  sizeBins.forEach(s => {
    const rad = r(s);
    lg.append("circle").attr("cx", 16).attr("cy", sy + rad).attr("r", rad)
      .attr("fill", "none").attr("stroke", "#1A1A1A").attr("stroke-width", 0.8);
    lg.append("text").attr("x", 40).attr("y", sy + rad + 4)
      .attr("font-family", PARDUS.font.num).attr("font-size", 10)
      .text(d3.format(".2s")(s));
    sy += rad * 2 + 6;
  });

  // Color legend
  lg.append("text").attr("y", sy + 14).attr("font-weight", 600).attr("font-size", 11).text(cfg.colorLabel || "Color");
  PARDUS.sequential4.forEach((c, i) => {
    lg.append("rect")
      .attr("x", 0).attr("y", sy + 22 + i * 18)
      .attr("width", 14).attr("height", 14).attr("fill", c);
    const lo = colorDomain[0] + (colorDomain[1] - colorDomain[0]) * (i / 4);
    const hi = colorDomain[0] + (colorDomain[1] - colorDomain[0]) * ((i + 1) / 4);
    lg.append("text").attr("x", 20).attr("y", sy + 22 + i * 18 + 11)
      .attr("font-family", PARDUS.font.num).attr("font-size", 10)
      .text(`${d3.format(".2s")(lo)}–${d3.format(".2s")(hi)}`);
  });
}
```

### Usage

```js
pardusBubbleScatter("#chapter9", {
  title: "城市风险评估散点图",
  takeaway: "深圳与北京同时落在高房价收入比 + 大跌幅象限，体量最大、风险最显。",
  source: "NBS + Centaline + Pardus T_RE_RISK",
  data: [
    { name: "北京",  x: 17.5, y: 0.28, size: 21800000, color: 92500 },
    { name: "上海",  x: 17.0, y: 0.25, size: 24800000, color: 93100 },
    { name: "广州",  x: 14.2, y: 0.22, size: 19000000, color: 83400 },
    { name: "深圳",  x: 16.8, y: 0.35, size: 18000000, color: 81100 },
    { name: "天津",  x: 10.5, y: 0.48, size: 13600000, color: 57700 },
    { name: "成都",  x:  9.8, y: 0.12, size: 21500000, color: 57000 }
  ],
  xLabel: "房价收入比",
  yLabel: "峰值跌幅",
  sizeLabel: "人口",
  colorLabel: "人均可支配收入",
  xFormat: ".1f",
  yFormat: ".0%"
});
```

---

## 5. `pardusRankedTable` — chapter 11

**Purpose.** A composite-score ranking with risk + defensive factors and an in-cell data bar so the eye reads magnitude before reading numbers. The last row is bold as totals/averages. Numeric columns are right-aligned tabular monospace.

### Signature

```js
pardusRankedTable(container, {
  title, takeaway, source,
  columns,         // [{ key, label, type: "text"|"num"|"bar"|"tier", format?, tierFn? }]
  rows,            // array of plain objects keyed by column.key
  totalRow         // optional plain object — if provided, rendered bold at bottom
});
```

`type: "bar"` columns render an in-row data bar behind the numeric value, scaled to that column's max. `type: "tier"` columns render the tier color as a left border + the tier label.

### Implementation

```js
function pardusRankedTable(container, cfg) {
  pardusInjectStyles();

  const root = (typeof container === "string")
    ? d3.select(container)
    : d3.select(container);

  const wrap = root.append("div").attr("class", "pardus-chart");
  wrap.append("div").attr("class", "pardus-title").text(cfg.title);
  wrap.append("div").attr("class", "pardus-takeaway").text(cfg.takeaway);

  const table = wrap.append("table").attr("class", "pardus-table");

  // ---------- Header ----------
  table.append("thead").append("tr")
    .selectAll("th")
    .data(cfg.columns)
    .join("th")
    .style("text-align", c => (c.type === "num" || c.type === "bar") ? "right" : "left")
    .text(c => c.label);

  // Per-column max for bar scaling
  const barMax = {};
  cfg.columns.filter(c => c.type === "bar").forEach(c => {
    barMax[c.key] = d3.max(cfg.rows, r => +r[c.key]);
  });

  // ---------- Body ----------
  const tbody = table.append("tbody");
  cfg.rows.forEach(row => {
    const tr = tbody.append("tr");
    cfg.columns.forEach(col => {
      const v = row[col.key];
      const td = tr.append("td");

      if (col.type === "num") {
        td.attr("class", "num")
          .text(col.format ? d3.format(col.format)(v) : v);
      } else if (col.type === "bar") {
        const pct = (+v / barMax[col.key]) * 100;
        td.attr("class", "num bar-cell").style("min-width", "120px");
        td.append("div").attr("class", "bar-bg").style("width", pct + "%");
        td.append("span").attr("class", "bar-val")
          .text(col.format ? d3.format(col.format)(v) : v);
      } else if (col.type === "tier") {
        const tier = col.tierFn ? col.tierFn(row) : v;
        const t = PARDUS.tiers[tier];
        td.style("border-left", `4px solid ${t.color}`)
          .style("padding-left", "10px")
          .text(t.label);
      } else {
        td.text(v);
      }
    });
  });

  // ---------- Total row ----------
  if (cfg.totalRow) {
    const tr = tbody.append("tr").attr("class", "total");
    cfg.columns.forEach(col => {
      const v = cfg.totalRow[col.key];
      const td = tr.append("td");
      if (col.type === "num" || col.type === "bar") {
        td.attr("class", "num").text(col.format ? d3.format(col.format)(v) : (v ?? ""));
      } else {
        td.text(v ?? "");
      }
    });
  }

  wrap.append("div").attr("class", "pardus-source").text("Source: " + cfg.source);
}
```

### Usage

```js
pardusRankedTable("#chapter11", {
  title: "综合风险排序",
  takeaway: "天津以最大跌幅 + 人口流出双因子领跑风险榜；成都殿后。",
  source: "Pardus composite T_RE_COMPOSITE",
  columns: [
    { key: "rank",    label: "#",         type: "text" },
    { key: "city",    label: "城市",       type: "text" },
    { key: "tier",    label: "风险等级",   type: "tier" },
    { key: "score",   label: "复合分数",   type: "bar", format: ".2f" },
    { key: "drop",    label: "峰值跌幅",   type: "num", format: ".0%" },
    { key: "pi",      label: "房价收入比", type: "num", format: ".1f" },
    { key: "main_risk", label: "主要风险",  type: "text" },
    { key: "defense",   label: "防御因素",  type: "text" }
  ],
  rows: [
    { rank: 1, city: "天津", tier: "critical", score: 0.92, drop: 0.48, pi: 10.5,
      main_risk: "最大跌幅 + 人口流出", defense: "可负担性较好" },
    { rank: 2, city: "深圳", tier: "elevated", score: 0.78, drop: 0.35, pi: 16.8,
      main_risk: "高房价收入比 + 大跌幅", defense: "人口流入、产业活力" },
    { rank: 3, city: "北京", tier: "elevated", score: 0.74, drop: 0.28, pi: 17.5,
      main_risk: "最高房价收入比", defense: "首都地位、经济实力" },
    { rank: 4, city: "广州", tier: "watch",    score: 0.55, drop: 0.22, pi: 14.2,
      main_risk: "房价收入比仍高", defense: "经济多元化" },
    { rank: 5, city: "上海", tier: "watch",    score: 0.52, drop: 0.25, pi: 17.0,
      main_risk: "高房价收入比", defense: "金融中心地位" },
    { rank: 6, city: "成都", tier: "safe",     score: 0.21, drop: 0.12, pi:  9.8,
      main_risk: "—", defense: "价格稳定、人口流入" }
  ],
  totalRow: {
    rank: "", city: "六城均值", tier: "",
    score: 0.62, drop: 0.28, pi: 14.3,
    main_risk: "", defense: ""
  }
});
```

---

## 6. Putting it all together

A worker that owns `T_RE_06_threshold` and `T_RE_RISK` produces a `result.json` with d3-ready data. The synthesizer concatenates the rendered HTML and ends up with something like:

```html
<body>
  <!-- ... chapters 1–4 ... -->

  <section id="chapter5"></section>
  <script>pardusHeatmap("#chapter5", { /* ... */ });</script>

  <section id="chapter6"></section>
  <script>pardusThresholdCurve("#chapter6", { /* ... money chart ... */ });</script>

  <!-- ... chapter 7 ... -->

  <section id="chapter8"></section>
  <script>pardusSankey("#chapter8", { /* ... */ });</script>

  <section id="chapter9"></section>
  <script>pardusBubbleScatter("#chapter9", { /* ... */ });</script>

  <!-- ... chapter 10 ... -->

  <section id="chapter11"></section>
  <script>pardusRankedTable("#chapter11", { /* ... */ });</script>

  <!-- ... chapters 12–14 ... -->
</body>
```

---

## 7. Self-check before shipping

Every chart must pass:

- [ ] Title present and ≤80 characters
- [ ] Takeaway present, ≤120 characters, declarative (not hedging)
- [ ] Axis labels present **with units** when applicable
- [ ] Source line present and traceable to the dataset / report
- [ ] Tier-named legend (if heatmap or quadrant), not raw gradient
- [ ] Threshold lines dashed red with inline label (if applicable)
- [ ] No d3 default category10 colors anywhere
- [ ] Inter for UI text, JetBrains Mono for every number
- [ ] Tooltip works on hover (mouse-move tested)
- [ ] Renders correctly inside `@media print` (no clipped tooltips, no broken sankey)
- [ ] If this is **Exhibit A**, `moneyChart: true` is set and the chart is visibly enlarged

If the chart fails any item, fix it. If it can't be fixed, downgrade to a `pardusRankedTable`. A clean table beats a confused chart — every time.
