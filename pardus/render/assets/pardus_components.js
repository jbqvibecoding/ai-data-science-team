// ============================================================
// Pardus d3 components — extracted from references/d3_components.md
// (design tokens and the five canonical components verbatim, plus
// three light companions and the report bootstrap).
// Requires d3 v7 + d3-sankey, already inlined by the renderer.
// ============================================================

const PARDUS = {
  tiers: {
    safe:     { color: "#2E7D5B", label: "Safe" },
    watch:    { color: "#C9A227", label: "Watch" },
    elevated: { color: "#C7611B", label: "Elevated" },
    critical: { color: "#B0202B", label: "Critical" }
  },
  categorical: [
    "#2E5C8A", "#C7611B", "#2E7D5B", "#8B3A62",
    "#C9A227", "#5C8A2E", "#4A4A8B", "#8A4A2E"
  ],
  sequential4: ["#2E7D5B", "#C9A227", "#C7611B", "#B0202B"],
  threshold: { color: "#B0202B", dasharray: "6 4", width: 1.5 },
  font: {
    ui:  "'Inter', system-ui, -apple-system, sans-serif",
    num: "'JetBrains Mono', 'SF Mono', Menlo, monospace"
  },
  type: {
    title:    { size: 18, weight: 600 },
    takeaway: { size: 13, weight: 400, style: "italic" },
    axis:     { size: 11, weight: 500 },
    label:    { size: 10, weight: 400 },
    source:   { size: 10, weight: 400, color: "#8A8A8A" }
  },
  geom: {
    width: 720, height: 420,
    margin: { top: 24, right: 32, bottom: 56, left: 64 },
    moneyChartScale: 1.5
  }
};

function pardusTierLabel(key, cfg) {
  if (cfg && cfg.tierNames && cfg.tierNames[key]) return cfg.tierNames[key];
  return PARDUS.tiers[key].label;
}

function pardusFrame(container, cfg) {
  const root = (typeof container === "string") ? d3.select(container) : d3.select(container);
  const scale = cfg.moneyChart ? PARDUS.geom.moneyChartScale : 1;
  const w = (cfg.width  || PARDUS.geom.width)  * scale;
  const h = (cfg.height || PARDUS.geom.height) * scale;
  const wrap = root.append("div")
    .attr("class", "pardus-chart" + (cfg.moneyChart ? " pardus-exhibit-a" : ""));
  if (cfg.moneyChart && cfg.exhibitLabel) {
    wrap.append("div").attr("class", "pardus-exhibit-badge").text(cfg.exhibitLabel);
  }
  wrap.append("div").attr("class", "pardus-title").text(cfg.title);
  wrap.append("div").attr("class", "pardus-takeaway").text(cfg.takeaway);
  const svg = wrap.append("svg")
    .attr("viewBox", `0 0 ${w} ${h}`)
    .attr("preserveAspectRatio", "xMidYMid meet");
  wrap.append("div").attr("class", "pardus-source").text("Source: " + cfg.source);
  return { svg, width: w, height: h, wrap };
}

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

