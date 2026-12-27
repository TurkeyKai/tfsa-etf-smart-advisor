const PILLAR_META = [
  { key: "momentum", label: "动量轮动" },
  { key: "trend", label: "趋势跟踪" },
  { key: "volatility_risk", label: "回撤风控" },
  { key: "mean_reversion", label: "逢低定投" },
  { key: "volume_flow", label: "量价资金" },
  { key: "sentiment", label: "宏观舆情" },
];

const DEFAULT_WEIGHTS = {
  momentum: 0.26,
  trend: 0.22,
  volatility_risk: 0.18,
  mean_reversion: 0.14,
  volume_flow: 0.10,
  sentiment: 0.10,
};

let appState = null;
let currentCategory = "ALL";
let selectedSymbol = null;
let currentWeights = { ...DEFAULT_WEIGHTS };

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => el.classList.add("hidden"), 3400);
}

function badgeClass(code) {
  switch (code) {
    case "STRONG_BUY": return "badge badge-strong-buy";
    case "BUY": return "badge badge-buy";
    case "SELL": return "badge badge-sell";
    case "STRONG_SELL": return "badge badge-strong-sell";
    default: return "badge badge-hold";
  }
}

function fmtCAD(val) {
  return `C$${Number(val).toFixed(2)}`;
}

function fmtPct(val) {
  const n = Number(val);
  const cls = n > 0 ? "text-emerald" : n < 0 ? "text-rose" : "";
  return `<span class="${cls}">${n >= 0 ? "+" : ""}${n.toFixed(2)}%</span>`;
}

function matchesCategory(etf, cat) {
  if (cat === "ALL") return true;
  if (cat === "全球配置") return etf.category === "全球配置";
  if (cat === "美股国际") return etf.category === "美股核心" || etf.category === "国际市场";
  if (cat === "加股红利") return etf.category === "加股核心" || etf.category === "高股息红利";
  if (cat === "债券避险") return etf.category === "债券避险";
  return true;
}

function getBudget() {
  const v = Number(document.getElementById("tfsaBudget")?.value || 7000);
  return Number.isFinite(v) && v > 0 ? v : 7000;
}

function renderSliders() {
  const host = document.getElementById("weightSliders");
  host.innerHTML = "";
  const sum = Object.values(currentWeights).reduce((a, b) => a + b, 0) || 1;
  PILLAR_META.forEach(({ key, label }) => {
    const val = currentWeights[key] ?? 0.15;
    const pct = Math.round((val / sum) * 100);
    const row = document.createElement("div");
    row.className = "slider-row";
    row.innerHTML = `
      <div class="slider-head">
        <span>${label}</span>
        <span id="wval-${key}">${pct}%</span>
      </div>
      <input type="range" min="0" max="50" step="2" value="${Math.round(val * 100)}" data-key="${key}" />
    `;
    row.querySelector("input").addEventListener("input", (e) => {
      currentWeights[key] = Number(e.target.value) / 100;
      const total = Object.values(currentWeights).reduce((a, b) => a + b, 0) || 1;
      PILLAR_META.forEach((p) => {
        const span = document.getElementById(`wval-${p.key}`);
        if (span) span.textContent = `${Math.round(((currentWeights[p.key] || 0) / total) * 100)}%`;
      });
    });
    host.appendChild(row);
  });
}

function renderDashboard() {
  if (!appState) return;
  document.getElementById("lastUpdated").textContent = `更新于 ${appState.updated_at}`;

  const allSignals = appState.signals || [];
  const catSignals = allSignals.filter((s) => matchesCategory(s, currentCategory));
  const budget = getBudget();

  // Market Regime KPI
  const reg = appState.regime || {};
  document.getElementById("kpiRegime").textContent = reg.label || "均衡定投";
  document.getElementById("kpiRegimeDesc").textContent = reg.desc || "";

  // Buy / Sell Counts
  const buys = catSignals.filter((s) => s.action_code === "STRONG_BUY" || s.action_code === "BUY");
  const sells = catSignals.filter((s) => s.action_code === "STRONG_SELL" || s.action_code === "SELL");
  document.getElementById("kpiBuyCount").textContent = `${buys.length} 只`;
  document.getElementById("kpiTopBuy").textContent = buys.length
    ? `首选: ${buys[0].symbol.replace(".TO", "")} ${buys[0].name} (${buys[0].alpha_score}分)`
    : "当前分类下建议观望/分批定投";

  const btStats = appState.backtest?.strategy_stats;
  document.getElementById("kpiSharpe").textContent = btStats ? btStats.sharpe.toFixed(2) : "--";
  document.getElementById("kpiAnnRet").textContent = btStats
    ? `年化 ${btStats.ann_return_pct >= 0 ? "+" : ""}${btStats.ann_return_pct}% | 最大回撤 ${btStats.max_drawdown_pct}%`
    : "等待历史数据";

  // Top Buy & Weak Cards
  renderMiniCards("topBuyCards", buys.slice(0, 3), true, budget);
  renderMiniCards("topSellCards", [...sells].reverse().slice(0, 3), false, budget);

  // Table
  renderTable(catSignals, budget);

  // Inspector
  if (!selectedSymbol || !catSignals.some((s) => s.symbol === selectedSymbol)) {
    selectedSymbol = catSignals[0]?.symbol || allSignals[0]?.symbol || null;
  }
  const activeEtf = allSignals.find((s) => s.symbol === selectedSymbol);
  if (activeEtf) renderInspector(activeEtf);

  renderBacktest(appState.backtest);
  renderNews(appState.news || []);
}

