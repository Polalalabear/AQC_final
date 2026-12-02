/* ==========================================================================
   AQC_final 簡報控制器與逐步動畫（A1–A9）
   每頁的 data-steps 決定按 → 的次數；動畫依 step 狀態重繪，可前進也可倒退。
   ========================================================================== */
(function () {
  "use strict";

  const NS = "http://www.w3.org/2000/svg";
  const C = {
    fg: "#ececec", muted: "#8d98ab", dim: "#3a4456", line: "#222b3b", canvas: "#0f141e",
    blue: "#58c4dd", gold: "#f0ac5f", purple: "#9a72ac", green: "#83c167", red: "#fc6255",
  };
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------- helpers ----------
  function el(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs || {}) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function text(parent, x, y, str, attrs) {
    const t = el("text", Object.assign({ x, y }, attrs || {}), parent);
    t.textContent = str;
    return t;
  }
  const ease = (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);
  function tween(dur, fn) {
    return new Promise((resolve) => {
      if (reduced || dur <= 0) { fn(1); resolve(); return; }
      const t0 = performance.now();
      function frame(now) {
        const t = Math.min(1, (now - t0) / dur);
        fn(ease(t));
        if (t < 1) requestAnimationFrame(frame); else resolve();
      }
      requestAnimationFrame(frame);
    });
  }
  const lerp = (a, b, t) => a + (b - a) * t;
  const cls = (e, name, on) => e.classList.toggle(name, !!on);

  // A movable labelled node; edges attached to it redraw when it moves.
  function makeGraph(svg) {
    const g = { nodes: {}, edges: [], layerE: el("g", {}, svg), layerN: el("g", {}, svg) };
    g.node = function (id, x, y, label, r) {
      const grp = el("g", { class: "node" }, g.layerN);
      el("circle", { r: r || 26 }, grp);
      const t = text(grp, 0, 0, label);
      const n = { id, x, y, g: grp, t };
      n.place = function (nx, ny) { n.x = nx; n.y = ny; grp.setAttribute("transform", `translate(${nx},${ny})`); g.redraw(); };
      n.place(x, y);
      g.nodes[id] = n;
      return n;
    };
    g.edge = function (a, b, klass) {
      const line = el("line", { class: "edge " + (klass || "") }, g.layerE);
      const e = { a, b, line };
      g.edges.push(e);
      g.redrawEdge(e);
      return e;
    };
    g.redrawEdge = function (e) {
      const A = g.nodes[e.a] || e.a, B = g.nodes[e.b] || e.b;
      e.line.setAttribute("x1", A.x); e.line.setAttribute("y1", A.y);
      e.line.setAttribute("x2", B.x); e.line.setAttribute("y2", B.y);
    };
    g.redraw = function () { g.edges.forEach(g.redrawEdge); };
    g.move = function (id, x, y, animate, dur) {
      const n = g.nodes[id];
      if (!animate) { n.place(x, y); return Promise.resolve(); }
      const x0 = n.x, y0 = n.y;
      return tween(dur || 650, (t) => n.place(lerp(x0, x, t), lerp(y0, y, t)));
    };
    return g;
  }

  // ======================================================================
  // A1 全連接到 Heavy-Hex（第 2 頁）
  // ======================================================================
  function animHeavyHex(svg) {
    const pos = {
      0: [0, 1], 1: [1, 1], 4: [2, 1], 7: [3, 1], 10: [4, 1], 12: [5, 1], 15: [6, 1], 18: [7, 1], 21: [8, 1], 23: [9, 1],
      6: [3, 0], 17: [7, 0], 2: [1, 2], 13: [5, 2], 24: [9, 2],
      3: [1, 3], 5: [2, 3], 8: [3, 3], 11: [4, 3], 14: [5, 3], 16: [6, 3], 19: [7, 3], 22: [8, 3], 25: [9, 3], 26: [10, 3],
      9: [3, 4], 20: [7, 4],
    };
    const edges = [[0,1],[1,2],[1,4],[2,3],[3,5],[4,7],[6,7],[7,10],[5,8],[8,9],[8,11],[10,12],[12,13],[12,15],
      [11,14],[13,14],[14,16],[15,18],[17,18],[18,21],[16,19],[19,20],[19,22],[21,23],[23,24],[24,25],[22,25],[25,26]];
    const key = (a, b) => (a < b ? a + "-" + b : b + "-" + a);
    const real = new Set(edges.map(([a, b]) => key(a, b)));
    const g = makeGraph(svg);
    for (let q = 0; q < 27; q++) g.node(q, 96 + pos[q][0] * 120, 60 + pos[q][1] * 120, "q" + q, 24);
    const all = [];
    for (let a = 0; a < 27; a++) for (let b = a + 1; b < 27; b++) {
      const e = g.edge(a, b, "faint");
      e.real = real.has(key(a, b));
      all.push(e);
    }
    const focus = 12, nb = [10, 13, 15];
    return {
      set(step) {
        all.forEach((e) => {
          cls(e.line, "faint", step === 0);
          cls(e.line, "gone", step >= 1 && !e.real);
          cls(e.line, "on", step >= 1 && e.real);
          const touch = e.real && (e.a === focus || e.b === focus);
          cls(e.line, "blue", step >= 2 && touch);
          cls(e.line, "dimmed", step >= 2 && e.real && !touch);
        });
        Object.values(g.nodes).forEach((n) => {
          cls(n.g, "hl-gold", step >= 2 && n.id === focus);
          cls(n.g, "hl", step >= 2 && nb.includes(n.id));
          cls(n.g, "dim", step >= 2 && n.id !== focus && !nb.includes(n.id));
        });
      },
    };
  }

  // ======================================================================
  // A2 XOR swap（第 3 頁）
  // ======================================================================
  function animXorSwap(svg) {
    const yT = 200, yB = 400;
    const L = el("g", {}, svg);
    // left: SWAP symbol
    [yT, yB].forEach((y) => el("line", { x1: 130, y1: y, x2: 470, y2: y, class: "edge on" }, L));
    el("line", { x1: 300, y1: yT, x2: 300, y2: yB, class: "edge on" }, L);
    [yT, yB].forEach((y) => {
      el("line", { x1: 284, y1: y - 16, x2: 316, y2: y + 16, stroke: C.fg, "stroke-width": 4 }, L);
      el("line", { x1: 284, y1: y + 16, x2: 316, y2: y - 16, stroke: C.fg, "stroke-width": 4 }, L);
    });
    text(L, 96, yT + 10, "a", { "font-size": 34, "text-anchor": "middle", fill: C.blue });
    text(L, 96, yB + 10, "b", { "font-size": 34, "text-anchor": "middle", fill: C.gold });
    text(L, 505, yT + 10, "b", { "font-size": 34, "text-anchor": "middle", fill: C.gold });
    text(L, 505, yB + 10, "a", { "font-size": 34, "text-anchor": "middle", fill: C.blue });
    text(L, 300, 520, "SWAP", { "font-size": 26, "text-anchor": "middle", fill: C.muted });

    // right: 3 CNOT decomposition
    const R = el("g", { opacity: 0 }, svg);
    text(R, 600, 312, "=", { "font-size": 54, "text-anchor": "middle", fill: C.muted });
    [yT, yB].forEach((y) => el("line", { x1: 690, y1: y, x2: 1330, y2: y, class: "edge on" }, R));
    const xs = [820, 1020, 1220];
    const ctrlTop = [true, false, true];
    const gates = xs.map((x, i) => {
      const gg = el("g", { opacity: 0.25 }, R);
      const yc = ctrlTop[i] ? yT : yB, yt = ctrlTop[i] ? yB : yT;
      el("line", { x1: x, y1: yc, x2: x, y2: yt, stroke: C.gold, "stroke-width": 4 }, gg);
      el("circle", { cx: x, cy: yc, r: 11, fill: C.gold }, gg);
      el("circle", { cx: x, cy: yt, r: 24, fill: C.canvas, stroke: C.gold, "stroke-width": 4 }, gg);
      el("line", { x1: x - 24, y1: yt, x2: x + 24, y2: yt, stroke: C.gold, "stroke-width": 4 }, gg);
      el("line", { x1: x, y1: yt - 24, x2: x, y2: yt + 24, stroke: C.gold, "stroke-width": 4 }, gg);
      text(gg, x, 500, "CNOT " + (i + 1), { "font-size": 22, "text-anchor": "middle", fill: C.muted });
      return gg;
    });
    const vin = el("g", {}, R);
    text(vin, 715, yT - 26, "a", { "font-size": 28, "text-anchor": "middle", fill: C.blue });
    text(vin, 715, yB - 26, "b", { "font-size": 28, "text-anchor": "middle", fill: C.gold });
    const vals = [["a", "a⊕b"], ["b", "a⊕b"], ["b", "a"]];
    const valG = vals.map((v, i) => {
      const gg = el("g", { opacity: 0 }, R);
      const x = xs[i] + 100;
      text(gg, x, yT - 26, v[0], { "font-size": 28, "text-anchor": "middle", fill: v[0] === "a" ? C.blue : v[0] === "b" ? C.gold : C.fg });
      text(gg, x, yB - 26, v[1], { "font-size": 28, "text-anchor": "middle", fill: v[1] === "a" ? C.blue : v[1] === "b" ? C.gold : C.fg });
      return gg;
    });
    const tr = (e, o) => { e.style.transition = "opacity .45s ease"; e.setAttribute("opacity", o); };
    return {
      set(step) {
        tr(R, step >= 1 ? 1 : 0);
        gates.forEach((gg, i) => tr(gg, step >= i + 2 ? 1 : 0.25));
        valG.forEach((gg, i) => tr(gg, step >= i + 2 ? 1 : 0));
      },
    };
  }

  // ======================================================================
  // A3 SWAP 鏈（第 4 頁）
  // ======================================================================
  function animSwapChain(svg) {
    const seatX = [260, 560, 860, 1160], y = 200;
    seatX.forEach((x, i) => {
      el("rect", { x: x - 44, y: y - 44, width: 88, height: 88, rx: 12, fill: "none", stroke: C.line, "stroke-width": 2 }, svg);
      text(svg, x, y + 82, "P" + i, { "font-size": 18, "text-anchor": "middle", fill: C.dim });
    });
    const g = makeGraph(svg);
    const seats = seatX.map((x, i) => ({ id: "s" + i, x, y }));
    seats.forEach((s) => (g.nodes[s.id] = s));
    const e01 = g.edge("s0", "s1", "on"), e12 = g.edge("s1", "s2", "on"), e23 = g.edge("s2", "s3", "on");
    ["q0", "q1", "q2", "q3"].forEach((q, i) => g.node(q, seatX[i], y, q, 30));
    cls(g.nodes.q0.g, "hl-gold", true);
    cls(g.nodes.q3.g, "hl", true);
    const counter = text(svg, 696, 52, "", { "font-size": 30, "text-anchor": "middle", fill: C.muted });
    const done = text(svg, 1010, 150, "CNOT(q0, q3) 執行", { "font-size": 24, "text-anchor": "middle", fill: C.green, opacity: 0 });
    const layouts = [
      { q0: 0, q1: 1, q2: 2, q3: 3 },
      { q0: 1, q1: 0, q2: 2, q3: 3 },
      { q0: 2, q1: 0, q2: 1, q3: 3 },
      { q0: 2, q1: 0, q2: 1, q3: 3 },
    ];
    const swaps = [0, 1, 2, 2], cnots = [0, 3, 6, 6];
    return {
      set(step, animate) {
        const L = layouts[step];
        Object.keys(L).forEach((q) => g.move(q, seatX[L[q]], y, animate));
        counter.textContent = `SWAP ${swaps[step]}   ·   額外 CNOT ${cnots[step]}`;
        cls(e01.line, "gold", step === 1);
        cls(e12.line, "gold", step === 2);
        cls(e23.line, "green", step === 3);
        done.style.transition = "opacity .4s"; done.setAttribute("opacity", step === 3 ? 1 : 0);
      },
    };
  }

  // ======================================================================
  // A4 保真度長條（第 6、17、18 頁）
  // ======================================================================
  function animBars(container, rows) {
    const els = rows.map((r) => {
      const row = document.createElement("div");
      row.className = "bar-row" + (r.placeholder ? " placeholder" : "");
      row.innerHTML = `<div class="name">${r.name}<small>${r.small || ""}</small></div>
        <div class="bar-track"><div class="bar-fill"></div></div><div class="val"></div>`;
      container.appendChild(row);
      const fill = row.querySelector(".bar-fill"), val = row.querySelector(".val");
      fill.style.background = r.color || C.fg;
      val.style.color = r.color || C.fg;
      return { r, fill, val, shown: false };
    });
    const fmt = (v) => (v < 10 ? v.toFixed(1) : v.toFixed(1)) + "%";
    return {
      set(step, animate) {
        els.forEach((o) => {
          const r = o.r;
          if (r.placeholder) { o.fill.style.width = "0"; o.val.textContent = ""; return; }
          const on = step >= (r.at || 0);
          if (!on) { o.fill.style.width = "0"; o.val.textContent = "—"; o.shown = false; return; }
          if (animate && !o.shown && r.at) {
            o.shown = true;
            tween(1400, (t) => {
              const v = lerp(100, r.value, t);
              o.fill.style.width = v + "%";
              o.val.textContent = fmt(v);
            });
          } else {
            o.shown = true;
            o.fill.style.width = r.value + "%";
            o.val.textContent = fmt(r.value);
          }
        });
      },
    };
  }

  // ======================================================================
  // A5 SABRE 一步（第 8 頁）
  // ======================================================================
  function animSabreStep(svg) {
    // DAG (left)
    text(svg, 60, 40, "CNOT 依賴圖（DAG）", { "font-size": 22, fill: C.muted, class: "lbl" });
    text(svg, 700, 40, "晶片（6 個實體位置）", { "font-size": 22, fill: C.muted, class: "lbl" });
    const dag = {
      g1: { x: 280, y: 170, label: "g1  (q0, q5)" },
      g2: { x: 150, y: 380, label: "g2  (q3, q5)" },
      g3: { x: 410, y: 380, label: "g3  (q4, q0)" },
    };
    const arrow = (a, b) => el("line", { x1: dag[a].x, y1: dag[a].y + 36, x2: dag[b].x, y2: dag[b].y - 36, stroke: C.dim, "stroke-width": 3 }, svg);
    arrow("g1", "g2"); arrow("g1", "g3");
    Object.keys(dag).forEach((k) => {
      const d = dag[k];
      d.g = el("g", {}, svg);
      d.rect = el("rect", { x: d.x - 110, y: d.y - 34, width: 220, height: 68, rx: 10, fill: C.canvas, stroke: C.muted, "stroke-width": 3 }, d.g);
      d.t = text(d.g, d.x, d.y + 8, d.label, { "font-size": 22, "text-anchor": "middle" });
      d.g.style.transition = "opacity .4s";
      d.rect.style.transition = "stroke .4s, fill .4s";
    });
    const tag = text(svg, 280, 540, "", { "font-size": 22, "text-anchor": "middle", fill: C.muted, class: "lbl" });

    // chip (right)
    const P = [[760, 180], [1000, 180], [1240, 180], [760, 440], [1000, 440], [1240, 440]];
    const g = makeGraph(svg);
    P.forEach((p, i) => {
      g.nodes["P" + i] = { x: p[0], y: p[1] };
      text(svg, p[0] + 48, p[1] - 30, "P" + i, { "font-size": 18, "text-anchor": "middle", fill: C.dim });
    });
    const E = {};
    [[0,1],[1,2],[3,4],[4,5],[0,3],[1,4],[2,5]].forEach(([a, b]) => (E[a + "-" + b] = g.edge("P" + a, "P" + b, "on")));
    for (let q = 0; q < 6; q++) g.node("q" + q, P[q][0], P[q][1], "q" + q, 30);
    const cand = { "0-1": "3.0", "0-3": "3.5", "2-5": "3.5", "4-5": "2.5" };
    const scoreG = el("g", {}, svg);
    const scores = {};
    Object.keys(cand).forEach((k) => {
      const [a, b] = k.split("-").map(Number);
      const mx = (P[a][0] + P[b][0]) / 2, my = (P[a][1] + P[b][1]) / 2;
      const horiz = P[a][1] === P[b][1];
      const tx = horiz ? mx : mx - 54, ty = horiz ? my - 22 : my + 8;
      scores[k] = text(scoreG, tx, ty, "H=" + cand[k], { "font-size": 22, "text-anchor": "middle", fill: C.gold });
    });
    const formulaNote = text(svg, 1000, 590, "此例 H = F + 0.5 · E，不計 decay", { "font-size": 20, "text-anchor": "middle", fill: C.muted, class: "lbl" });
    const layouts = [
      [0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5],
      [0, 1, 2, 3, 5, 4], [1, 0, 2, 3, 5, 4],
    ]; // layouts[step][q] = physical index
    const fade = (e, o) => { e.style.transition = "opacity .4s"; e.setAttribute("opacity", o); };
    return {
      set(step, animate) {
        const L = layouts[step];
        for (let q = 0; q < 6; q++) g.move("q" + q, P[L[q]][0], P[L[q]][1], animate);
        const executed = step >= 5;
        // DAG styling
        dag.g1.g.style.opacity = executed ? 0.25 : 1;
        dag.g2.g.style.opacity = executed ? 0.25 : 1;
        dag.g1.rect.setAttribute("stroke", step >= 1 && !executed ? C.blue : C.muted);
        dag.g1.rect.setAttribute("fill", step >= 1 && !executed ? "#133241" : C.canvas);
        dag.g3.rect.setAttribute("stroke", executed ? C.blue : C.muted);
        dag.g3.rect.setAttribute("fill", executed ? "#133241" : C.canvas);
        tag.textContent = executed ? "g1、g2 已執行，g3 成為新的 Front Layer" : step >= 1 ? "Front Layer = { g1 }" : "";
        tag.setAttribute("fill", step >= 1 ? C.blue : C.muted);
        // chip tokens
        ["q0", "q5"].forEach((q) => cls(g.nodes[q].g, "hl", step >= 1 && !executed));
        ["q0", "q4"].forEach((q) => cls(g.nodes[q].g, "hl", executed || (step >= 1 && q === "q0")));
        // candidate edges
        Object.keys(E).forEach((k) => {
          const isCand = k in cand;
          cls(E[k].line, "gold", (step === 2 && isCand) || (step === 3 && isCand) || (step === 4 && k === "4-5") || (step === 5 && k === "0-1" && false));
          cls(E[k].line, "dimmed", step === 3 && isCand && k !== "4-5");
          cls(E[k].line, "green", executed && (k === "1-4" || k === "3-4"));
        });
        fade(scoreG, step === 3 ? 1 : 0);
        Object.keys(scores).forEach((k) => scores[k].setAttribute("fill", k === "4-5" ? C.green : C.gold));
        fade(formulaNote, step === 3 ? 1 : 0);
      },
    };
  }

  // ======================================================================
  // A6 平手與平行（第 10、11 頁）
  // ======================================================================
  function animTieBreak(svg) {
    const x0 = 360, unit = 220;
    const rows = [
      { name: "SWAP A", y: 90, ext: 1.0 },
      { name: "SWAP B", y: 230, ext: 0.5 },
    ];
    rows.forEach((r) => {
      text(svg, x0 - 40, r.y + 38, r.name, { "font-size": 30, "text-anchor": "end" });
      r.blue = el("rect", { x: x0, y: r.y, width: 2 * unit, height: 60, rx: 6, fill: C.blue }, svg);
      r.gold = el("rect", { x: x0 + 2 * unit, y: r.y, width: 0, height: 60, rx: 6, fill: C.gold }, svg);
      r.val = text(svg, 0, r.y + 42, "", { "font-size": 32, "font-weight": 600 });
      r.badge = text(svg, 0, r.y + 42, "", { "font-size": 26, fill: C.green, class: "lbl" });
    });
    text(svg, x0 + unit, 340, "Front：2.0", { "font-size": 22, "text-anchor": "middle", fill: C.blue });
    const tie = text(svg, 1180, 200, "平手", { "font-size": 40, "text-anchor": "middle", fill: C.muted, class: "lbl" });
    let cur = [0, 0];
    return {
      set(step, animate) {
        const target = rows.map((r) => (step >= 1 ? r.ext : 0));
        const from = cur.slice();
        cur = target;
        const draw = (t) => rows.forEach((r, i) => {
          const e = lerp(from[i], target[i], t);
          r.gold.setAttribute("width", e * unit);
          const end = x0 + (2 + e) * unit;
          r.val.setAttribute("x", end + 24);
          r.val.textContent = (2 + e).toFixed(1);
          r.badge.setAttribute("x", end + 110);
        });
        if (animate) tween(800, draw); else draw(1);
        rows[1].badge.textContent = step >= 1 ? "分數較低，勝出" : "";
        tie.style.transition = "opacity .4s"; tie.setAttribute("opacity", step >= 1 ? 0 : 1);
      },
    };
  }

  function animParallel(svg) {
    const slotX = [440, 640, 840], w = 170;
    text(svg, 440, 28, "時間 →", { "font-size": 22, fill: C.muted, class: "lbl" });
    slotX.forEach((x, i) => {
      el("line", { x1: x - 12, y1: 44, x2: x - 12, y2: 370, stroke: C.line, "stroke-width": 2 }, svg);
      text(svg, x + w / 2 - 6, 370, "t" + (i + 1), { "font-size": 18, "text-anchor": "middle", fill: C.dim });
    });
    const top = el("g", {}, svg);
    text(top, 400, 102, "同一個 qubit 連換", { "font-size": 24, "text-anchor": "end", class: "lbl" });
    ["(q1,q2)", "(q1,q3)", "(q1,q4)"].forEach((s, i) => {
      el("rect", { x: slotX[i], y: 66, width: w - 24, height: 56, rx: 8, fill: "none", stroke: C.red, "stroke-width": 3 }, top);
      text(top, slotX[i] + (w - 24) / 2, 102, "SWAP" + s, { "font-size": 19, "text-anchor": "middle" });
    });
    text(top, 1060, 104, "深度 3", { "font-size": 32, fill: C.red, "font-weight": 600 });
    const bot = el("g", {}, svg);
    text(bot, 400, 250, "換不同的 qubit", { "font-size": 24, "text-anchor": "end", class: "lbl" });
    ["(q1,q2)", "(q3,q4)", "(q5,q6)"].forEach((s, i) => {
      el("rect", { x: slotX[0], y: 170 + i * 62, width: w - 24, height: 52, rx: 8, fill: "none", stroke: C.purple, "stroke-width": 3 }, bot);
      text(bot, slotX[0] + (w - 24) / 2, 203 + i * 62, "SWAP" + s, { "font-size": 19, "text-anchor": "middle" });
    });
    text(bot, 1060, 254, "深度 1", { "font-size": 32, fill: C.purple, "font-weight": 600 });
    return {
      set(step) { bot.style.transition = "opacity .5s"; bot.setAttribute("opacity", step >= 1 ? 1 : 0); },
    };
  }

  // ======================================================================
  // A7 雙向遍歷（第 12 頁）
  // ======================================================================
  function animBidir(svg) {
    const rows = [
      { y: 110, from: "π₀（隨機）", to: "π_f", dir: 1, color: C.blue, note: "第一趟：正向" },
      { y: 300, from: "π₀′", to: "π_f", dir: -1, color: C.gold, note: "電路翻轉：反向" },
      { y: 490, from: "π₀′", to: "完成", dir: 1, color: C.green, note: "正式編譯：SWAP 較少" },
    ];
    const gateX = [380, 470, 560, 650, 740, 830, 920, 1010];
    const gateY = [-26, 14, -6, 22, -20, 8, -14, 18];
    rows.forEach((r, i) => {
      r.g = el("g", { opacity: 0 }, svg);
      r.g.style.transition = "opacity .45s";
      el("rect", { x: 330, y: r.y - 50, width: 740, height: 100, rx: 10, fill: "#121926", stroke: C.line, "stroke-width": 2 }, r.g);
      gateX.forEach((x, j) => {
        const yy = r.y + (r.dir === 1 ? gateY[j] : gateY[gateX.length - 1 - j]);
        el("rect", { x: x - 16, y: yy - 12, width: 32, height: 24, rx: 4, fill: C.dim }, r.g);
      });
      text(r.g, 150, r.y + 10, r.from, { "font-size": 30, "text-anchor": "middle", fill: r.dir === 1 ? r.color : C.gold });
      text(r.g, 1250, r.y + 10, r.to, { "font-size": 30, "text-anchor": "middle", fill: r.dir === 1 ? C.fg : C.blue });
      const ax1 = r.dir === 1 ? 230 : 1170, ax2 = r.dir === 1 ? 1170 : 230;
      r.arrow = el("line", { x1: ax1, y1: r.y + 70, x2: ax2, y2: r.y + 70, stroke: r.color, "stroke-width": 5 }, r.g);
      const hx = ax2, hd = r.dir;
      el("polygon", { points: `${hx},${r.y + 70} ${hx - 18 * hd},${r.y + 60} ${hx - 18 * hd},${r.y + 80}`, fill: r.color }, r.g);
      text(r.g, 700, r.y - 64, r.note, { "font-size": 22, "text-anchor": "middle", fill: r.color, class: "lbl" });
      const len = 940;
      r.arrow.setAttribute("stroke-dasharray", len);
      r.arrow.setAttribute("stroke-dashoffset", len);
      r.len = len;
    });
    return {
      set(step, animate) {
        rows.forEach((r, i) => {
          const on = step >= i + 1;
          r.g.setAttribute("opacity", on ? 1 : 0);
          if (on && animate && step === i + 1) {
            tween(900, (t) => r.arrow.setAttribute("stroke-dashoffset", r.len * (1 - t)));
          } else {
            r.arrow.setAttribute("stroke-dashoffset", on ? 0 : r.len);
          }
        });
      },
    };
  }

  // ======================================================================
  // A8 雜訊空間變形（第 16 頁）
  // ======================================================================
  function animWarp(svg) {
    const N = { S: [160, 160], a: [696, 160], T: [1232, 160], b: [400, 400], c: [992, 400] };
    const edgeDefs = [
      { k: "Sa", a: "S", b: "a", eps: "0.5%" },
      { k: "aT", a: "a", b: "T", eps: "5.2%", hot: true },
      { k: "Sb", a: "S", b: "b", eps: "0.5%" },
      { k: "bc", a: "b", b: "c", eps: "0.5%" },
      { k: "cT", a: "c", b: "T", eps: "0.5%" },
    ];
    const layer = el("g", {}, svg);
    const E = {};
    edgeDefs.forEach((d) => {
      const p = el("path", { class: "edge on" + (d.hot ? " red" : ""), "stroke-width": d.hot ? 9 : 4 }, layer);
      const [x1, y1] = N[d.a], [x2, y2] = N[d.b];
      const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
      const off = d.hot ? -78 : (y1 === y2 ? -26 : 34);
      text(svg, mx + (y1 === y2 ? 0 : (mx < 696 ? -84 : 84)), my + (y1 === y2 ? off : 8), "ε = " + d.eps, { "font-size": 20, "text-anchor": "middle", fill: d.hot ? C.red : C.muted });
      E[d.k] = Object.assign({ p }, d);
    });
    Object.keys(N).forEach((k) => {
      const grp = el("g", { class: "node", transform: `translate(${N[k][0]},${N[k][1]})` }, svg);
      el("circle", { r: 28 }, grp);
      text(grp, 0, 0, k === "S" ? "q0" : k === "T" ? "q3" : k === "a" ? "P1" : k === "b" ? "P2" : "P3");
      N[k].g = grp;
    });
    const stretchLbl = text(svg, 964, 70, "w 拉長約 10.7 倍", { "font-size": 24, "text-anchor": "middle", fill: C.red, opacity: 0, class: "lbl" });
    const sumLbl = text(svg, 696, 500, "A：Σw ≈ 0.058　　B：Σw ≈ 0.015　→ 改走 B", { "font-size": 24, "text-anchor": "middle", fill: C.green, opacity: 0 });
    function pathFor(d, amp) {
      const [x1, y1] = N[d.a], [x2, y2] = N[d.b];
      if (!d.hot || amp === 0) return `M${x1},${y1} L${x2},${y2}`;
      const n = 14, pts = [];
      for (let i = 0; i <= 120; i++) {
        const t = i / 120;
        const x = lerp(x1, x2, t);
        const env = Math.sin(Math.PI * t);
        pts.push(`${x.toFixed(1)},${(y1 + amp * env * Math.sin(2 * Math.PI * n * t)).toFixed(1)}`);
      }
      return "M" + pts.join(" L");
    }
    let amp = 0;
    const draw = (A) => edgeDefs.forEach((d) => E[d.k].p.setAttribute("d", pathFor(d, A)));
    draw(0);
    const fade = (e, o) => { e.style.transition = "opacity .4s"; e.setAttribute("opacity", o); };
    return {
      set(step, animate) {
        const target = step >= 2 ? 56 : 0, from = amp;
        amp = target;
        if (animate && from !== target) tween(1100, (t) => draw(lerp(from, target, t))); else draw(target);
        const pathA = ["Sa", "aT"], pathB = ["Sb", "bc", "cT"];
        pathA.forEach((k) => {
          cls(E[k].p, "blue", step === 1 || step === 2);
          cls(E[k].p, "dimmed", step >= 3);
        });
        pathB.forEach((k) => cls(E[k].p, "green", step >= 3));
        cls(E.aT.p, "red", !(step === 1 || step === 2));
        fade(stretchLbl, step >= 2 ? 1 : 0);
        fade(sumLbl, step >= 3 ? 1 : 0);
      },
    };
  }

  // ======================================================================
  // A9 超導對中性原子（第 23 頁）
  // ======================================================================
  function animAtoms(svg) {
    text(svg, 330, 50, "超導晶片：座位固定", { "font-size": 28, "text-anchor": "middle", class: "lbl" });
    text(svg, 1050, 50, "中性原子：原子可以搬", { "font-size": 28, "text-anchor": "middle", class: "lbl" });
    el("line", { x1: 696, y1: 30, x2: 696, y2: 540, stroke: C.line, "stroke-width": 2 }, svg);
    // left chain
    const seatX = [80, 205, 330, 455, 580], y = 260;
    const g = makeGraph(svg);
    seatX.forEach((x, i) => (g.nodes["s" + i] = { x, y }));
    for (let i = 0; i < 4; i++) g.edge("s" + i, "s" + (i + 1), "on");
    const labels = ["q0", "q1", "q2", "q3", "q5"];
    labels.forEach((q, i) => g.node("L" + q, seatX[i], y, q, 28));
    cls(g.nodes.Lq0.g, "hl-gold", true);
    cls(g.nodes.Lq5.g, "hl", true);
    const cL = text(svg, 330, 430, "", { "font-size": 30, "text-anchor": "middle", fill: C.muted });
    // right grid
    const gx = [820, 930, 1040, 1150, 1260], gy = [160, 260, 360];
    gx.forEach((x) => gy.forEach((yy) => el("circle", { cx: x, cy: yy, r: 7, fill: C.dim }, svg)));
    const ga = makeGraph(svg);
    ga.node("Rq5", 1260, 260, "q5", 28); cls(ga.nodes.Rq5.g, "hl", true);
    ga.node("Rq0", 820, 260, "q0", 28); cls(ga.nodes.Rq0.g, "hl-gold", true);
    const ring = el("circle", { cx: 820, cy: 260, r: 42, fill: "none", stroke: C.green, "stroke-width": 3, "stroke-dasharray": "6 6", opacity: 0 }, svg);
    const cR = text(svg, 1050, 430, "SWAP 0", { "font-size": 30, "text-anchor": "middle", fill: C.green });
    let token = 0;
    const leftLayout = (k) => { // k swaps done
      const order = ["Lq0", "Lq1", "Lq2", "Lq3"];
      const pos = { Lq0: k, Lq1: 0, Lq2: 1, Lq3: 2, Lq5: 4 };
      if (k === 0) Object.assign(pos, { Lq1: 1, Lq2: 2, Lq3: 3 });
      if (k === 1) Object.assign(pos, { Lq1: 0, Lq2: 2, Lq3: 3 });
      if (k === 2) Object.assign(pos, { Lq1: 0, Lq2: 1, Lq3: 3 });
      if (k === 3) Object.assign(pos, { Lq1: 0, Lq2: 1, Lq3: 2 });
      return pos;
    };
    function placeLeft(k, animate) {
      const pos = leftLayout(k);
      return Promise.all(Object.keys(pos).map((id) => g.move(id, seatX[pos[id]], y, animate, 500)));
    }
    return {
      async set(step, animate) {
        const my = ++token;
        if (step === 0 || !animate) {
          const k = step === 0 ? 0 : 3;
          placeLeft(k, false);
          cL.textContent = `SWAP ${k}  ·  額外 CNOT +${3 * k}`;
          ga.move("Rq0", step === 0 ? 820 : 1150, 260, false);
          ring.setAttribute("cx", step === 0 ? 820 : 1150);
          ring.setAttribute("opacity", step === 0 ? 0 : 1);
          return;
        }
        ring.setAttribute("opacity", 1);
        const right = (async () => {
          await tween(300, () => {});
          await tween(1600, (t) => {
            const x = lerp(820, 1150, t), yy = 260 - 70 * Math.sin(Math.PI * t);
            ga.nodes.Rq0.place(x, yy);
            ring.setAttribute("cx", x); ring.setAttribute("cy", yy);
          });
        })();
        for (let k = 1; k <= 3; k++) {
          if (my !== token) return;
          await placeLeft(k, true);
          cL.textContent = `SWAP ${k}  ·  額外 CNOT +${3 * k}`;
        }
        await right;
      },
    };
  }

  // ======================================================================
  // Deck controller
  // ======================================================================
  const stage = document.getElementById("stage");
  const slides = Array.from(document.querySelectorAll(".slide"));
  const progress = document.getElementById("progress");
  const notesPanel = document.getElementById("notes-panel");
  const notesBody = document.getElementById("notes-body");
  const notesTitle = document.getElementById("notes-title");

  const factories = {
    heavyhex: (s) => animHeavyHex(s.querySelector("#svg-heavyhex")),
    xorswap: (s) => animXorSwap(s.querySelector("#svg-xorswap")),
    swapchain: (s) => animSwapChain(s.querySelector("#svg-swapchain")),
    "bars-intro": (s) => animBars(s.querySelector("#bars-intro"), [
      { name: "原本的電路", small: "90 個 CNOT", value: 40.5, color: C.fg },
      { name: "BasicSwap 之後", small: "477 個 CNOT", value: 0.8, color: C.red, at: 1 },
      { name: "SABRE", small: "第 18 頁揭曉", placeholder: true },
    ]),
    "bars-detour": (s) => animBars(s.querySelector("#bars-detour"), [
      { name: "A：幾何最短", small: "2 個 SWAP，含一條 5.2% 的邊", value: 83.9, color: C.blue, at: 1 },
      { name: "B：繞道", small: "3 個 SWAP，全部 0.5%", value: 95.6, color: C.green, at: 1 },
    ]),
    "bars-final": (s) => animBars(s.querySelector("#bars-final"), [
      { name: "原本的電路", small: "90 個 CNOT", value: 40.5, color: C.fg },
      { name: "BasicSwap", small: "129 SWAP → 477 個 CNOT", value: 0.8, color: C.red },
      { name: "SABRE", small: "35 SWAP → 195 個 CNOT", value: 14.1, color: C.blue, at: 1 },
    ]),
    sabrestep: (s) => animSabreStep(s.querySelector("#svg-sabrestep")),
    tiebreak: (s) => animTieBreak(s.querySelector("#svg-tiebreak")),
    parallel: (s) => animParallel(s.querySelector("#svg-parallel")),
    bidir: (s) => animBidir(s.querySelector("#svg-bidir")),
    warp: (s) => animWarp(s.querySelector("#svg-warp")),
    atoms: (s) => animAtoms(s.querySelector("#svg-atoms")),
  };

  const state = slides.map((s) => ({
    max: Number(s.dataset.steps || 0),
    anim: s.dataset.anim && factories[s.dataset.anim] ? factories[s.dataset.anim](s) : null,
  }));

  let cur = 0, step = 0;

  function applyStep(i, st, animate) {
    const s = slides[i];
    s.querySelectorAll("[data-step]").forEach((e) => cls(e, "off", Number(e.dataset.step) > st));
    if (state[i].anim) state[i].anim.set(st, animate);
  }

  function show(i, st, animate) {
    cur = Math.max(0, Math.min(slides.length - 1, i));
    step = st;
    slides.forEach((s, j) => cls(s, "active", j === cur));
    applyStep(cur, step, animate);
    progress.style.width = ((cur + 1) / slides.length) * 100 + "%";
    const n = slides[cur].querySelector(".notes");
    notesTitle.textContent = `講稿 · 第 ${cur + 1} / ${slides.length} 頁 · 步驟 ${step} / ${state[cur].max}`;
    notesBody.textContent = n ? n.textContent : "";
    try { history.replaceState(null, "", "#" + (cur + 1)); } catch (e) { /* file:// may refuse */ }
  }

  function next() {
    if (step < state[cur].max) show(cur, step + 1, true);
    else if (cur < slides.length - 1) show(cur + 1, 0, false);
  }
  function prev() {
    if (step > 0) show(cur, step - 1, false);
    else if (cur > 0) show(cur - 1, state[cur - 1].max, false);
  }

  document.addEventListener("keydown", (e) => {
    if (["ArrowRight", "PageDown", " ", "Enter"].includes(e.key)) { e.preventDefault(); next(); }
    else if (["ArrowLeft", "PageUp", "Backspace"].includes(e.key)) { e.preventDefault(); prev(); }
    else if (e.key === "Home") show(0, 0, false);
    else if (e.key === "End") show(slides.length - 1, state[slides.length - 1].max, false);
    else if (e.key === "n" || e.key === "N") notesPanel.classList.toggle("open");
    else if (e.key === "f" || e.key === "F") {
      if (!document.fullscreenElement) document.documentElement.requestFullscreen?.().catch(() => {});
      else document.exitFullscreen?.();
    }
  });
  stage.addEventListener("click", next);

  function fit() {
    const s = Math.min(window.innerWidth / 1600, window.innerHeight / 900);
    stage.style.transform = `scale(${s})`;
  }
  window.addEventListener("resize", fit);
  fit();

  const start = parseInt((location.hash || "").replace("#", ""), 10);
  show(Number.isFinite(start) ? start - 1 : 0, 0, false);
})();