// ---------------------------------------------------------- 1. Heatmap
function pardusHeatmap(container, cfg) {
  const fmt = d3.format(cfg.valueFormat || ".0%");
  const { svg, width, height } = pardusFrame(container, cfg);
  const data = cfg.data || cfg.matrix;
  const rows = cfg.rowOrder || Array.from(new Set(data.map(d => d.row)));
  const cols = cfg.colOrder || Array.from(new Set(data.map(d => d.col)));
  const m = { top: 16, right: 170, bottom: 48, left: 120 };
  const innerW = width  - m.left - m.right;
  const innerH = height - m.top  - m.bottom;
  const x = d3.scaleBand().domain(cols).range([0, innerW]).padding(0.04);
  const y = d3.scaleBand().domain(rows).range([0, innerH]).padding(0.04);
  const t = cfg.thresholds;
  const val = v => cfg.absTier ? Math.abs(v) : v;
  const tierOf = v => {
    const u = val(v);
    if (cfg.higherIsWorse) {
      if (u >= t[0]) return "critical";
      if (u >= t[1]) return "elevated";
      if (u >= t[2]) return "watch";
      return "safe";
    }
    if (u >= t[0]) return "safe";
    if (u >= t[1]) return "watch";
    if (u >= t[2]) return "elevated";
    return "critical";
  };
  const colorOf = v => PARDUS.tiers[tierOf(v)].color;
  const g = svg.append("g").attr("transform", `translate(${m.left},${m.top})`);
  const cells = g.selectAll("g.cell").data(data).join("g")
    .attr("class", "cell")
    .attr("transform", d => `translate(${x(d.col)},${y(d.row)})`);
  cells.append("rect")
    .attr("width",  x.bandwidth()).attr("height", y.bandwidth())
    .attr("fill", d => colorOf(d.value))
    .attr("stroke", "#FFF").attr("stroke-width", 1)
    .on("mouseenter", (e, d) => {
      pardusTooltip.show(
        `<strong>${d.row} · ${d.col}</strong><br>` +
        `<span class="num">${fmt(d.value)}</span> · ${pardusTierLabel(tierOf(d.value), cfg)}` +
        (d.n ? ` · n=${d3.format(",")(d.n)}` : ""), e);
    })
    .on("mousemove", e => pardusTooltip.move(e))
    .on("mouseleave", () => pardusTooltip.hide());
  if (x.bandwidth() > 34) {
    cells.append("text")
      .attr("x", x.bandwidth() / 2).attr("y", y.bandwidth() / 2)
      .attr("text-anchor", "middle").attr("dominant-baseline", "central")
      .attr("font-family", PARDUS.font.num).attr("font-size", 10)
      .attr("font-weight", 500).attr("fill", "#FFF")
      .text(d => fmt(d.value));
  }
  g.append("g").attr("class", "axis")
    .attr("transform", `translate(0,${innerH})`)
    .call(d3.axisBottom(x).tickSize(0))
    .call(s => s.select(".domain").remove())
    .selectAll("text").attr("dy", "1.4em");
  g.append("g").attr("class", "axis")
    .call(d3.axisLeft(y).tickSize(0))
    .call(s => s.select(".domain").remove())
    .selectAll("text").attr("dx", "-0.5em");
  if (cfg.xLabel) g.append("text").attr("class", "axis-label")
    .attr("x", innerW / 2).attr("y", innerH + 40)
    .attr("text-anchor", "middle").text(cfg.xLabel);
  const legendG = svg.append("g").attr("class", "legend")
    .attr("transform", `translate(${width - m.right + 20},${m.top + 8})`);
  legendG.append("text").attr("y", -6).attr("font-weight", 600)
    .attr("font-size", 11).text("Tier");
  ["safe", "watch", "elevated", "critical"].forEach((k, i) => {
    const item = legendG.append("g").attr("transform", `translate(0,${i * 22 + 8})`);
    item.append("rect").attr("width", 16).attr("height", 16)
      .attr("fill", PARDUS.tiers[k].color);
    item.append("text").attr("x", 22).attr("y", 12).text(pardusTierLabel(k, cfg));
  });
}