function renderMiniCards(containerId, items, isBuy, budget) {
  const el = document.getElementById(containerId);
  if (!items.length) {
    el.innerHTML = `<div class="mini-card"><div class="mini-name">当前分类暂无显著${isBuy ? "增配" : "规避"}信号</div></div>`;
    return;
  }
  el.innerHTML = items.map((s) => {
    const allocCad = Math.round((budget * (s.suggested_weight_pct || 0)) / 100);
    const estShares = s.close > 0 ? Math.floor(allocCad / s.close) : 0;
    return `
      <div class="mini-card" data-sym="${s.symbol}">
        <div class="mini-top">
          <span class="mini-sym">${s.symbol.replace(".TO", "")}</span>
          <span class="mini-score ${isBuy ? "text-emerald" : "text-rose"}">${s.alpha_score} 分</span>
        </div>
        <div class="mini-name">${s.name} · ${s.category}</div>
        <div class="mini-meta">
          <span>${fmtCAD(s.close)}</span>
          <span>${isBuy ? `约 C$${allocCad} (${estShares}股)` : `Z=${s.composite_z}`}</span>
        </div>
      </div>
    `;
  }).join("");
  el.querySelectorAll(".mini-card").forEach((card) => {
    card.addEventListener("click", () => {
      selectedSymbol = card.dataset.sym;
      renderDashboard();
      document.getElementById("inspectorPanel").scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
  });
}

function renderTable(signals, budget) {
  const q = (document.getElementById("searchInput").value || "").trim().toLowerCase();
  const filter = document.getElementById("actionFilter").value;

  const filtered = signals.filter((s) => {
    if (q && !`${s.symbol} ${s.name} ${s.category} ${s.note}`.toLowerCase().includes(q)) return false;
    if (filter === "BUY_ALL" && !["STRONG_BUY", "BUY"].includes(s.action_code)) return false;
    if (filter === "SELL_ALL" && !["STRONG_SELL", "SELL"].includes(s.action_code)) return false;
    if (filter === "HOLD" && s.action_code !== "HOLD") return false;
    return true;
  });

  const tbody = document.getElementById("signalTableBody");
  tbody.innerHTML = filtered.map((s) => {
    const barColor = s.alpha_score >= 62 ? "#10b981" : s.alpha_score <= 40 ? "#f43f5e" : "#38bdf8";
    const allocCad = Math.round((budget * (s.suggested_weight_pct || 0)) / 100);
    const estShares = s.close > 0 ? Math.floor(allocCad / s.close) : 0;
    const allocStr = s.suggested_weight_pct > 0
      ? `<strong>${s.suggested_weight_pct}%</strong> <span style="color:#64748b;font-size:11px">(C$${allocCad} / ${estShares}股)</span>`
      : "—";
    const dyStr = s.dividend_yield_pct != null ? `${s.dividend_yield_pct.toFixed(2)}%` : "—";
    const merStr = s.mer != null ? `${s.mer.toFixed(2)}%` : "—";
    return `
      <tr data-sym="${s.symbol}" class="${s.symbol === selectedSymbol ? "selected" : ""}">
        <td>#${s.rank}</td>
        <td class="sym-cell"><strong>${s.symbol.replace(".TO", "")} · ${s.name}</strong><span>${s.category} · ${s.risk_tier}</span></td>
        <td>${fmtCAD(s.close)}</td>
        <td>${fmtPct(s.day_change_pct)}</td>
        <td>
          <div class="alpha-bar-wrap">
            <div class="alpha-track"><div class="alpha-fill" style="width:${s.alpha_score}%;background:${barColor}"></div></div>
            <strong>${s.alpha_score}</strong>
          </div>
        </td>
        <td><span class="${badgeClass(s.action_code)}">${s.action}</span></td>
        <td>${allocStr}</td>
        <td style="font-size:11px;color:#94a3b8">${fmtCAD(s.dip_buy_zone)} / ${fmtCAD(s.take_profit_zone)}</td>
        <td style="font-size:11px"><span class="text-emerald">${dyStr}</span> / ${merStr}</td>
        <td>${s.sharpe_120d}</td>
      </tr>
    `;
  }).join("");

  tbody.querySelectorAll("tr").forEach((tr) => {
    tr.addEventListener("click", () => {
      selectedSymbol = tr.dataset.sym;
      renderDashboard();
    });
  });
}

function renderInspector(etf) {
  document.getElementById("inspTitle").textContent = `${etf.symbol} · ${etf.name} (${etf.category} · ${etf.risk_tier})`;
  document.getElementById("inspRationale").textContent = `${etf.note ? etf.note + " ｜ " : ""}${etf.rationale}`;
  document.getElementById("inspBadge").innerHTML = `<span class="${badgeClass(etf.action_code)}">${etf.action} · Alpha ${etf.alpha_score}</span>`;

  renderPriceChartSvg(etf);
  renderRadarSvg(etf.pillar_scores);

  const barsHost = document.getElementById("pillarBars");
  barsHost.innerHTML = PILLAR_META.map(({ key, label }) => {
    const sc = etf.pillar_scores[key] ?? 50;
    const z = etf.pillar_z[key] ?? 0;
    return `
      <div class="p-row">
        <span>${label}</span>
        <div class="p-track"><div class="p-fill" style="width:${sc}%"></div></div>
        <span style="text-align:right;color:#cbd5e1">${z >= 0 ? "+" : ""}${z.toFixed(2)}σ</span>
      </div>
    `;
  }).join("");
}

function renderPriceChartSvg(etf) {
  const host = document.getElementById("priceChartSvg");
  const hist = etf.history || [];
  if (hist.length < 2) {
    host.innerHTML = "<p style='color:#64748b;font-size:12px'>暂无足够历史行情</p>";
    return;
  }
  const W = 560, H = 220, padL = 48, padR = 14, padT = 14, padB = 26;
  const prices = hist.flatMap((d) => [d.close, d.ema20, d.ema60].filter((v) => v != null));
  prices.push(etf.dip_buy_zone, etf.take_profit_zone);
  const minP = Math.min(...prices) * 0.99;
  const maxP = Math.max(...prices) * 1.01;
  const span = maxP - minP || 1;
  const xAt = (i) => padL + (i / (hist.length - 1)) * (W - padL - padR);
  const yAt = (v) => padT + (1 - (v - minP) / span) * (H - padT - padB);

  const linePath = (getter) => {
    let d = "";
    hist.forEach((pt, i) => {
      const val = getter(pt);
      if (val == null) return;
      d += `${d ? "L" : "M"}${xAt(i).toFixed(1)},${yAt(val).toFixed(1)}`;
    });
    return d;
  };
  const closePath = linePath((p) => p.close);
  const areaPath = `${closePath} L${xAt(hist.length - 1).toFixed(1)},${(H - padB).toFixed(1)} L${xAt(0).toFixed(1)},${(H - padB).toFixed(1)} Z`;
  const dipY = yAt(etf.dip_buy_zone), tpY = yAt(etf.take_profit_zone);

  host.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}">
      <defs>
        <linearGradient id="priceGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.28"/>
          <stop offset="100%" stop-color="#38bdf8" stop-opacity="0.0"/>
        </linearGradient>
      </defs>
      <line x1="${padL}" y1="${tpY}" x2="${W - padR}" y2="${tpY}" stroke="#10b981" stroke-dasharray="4 4" stroke-width="1.2" opacity="0.8"/>
      <text x="${W - padR - 4}" y="${tpY - 4}" fill="#34d399" font-size="10" text-anchor="end">目标参考 ${fmtCAD(etf.take_profit_zone)}</text>
      <line x1="${padL}" y1="${dipY}" x2="${W - padR}" y2="${dipY}" stroke="#f43f5e" stroke-dasharray="4 4" stroke-width="1.2" opacity="0.8"/>
      <text x="${W - padR - 4}" y="${dipY + 11}" fill="#fb7185" font-size="10" text-anchor="end">逢低吸纳 ${fmtCAD(etf.dip_buy_zone)}</text>
      <path d="${areaPath}" fill="url(#priceGrad)"/>
      <path d="${linePath((p) => p.ema60)}" fill="none" stroke="#a78bfa" stroke-width="1.4" opacity="0.85"/>
      <path d="${linePath((p) => p.ema20)}" fill="none" stroke="#f59e0b" stroke-width="1.5" opacity="0.9"/>
      <path d="${closePath}" fill="none" stroke="#38bdf8" stroke-width="2.2"/>
      <text x="${padL - 6}" y="${padT + 8}" fill="#64748b" font-size="10" text-anchor="end">${maxP.toFixed(1)}</text>
      <text x="${padL - 6}" y="${H - padB}" fill="#64748b" font-size="10" text-anchor="end">${minP.toFixed(1)}</text>
      <text x="${padL}" y="${H - 8}" fill="#64748b" font-size="10">${hist[0].date}</text>
      <text x="${W - padR}" y="${H - 8}" fill="#64748b" font-size="10" text-anchor="end">${hist[hist.length - 1].date}</text>
    </svg>
  `;
}

function renderRadarSvg(scores) {
  const host = document.getElementById("radarChartSvg");
  const cx = 135, cy = 96, R = 70;
  const n = PILLAR_META.length;
  const pt = (i, frac) => {
    const ang = -Math.PI / 2 + (2 * Math.PI * i) / n;
    return [cx + R * frac * Math.cos(ang), cy + R * frac * Math.sin(ang)];
  };
  const rings = [0.33, 0.66, 1.0].map((f) => {
    const pts = Array.from({ length: n }, (_, i) => pt(i, f).join(",")).join(" ");
    return `<polygon points="${pts}" fill="none" stroke="rgba(148,163,184,0.18)" stroke-width="1"/>`;
  }).join("");
  const axes = PILLAR_META.map((p, i) => {
    const [x, y] = pt(i, 1);
    const [lx, ly] = pt(i, 1.25);
    return `
      <line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="rgba(148,163,184,0.18)"/>
      <text x="${lx}" y="${ly + 3}" fill="#94a3b8" font-size="10" text-anchor="middle">${p.label}</text>
    `;
  }).join("");
  const dataPts = PILLAR_META.map((p, i) => {
    const frac = Math.max(0.1, Math.min(1, (scores[p.key] ?? 50) / 100));
    return pt(i, frac).join(",");
  }).join(" ");

  host.innerHTML = `
    <svg viewBox="0 0 270 192" width="100%" height="180">
      ${rings}${axes}
      <polygon points="${dataPts}" fill="rgba(56,189,248,0.26)" stroke="#38bdf8" stroke-width="2"/>
    </svg>
  `;
}

function renderBacktest(bt) {
  const host = document.getElementById("backtestChartSvg");
  const metrics = document.getElementById("btMetrics");
  if (!bt || !bt.curve || bt.curve.length < 2) {
    host.innerHTML = "<p style='color:#64748b;font-size:12px'>暂无回测曲线</p>";
    metrics.innerHTML = "";
    return;
  }
  const curve = bt.curve;
  const W = 420, H = 160, padL = 40, padR = 12, padT = 12, padB = 22;
  const vals = curve.flatMap((c) => [c.strategy, c.benchmark]);
  const minV = Math.min(...vals) * 0.985, maxV = Math.max(...vals) * 1.015, span = maxV - minV || 1;
  const xAt = (i) => padL + (i / (curve.length - 1)) * (W - padL - padR);
  const yAt = (v) => padT + (1 - (v - minV) / span) * (H - padT - padB);
  const sPath = curve.map((c, i) => `${i ? "L" : "M"}${xAt(i).toFixed(1)},${yAt(c.strategy).toFixed(1)}`).join(" ");
  const bPath = curve.map((c, i) => `${i ? "L" : "M"}${xAt(i).toFixed(1)},${yAt(c.benchmark).toFixed(1)}`).join(" ");

  host.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}">
      <path d="${bPath}" fill="none" stroke="#64748b" stroke-width="1.5" stroke-dasharray="4 3"/>
      <path d="${sPath}" fill="none" stroke="#10b981" stroke-width="2.2"/>
      <text x="${padL - 5}" y="${padT + 8}" fill="#64748b" font-size="10" text-anchor="end">${maxV.toFixed(2)}</text>
      <text x="${padL - 5}" y="${H - padB}" fill="#64748b" font-size="10" text-anchor="end">${minV.toFixed(2)}</text>
      <text x="${padL}" y="${H - 6}" fill="#64748b" font-size="10">${curve[0].date}</text>
      <text x="${W - padR}" y="${H - 6}" fill="#34d399" font-size="10" text-anchor="end">轮动 ${curve[curve.length - 1].strategy.toFixed(2)}x | XEQT ${curve[curve.length - 1].benchmark.toFixed(2)}x</text>
    </svg>
  `;
  const st = bt.strategy_stats;
  metrics.innerHTML = `
    <div class="bt-chip"><span>轮动年化</span><strong class="${st.ann_return_pct >= 0 ? "text-emerald" : "text-rose"}">${st.ann_return_pct >= 0 ? "+" : ""}${st.ann_return_pct}%</strong></div>
    <div class="bt-chip"><span>夏普 / 卡玛</span><strong class="text-cyan">${st.sharpe} / ${st.calmar}</strong></div>
    <div class="bt-chip"><span>最大回撤</span><strong class="text-rose">${st.max_drawdown_pct}%</strong></div>
  `;
}

function renderNews(items) {
  const host = document.getElementById("newsFeed");
  const sent = Number(appState?.macro_sentiment || 0);
  document.getElementById("newsSub").textContent = `宏观舆情温度: ${sent >= 0 ? "+" : ""}${(sent * 100).toFixed(1)}（共 ${items.length} 条北美与 TSX 资讯）`;
  if (!items.length) {
    host.innerHTML = "<p style='color:#64748b;font-size:12px'>暂无新闻，点击右上角抓取最新行情与新闻</p>";
    return;
  }
  host.innerHTML = items.slice(0, 18).map((n) => {
    const cls = n.sentiment_label === "利好" ? "news-tag-pos" : n.sentiment_label === "利空" ? "news-tag-neg" : "news-tag-neu";
    return `
      <a class="news-item" href="${n.url}" target="_blank" rel="noopener">
        <div class="news-meta">
          <span>${n.symbol !== "MACRO" ? `[${n.symbol.replace(".TO", "")}] ` : ""}${n.source} · ${n.published_at}</span>
          <span class="${cls}">${n.sentiment_label} (${n.sentiment_score >= 0 ? "+" : ""}${n.sentiment_score})</span>
        </div>
        <div class="news-title">${n.title}</div>
      </a>
    `;
  }).join("");
}

async function loadState() {
  const res = await fetch("/api/state");
  appState = await res.json();
  if (appState.factor_weights) currentWeights = { ...appState.factor_weights };
  renderSliders();
  renderDashboard();
}

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    currentCategory = btn.dataset.cat;
    selectedSymbol = null;
    renderDashboard();
  });
});