// ---------------------------------------------------------- 2. Threshold curve
function pardusThresholdCurve(container, cfg) {
  const xFmt = d3.format(cfg.xFormat || "+.0%");
  const yFmt = d3.format(cfg.yFormat || ".0%");
  const { svg, width, height } = pardusFrame(container, {
    ...cfg, moneyChart: cfg.moneyChart !== false && cfg.moneyChart !== undefined
  });
  const m = { top: 24, right: 48, bottom: 56, left: 64 };
  const innerW = width  - m.left - m.right;
  const innerH = height - m.top  - m.bottom;
  const data = (cfg.data || cfg.points).slice().sort((a, b) => a.x - b.x);
  const x = d3.scaleLinear().domain(d3.extent(data, d => d.x)).nice().range([0, innerW]);
  const y = d3.scaleLinear().domain([0, d3.max(data, d => d.y) * 1.1]).nice().range([innerH, 0]);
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
  g.append("g").attr("class", "axis")
    .attr("transform", `translate(0,${innerH})`)
    .call(d3.axisBottom(x).ticks(7).tickFormat(xFmt));
  g.append("g").attr("class", "axis")
    .call(d3.axisLeft(y).ticks(6).tickFormat(yFmt));
  g.append("text").attr("class", "axis-label")
    .attr("x", innerW / 2).attr("y", innerH + 40)
    .attr("text-anchor", "middle").text(cfg.xLabel);
  g.append("text").attr("class", "axis-label")
    .attr("transform", "rotate(-90)")
    .attr("x", -innerH / 2).attr("y", -48)
    .attr("text-anchor", "middle").text(cfg.yLabel);
  const line = d3.line().curve(d3.curveMonotoneX).x(d => x(d.x)).y(d => y(d.y));
  g.append("path").datum(data)
    .attr("fill", "none").attr("stroke", "#2E5C8A")
    .attr("stroke-width", 2).attr("d", line);
  g.selectAll("circle.point").data(data).join("circle")
    .attr("class", "point")
    .attr("cx", d => x(d.x)).attr("cy", d => y(d.y)).attr("r", 6)
    .attr("fill", d => PARDUS.tiers[tierFn(d)].color)
    .attr("stroke", "#FFF").attr("stroke-width", 1.5)
    .on("mouseenter", (e, d) => {
      pardusTooltip.show(
        `<span class="num">${xFmt(d.x)} → ${yFmt(d.y)}</span><br>` +
        pardusTierLabel(tierFn(d), cfg), e);
    })
    .on("mousemove", e => pardusTooltip.move(e))
    .on("mouseleave", () => pardusTooltip.hide());
  if (cfg.threshold !== undefined && cfg.threshold !== null) {
    const tx = x(cfg.threshold);
    g.append("line")
      .attr("x1", tx).attr("x2", tx).attr("y1", 0).attr("y2", innerH)
      .attr("stroke", PARDUS.threshold.color)
      .attr("stroke-width", PARDUS.threshold.width)
      .attr("stroke-dasharray", PARDUS.threshold.dasharray);
    g.append("text").attr("class", "threshold-label")
      .attr("x", Math.min(tx + 6, innerW - 160)).attr("y", 14)
      .text(cfg.thresholdLabel || `Threshold: ${xFmt(cfg.threshold)}`);
  }
}

// ---------------------------------------------------------- 3. Sankey
function pardusSankey(container, cfg) {
  const { svg, width, height } = pardusFrame(container, cfg);
  const m = { top: 16, right: 150, bottom: 16, left: 16 };
  const innerW = width  - m.left - m.right;
  const innerH = height - m.top  - m.bottom;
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
  svg.append("g").attr("fill", "none")
    .selectAll("path").data(layout.links).join("path")
    .attr("d", d3.sankeyLinkHorizontal())
    .attr("stroke", d => colorOf(d.source))
    .attr("stroke-opacity", 0.35)
    .attr("stroke-width", d => Math.max(1, d.width))
    .on("mouseenter", function(e, d) {
      d3.select(this).attr("stroke-opacity", 0.6);
      pardusTooltip.show(
        `${d.source.label} → ${d.target.label}<br>` +
        `<span class="num">${d3.format(",.0f")(d.value)}</span>`, e);
    })
    .on("mousemove", e => pardusTooltip.move(e))
    .on("mouseleave", function() {
      d3.select(this).attr("stroke-opacity", 0.35);
      pardusTooltip.hide();
    });
  const nodeG = svg.append("g").selectAll("g").data(layout.nodes).join("g")
    .attr("transform", d => `translate(${d.x0},${d.y0})`);
  nodeG.append("rect")
    .attr("width", d => d.x1 - d.x0).attr("height", d => Math.max(1, d.y1 - d.y0))
    .attr("fill", colorOf).attr("stroke", "#1A1A1A").attr("stroke-width", 0.5);
  const lastX = d3.max(layout.nodes, n => n.x0);
  const firstX = d3.min(layout.nodes, n => n.x0);
  nodeG.append("text")
    .attr("font-family", PARDUS.font.ui).attr("font-size", 11)
    .attr("font-weight", 500).attr("fill", "#1A1A1A")
    .attr("y", d => (d.y1 - d.y0) / 2).attr("dominant-baseline", "central")
    .each(function(d) {
      const sel = d3.select(this);
      if (d.x0 === firstX || d.x0 === lastX) {
        // outer columns: label inward-free side so nothing clips off-canvas
        sel.attr("x", (d.x1 - d.x0) + 6).attr("text-anchor", "start");
      } else {
        sel.attr("x", -6).attr("text-anchor", "end");
      }
      sel.text(d.label);
    });
}

// ---------------------------------------------------------- 4. Bubble scatter
function pardusBubbleScatter(container, cfg) {
  const xFmt = d3.format(cfg.xFormat || ".1f");
  const yFmt = d3.format(cfg.yFormat || ".0%");
  const { svg, width, height } = pardusFrame(container, cfg);
  const m = { top: 24, right: 160, bottom: 56, left: 64 };
  const innerW = width  - m.left - m.right;
  const innerH = height - m.top  - m.bottom;
  const data = cfg.data || cfg.points || cfg.clusters;
  const x = d3.scaleLinear().domain(d3.extent(data, d => d.x)).nice().range([0, innerW]);
  const y = d3.scaleLinear().domain(d3.extent(data, d => d.y)).nice().range([innerH, 0]);
  const r = d3.scaleSqrt().domain([0, d3.max(data, d => d.size)]).range([4, 38]);
  const colorDomain = d3.extent(data, d => d.color);
  const colorScale = v => {
    const span = (colorDomain[1] - colorDomain[0]) || 1;
    const t = (v - colorDomain[0]) / span;
    if (t < 0.25) return PARDUS.sequential4[0];
    if (t < 0.50) return PARDUS.sequential4[1];
    if (t < 0.75) return PARDUS.sequential4[2];
    return PARDUS.sequential4[3];
  };
  const g = svg.append("g").attr("transform", `translate(${m.left},${m.top})`);
  g.append("g").attr("class", "axis")
    .attr("transform", `translate(0,${innerH})`)
    .call(d3.axisBottom(x).ticks(6).tickFormat(xFmt));
  g.append("g").attr("class", "axis").call(d3.axisLeft(y).ticks(6).tickFormat(yFmt));
  g.append("text").attr("class", "axis-label")
    .attr("x", innerW / 2).attr("y", innerH + 40)
    .attr("text-anchor", "middle").text(cfg.xLabel);
  g.append("text").attr("class", "axis-label")
    .attr("transform", "rotate(-90)")
    .attr("x", -innerH / 2).attr("y", -48)
    .attr("text-anchor", "middle").text(cfg.yLabel);
  if (cfg.drawQuadrants !== false) {
    const xMed = d3.median(data, d => d.x);
    const yMed = d3.median(data, d => d.y);
    g.append("line").attr("x1", x(xMed)).attr("x2", x(xMed))
      .attr("y1", 0).attr("y2", innerH)
      .attr("stroke", "#C8C8C8").attr("stroke-dasharray", "3 3");
    g.append("line").attr("x1", 0).attr("x2", innerW)
      .attr("y1", y(yMed)).attr("y2", y(yMed))
      .attr("stroke", "#C8C8C8").attr("stroke-dasharray", "3 3");
  }
  const bubbles = g.selectAll("g.bubble").data(data).join("g")
    .attr("class", "bubble")
    .attr("transform", d => `translate(${x(d.x)},${y(d.y)})`);
  bubbles.append("circle")
    .attr("r", d => r(d.size))
    .attr("fill", d => colorScale(d.color)).attr("fill-opacity", 0.75)
    .attr("stroke", "#1A1A1A").attr("stroke-width", 0.8)
    .on("mouseenter", (e, d) => {
      pardusTooltip.show(
        `<strong>${d.name}</strong><br>` +
        `${cfg.xLabel}: <span class="num">${xFmt(d.x)}</span><br>` +
        `${cfg.yLabel}: <span class="num">${yFmt(d.y)}</span><br>` +
        `${cfg.sizeLabel || "Size"}: <span class="num">${d3.format(",.0f")(d.size)}</span><br>` +
        `${cfg.colorLabel || "Color"}: <span class="num">${d.color}</span>`, e);
    })
    .on("mousemove", e => pardusTooltip.move(e))
    .on("mouseleave", () => pardusTooltip.hide());
  bubbles.append("text")
    .attr("text-anchor", "middle").attr("dy", "0.35em")
    .attr("font-family", PARDUS.font.ui).attr("font-size", 11)
    .attr("font-weight", 600).attr("fill", "#FFF")
    .attr("pointer-events", "none")
    .text(d => d.name);
  const lg = svg.append("g").attr("class", "legend")
    .attr("transform", `translate(${width - m.right + 24},${m.top + 8})`);
  lg.append("text").attr("font-weight", 600).attr("font-size", 11)
    .text(cfg.sizeLabel || "Scale");
  const sizeBins = [d3.min(data, d => d.size), d3.median(data, d => d.size),
                    d3.max(data, d => d.size)];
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
  lg.append("text").attr("y", sy + 14).attr("font-weight", 600)
    .attr("font-size", 11).text(cfg.colorLabel || "Color");
  const colorFrac = colorDomain[0] >= -0.01 && colorDomain[1] <= 1.05;
  const cFmt = d3.format(cfg.colorFormat || (colorFrac ? ".0%" : ".2s"));
  PARDUS.sequential4.forEach((c, i) => {
    lg.append("rect").attr("x", 0).attr("y", sy + 22 + i * 18)
      .attr("width", 14).attr("height", 14).attr("fill", c);
    const lo = colorDomain[0] + (colorDomain[1] - colorDomain[0]) * (i / 4);
    const hi = colorDomain[0] + (colorDomain[1] - colorDomain[0]) * ((i + 1) / 4);
    lg.append("text").attr("x", 20).attr("y", sy + 22 + i * 18 + 11)
      .attr("font-family", PARDUS.font.num).attr("font-size", 10)
      .text(`${cFmt(lo)}–${cFmt(hi)}`);
  });
}