document.getElementById("searchInput").addEventListener("input", () => renderDashboard());
document.getElementById("actionFilter").addEventListener("change", () => renderDashboard());
document.getElementById("tfsaBudget").addEventListener("input", () => renderDashboard());

document.getElementById("btnRefresh").addEventListener("click", async () => {
  const btn = document.getElementById("btnRefresh");
  btn.disabled = true;
  btn.textContent = "⏳ 正在抓取 21 只 TSX 免佣 ETF 行情与新闻...";
  try {
    const res = await fetch("/api/refresh", { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "刷新失败");
    appState = data.state;
    renderDashboard();
    showToast(`✅ RBC TFSA ETF 行情与新闻已更新 (${data.updated_at})`);
  } catch (err) {
    showToast(`❌ 刷新失败: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<span class="btn-icon">↻</span> 抓取最新行情与新闻`;
  }
});

document.getElementById("btnRecalc").addEventListener("click", async () => {
  const res = await fetch("/api/recalculate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ weights: currentWeights }),
  });
  const data = await res.json();
  if (res.ok) {
    appState = data.state;
    renderDashboard();
    showToast("⚡ 已按新权重实时重算 TFSA 免佣 ETF 排名与配置金额");
  }
});

document.getElementById("btnResetWeights").addEventListener("click", () => {
  currentWeights = { ...DEFAULT_WEIGHTS };
  renderSliders();
  document.getElementById("btnRecalc").click();
});

loadState();