// ---------------------------------------------------------- 5. Ranked table
function pardusRankedTable(container, cfg) {
  const root = (typeof container === "string") ? d3.select(container) : d3.select(container);
  const wrap = root.append("div").attr("class", "pardus-chart");
  if (cfg.moneyChart && cfg.exhibitLabel) {
    wrap.attr("class", "pardus-chart pardus-exhibit-a")
      .append("div").attr("class", "pardus-exhibit-badge").text(cfg.exhibitLabel);
  }
  wrap.append("div").attr("class", "pardus-title").text(cfg.title);
  wrap.append("div").attr("class", "pardus-takeaway").text(cfg.takeaway);
  let columns = cfg.columns;
  const rows = cfg.rows || [];
  if (!columns && rows.length) {
    columns = Object.keys(rows[0]).map(k => {
      const sample = rows.map(r => r[k]).filter(v => v !== null && v !== undefined);
      const numeric = sample.length && sample.every(v => typeof v === "number");
      const allInt = numeric && sample.every(v => Number.isInteger(v));
      const smallFrac = numeric && !allInt && sample.every(v => Math.abs(v) <= 1);
      return {
        key: k, label: k.replace(/_/g, " "),
        type: numeric ? "num" : "text",
        format: allInt ? ",.0f" : (smallFrac ? ".3f" : ",.2f")
      };
    });
  }
  const scroller = wrap.append("div").attr("class", "pardus-table-scroll");
  const table = scroller.append("table").attr("class", "pardus-table");
  table.append("thead").append("tr")
    .selectAll("th").data(columns).join("th")
    .style("text-align", c => (c.type === "num" || c.type === "bar") ? "right" : "left")
    .text(c => c.label);
  const barMax = {};
  columns.filter(c => c.type === "bar").forEach(c => {
    barMax[c.key] = d3.max(rows, r => +r[c.key]);
  });
  const tbody = table.append("tbody");
  rows.forEach(row => {
    const tr = tbody.append("tr");
    columns.forEach(col => {
      const v = row[col.key];
      const td = tr.append("td");
      if (col.type === "num") {
        td.attr("class", "num")
          .text((v === null || v === undefined) ? "—"
                : (col.format ? d3.format(col.format)(v) : v));
      } else if (col.type === "bar") {
        const pct = (+v / barMax[col.key]) * 100;
        td.attr("class", "num bar-cell").style("min-width", "120px");
        td.append("div").attr("class", "bar-bg").style("width", pct + "%");
        td.append("span").attr("class", "bar-val")
          .text(col.format ? d3.format(col.format)(v) : v);
      } else if (col.type === "tier") {
        const tier = v;
        const t = PARDUS.tiers[tier] || PARDUS.tiers.watch;
        td.style("border-left", `4px solid ${t.color}`)
          .style("padding-left", "10px")
          .text((col.tierNames && col.tierNames[tier]) || t.label);
      } else {
        td.text((v === null || v === undefined) ? "—" : v);
      }
    });
  });
  if (cfg.totalRow) {
    const tr = tbody.append("tr").attr("class", "total");
    columns.forEach(col => {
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

// ---------------------------------------------------------- 6. Line chart (companion)
function pardusLineChart(container, cfg) {
  const { svg, width, height } = pardusFrame(container, cfg);
  const m = { top: 24, right: 130, bottom: 56, left: 64 };
  const innerW = width  - m.left - m.right;
  const innerH = height - m.top  - m.bottom;
  const series = cfg.series || [];
  const allPts = series.flatMap(s => s.points);
  if (!allPts.length) return;
  const ordinal = typeof allPts[0].x === "string";
  const xDomain = ordinal ? Array.from(new Set(allPts.map(p => p.x)))
                          : d3.extent(allPts, p => p.x);
  const x = ordinal ? d3.scalePoint().domain(xDomain).range([0, innerW])
                    : d3.scaleLinear().domain(xDomain).nice().range([0, innerW]);
  const y = d3.scaleLinear()
    .domain([Math.min(0, d3.min(allPts, p => p.y)), d3.max(allPts, p => p.y) * 1.05])
    .nice().range([innerH, 0]);
  const yFracScale = allPts.every(p => p.y >= -0.01 && p.y <= 1.05);
  const yFormat = cfg.yFormat || (yFracScale ? ".0%" : "~s");
  const g = svg.append("g").attr("transform", `translate(${m.left},${m.top})`);
  const xAxis = ordinal
    ? d3.axisBottom(x).tickValues(xDomain.filter((_, i) =>
        i % Math.ceil(xDomain.length / 10) === 0))
    : d3.axisBottom(x).ticks(8);
  g.append("g").attr("class", "axis")
    .attr("transform", `translate(0,${innerH})`).call(xAxis)
    .selectAll("text").attr("transform", "rotate(-30)").style("text-anchor", "end");
  g.append("g").attr("class", "axis")
    .call(d3.axisLeft(y).ticks(6).tickFormat(d3.format(yFormat)));
  if (cfg.xLabel) g.append("text").attr("class", "axis-label")
    .attr("x", innerW / 2).attr("y", innerH + 44)
    .attr("text-anchor", "middle").text(cfg.xLabel);
  if (cfg.yLabel) g.append("text").attr("class", "axis-label")
    .attr("transform", "rotate(-90)")
    .attr("x", -innerH / 2).attr("y", -48)
    .attr("text-anchor", "middle").text(cfg.yLabel);
  const line = d3.line().curve(d3.curveMonotoneX)
    .x(p => x(p.x)).y(p => y(p.y));
  series.forEach((s, i) => {
    g.append("path").datum(s.points)
      .attr("fill", "none")
      .attr("stroke", PARDUS.categorical[i % PARDUS.categorical.length])
      .attr("stroke-width", 2).attr("d", line);
  });
  if (cfg.break) {
    const bx = x(cfg.break);
    if (bx !== undefined) {
      g.append("line").attr("x1", bx).attr("x2", bx)
        .attr("y1", 0).attr("y2", innerH)
        .attr("stroke", PARDUS.threshold.color)
        .attr("stroke-width", PARDUS.threshold.width)
        .attr("stroke-dasharray", PARDUS.threshold.dasharray);
      g.append("text").attr("class", "threshold-label")
        .attr("x", bx + 6).attr("y", 14).text(cfg.breakLabel || String(cfg.break));
    }
  }
  const lg = svg.append("g").attr("class", "legend")
    .attr("transform", `translate(${width - m.right + 16},${m.top + 8})`);
  series.forEach((s, i) => {
    const item = lg.append("g").attr("transform", `translate(0,${i * 20})`);
    item.append("line").attr("x1", 0).attr("x2", 18).attr("y1", 6).attr("y2", 6)
      .attr("stroke", PARDUS.categorical[i % PARDUS.categorical.length])
      .attr("stroke-width", 2);
    item.append("text").attr("x", 24).attr("y", 10).text(s.name);
  });
}

// ---------------------------------------------------------- 7. Scatter (companion)
function pardusScatter(container, cfg) {
  const { svg, width, height } = pardusFrame(container, cfg);
  const m = { top: 24, right: 120, bottom: 56, left: 64 };
  const innerW = width  - m.left - m.right;
  const innerH = height - m.top  - m.bottom;
  const pts = cfg.points || [];
  if (!pts.length) return;
  const x = d3.scaleLinear().domain(d3.extent(pts, p => p.x)).nice().range([0, innerW]);
  const y = d3.scaleLinear().domain(d3.extent(pts, p => p.y)).nice().range([innerH, 0]);
  const g = svg.append("g").attr("transform", `translate(${m.left},${m.top})`);
  g.append("g").attr("class", "axis")
    .attr("transform", `translate(0,${innerH})`).call(d3.axisBottom(x).ticks(7));
  g.append("g").attr("class", "axis").call(d3.axisLeft(y).ticks(6));
  if (cfg.xLabel) g.append("text").attr("class", "axis-label")
    .attr("x", innerW / 2).attr("y", innerH + 40)
    .attr("text-anchor", "middle").text(cfg.xLabel);
  if (cfg.yLabel) g.append("text").attr("class", "axis-label")
    .attr("transform", "rotate(-90)").attr("x", -innerH / 2).attr("y", -48)
    .attr("text-anchor", "middle").text(cfg.yLabel);
  const colorOf = p => p.outlier ? PARDUS.tiers.critical.color
    : (p.cls !== undefined
        ? PARDUS.categorical[p.cls % PARDUS.categorical.length]
        : PARDUS.categorical[0]);
  g.selectAll("circle").data(pts).join("circle")
    .attr("cx", p => x(p.x)).attr("cy", p => y(p.y))
    .attr("r", 3).attr("fill", colorOf).attr("fill-opacity", 0.55);
  const cats = Array.from(new Set(pts.map(p =>
    p.outlier !== undefined ? (p.outlier ? "outlier" : "normal")
      : (p.cls !== undefined ? "class " + p.cls : null)))).filter(Boolean);
  const lg = svg.append("g").attr("class", "legend")
    .attr("transform", `translate(${width - m.right + 16},${m.top + 8})`);
  cats.slice(0, 6).forEach((c, i) => {
    const item = lg.append("g").attr("transform", `translate(0,${i * 20})`);
    const color = c === "outlier" ? PARDUS.tiers.critical.color
      : c === "normal" ? PARDUS.categorical[0]
      : PARDUS.categorical[parseInt(c.split(" ")[1] || 0) % 8];
    item.append("circle").attr("cx", 6).attr("cy", 6).attr("r", 5).attr("fill", color);
    item.append("text").attr("x", 18).attr("y", 10).text(c);
  });
}

// ---------------------------------------------------------- 8. Small multiples (companion)
function pardusSmallMultiples(container, cfg) {
  const { svg, width, height } = pardusFrame(container, cfg);
  const hists = (cfg.histograms || []).slice(0, 12);
  if (!hists.length) return;
  const cols = Math.min(4, hists.length);
  const rows = Math.ceil(hists.length / cols);
  const cellW = width / cols, cellH = height / rows;
  const pad = { top: 26, right: 12, bottom: 18, left: 12 };
  hists.forEach((h, i) => {
    const cx = (i % cols) * cellW, cy = Math.floor(i / cols) * cellH;
    const g = svg.append("g").attr("transform", `translate(${cx},${cy})`);
    const innerW = cellW - pad.left - pad.right;
    const innerH = cellH - pad.top - pad.bottom;
    const x = d3.scaleLinear()
      .domain([d3.min(h.bins, b => b.x0), d3.max(h.bins, b => b.x1)])
      .range([pad.left, pad.left + innerW]);
    const y = d3.scaleLinear().domain([0, d3.max(h.bins, b => b.n)])
      .range([pad.top + innerH, pad.top]);
    g.append("text")
      .attr("x", pad.left).attr("y", pad.top - 8)
      .attr("font-family", PARDUS.font.ui).attr("font-size", 11)
      .attr("font-weight", 600).text(h.col);
    g.selectAll("rect").data(h.bins).join("rect")
      .attr("x", b => x(b.x0) + 0.5)
      .attr("y", b => y(b.n))
      .attr("width", b => Math.max(0.5, x(b.x1) - x(b.x0) - 1))
      .attr("height", b => pad.top + innerH - y(b.n))
      .attr("fill", PARDUS.categorical[0]).attr("fill-opacity", 0.8);
    const ticks = x.ticks(3);
    g.append("g").attr("class", "axis")
      .attr("transform", `translate(0,${pad.top + innerH})`)
      .call(d3.axisBottom(x).tickValues(ticks).tickFormat(d3.format("~s")).tickSize(2));
  });
}

// ---------------------------------------------------------- bootstrap
function pardusBootstrap() {
  const payloadEl = document.getElementById("pardus-data");
  if (!payloadEl) return;
  const payload = JSON.parse(payloadEl.textContent);
  const registry = {
    pardusHeatmap, pardusThresholdCurve, pardusSankey, pardusBubbleScatter,
    pardusRankedTable, pardusLineChart, pardusScatter, pardusSmallMultiples
  };
  payload.figures.forEach(f => {
    const el = document.getElementById(f.id);
    if (!el) return;
    const fn = registry[f.component] || pardusRankedTable;
    const cfg = { title: f.title, takeaway: f.takeaway, source: f.source,
                  moneyChart: f.money_chart, exhibitLabel: payload.exhibitLabel,
                  ...f.data, ...f.options };
    try {
      fn(el, cfg);
    } catch (err) {
      // downgrade rule: a chart that cannot render becomes a clean table
      el.innerHTML = "";
      try {
        const rows = cfg.rows ||
          (Array.isArray(Object.values(f.data)[0]) ? Object.values(f.data)[0] : []);
        pardusRankedTable(el, { title: cfg.title, takeaway: cfg.takeaway,
                                source: cfg.source, rows });
      } catch (e2) {
        el.innerHTML = '<div class="pardus-render-error">' + f.id + ": " +
          String(err).slice(0, 200) + "</div>";
      }
    }
  });
}
document.addEventListener("DOMContentLoaded", pardusBootstrap);
