import json
import math
from collections import defaultdict

from .analytics import SimulationAnalytics
from .engine import SimulationEngine

STRATEGY_ORDER = ("collector", "trader", "hoarder", "follower", "random")

STRATEGY_COLORS = {
    "collector": "#60A5FA",
    "trader": "#34D399",
    "hoarder": "#A78BFA",
    "follower": "#FBBF24",
    "random": "#94A3B8",
}

EVENT_COLORS = {
    "trade": "#60A5FA",
    "shop_buy": "#34D399",
    "steal_success": "#F87171",
    "steal_blocked": "#FBBF24",
}

EVENT_LABELS = {
    "trade": "Trade",
    "shop_buy": "Shop buy",
    "steal_success": "Steal",
    "steal_blocked": "Blocked",
}


def _compute_fixed_positions(
    agents_by_strategy: dict[str, list[int]],
) -> dict[int, tuple[float, float]]:
    """Assign permanent, non-overlapping radial sector coordinates per agent."""
    positions: dict[int, tuple[float, float]] = {}
    sector_count = len(STRATEGY_ORDER)
    sector_span = (2 * math.pi) / sector_count
    sector_gap = 0.24

    for s_idx, strategy in enumerate(STRATEGY_ORDER):
        agent_ids = sorted(agents_by_strategy.get(strategy, []))
        if not agent_ids:
            continue
        start_angle = -math.pi / 2 + s_idx * sector_span + sector_gap / 2
        usable_span = sector_span - sector_gap

        ring_capacities = [4, 6, 8, 10, 12, 14]
        ring_radii = [165, 232, 299, 366, 433, 500]
        cursor = 0
        for ring_idx, cap in enumerate(ring_capacities):
            if cursor >= len(agent_ids):
                break
            chunk = agent_ids[cursor:cursor + cap]
            cursor += len(chunk)
            radius = ring_radii[ring_idx]
            n = len(chunk)
            for i, agent_id in enumerate(chunk):
                t = 0.5 if n == 1 else i / (n - 1)
                angle = start_angle + t * usable_span
                positions[agent_id] = (
                    round(math.cos(angle) * radius, 2),
                    round(math.sin(angle) * radius, 2),
                )

    return positions


def build_graph_payload(
    simulation: SimulationEngine,
    max_events: int = 600,
) -> dict:
    """Build a JSON-serializable, fixed-layout network graph payload."""
    analytics = SimulationAnalytics(simulation)
    summaries = {row["agent_id"]: row for row in analytics.agent_summaries()}
    day = simulation.current_day

    trade_counts: dict[int, int] = defaultdict(int)
    for trade in simulation.trades:
        trade_counts[trade.buyer_id] += 1
        trade_counts[trade.seller_id] += 1

    agents_by_strategy: dict[str, list[int]] = defaultdict(list)
    for agent_id, agent in simulation.agents.items():
        agents_by_strategy[agent.strategy].append(agent_id)

    fixed_positions = _compute_fixed_positions(agents_by_strategy)
    wealth_values = [row["estimated_wealth"] for row in summaries.values()]
    max_wealth = max(wealth_values, default=1) or 1

    sector_count = len(STRATEGY_ORDER)
    sector_span = (2 * math.pi) / sector_count
    max_ring_per_strategy = 1
    for strategy in STRATEGY_ORDER:
        count = len(agents_by_strategy.get(strategy, []))
        if count > 18:
            max_ring_per_strategy = max(max_ring_per_strategy, 4)
        elif count > 10:
            max_ring_per_strategy = max(max_ring_per_strategy, 3)
        elif count > 4:
            max_ring_per_strategy = max(max_ring_per_strategy, 2)
    label_radius = 165 + (max_ring_per_strategy - 1) * 67 + 58

    sectors = []
    for s_idx, strategy in enumerate(STRATEGY_ORDER):
        mid_angle = -math.pi / 2 + (s_idx + 0.5) * sector_span
        sectors.append(
            {
                "strategy": strategy,
                "label": strategy.upper(),
                "color": STRATEGY_COLORS[strategy],
                "count": len(agents_by_strategy.get(strategy, [])),
                "x": round(math.cos(mid_angle) * label_radius, 2),
                "y": round(math.sin(mid_angle) * label_radius, 2),
            }
        )

    nodes: list[dict] = [
        {
            "id": "shop",
            "label": "Shop",
            "short_label": "SHOP",
            "kind": "shop",
            "strategy": "shop",
            "color": "#F59E0B",
            "x": 0.0,
            "y": 0.0,
            "size": 24,
            "cash": 0,
            "wealth": 0,
            "inventory_count": len(simulation.items),
            "inventory_preview": [],
            "locked": True,
            "trades": len(simulation.trades),
            "steals_won": 0,
            "steals_lost": 0,
            "passive_income": 0,
        }
    ]

    for agent_id in sorted(simulation.agents):
        agent = simulation.agents[agent_id]
        summary = summaries[agent_id]
        wealth = summary["estimated_wealth"]
        scaled_size = 11 + round((wealth / max_wealth) * 7)
        x, y = fixed_positions[agent_id]
        inv_preview = [
            f"{item['brainrot_name']} ({item['rarity']})"
            for item in summary["inventory"][:6]
        ]
        nodes.append(
            {
                "id": f"a_{agent_id}",
                "label": f"Agent {agent_id}",
                "short_label": str(agent_id),
                "kind": "agent",
                "agent_id": agent_id,
                "strategy": agent.strategy,
                "color": STRATEGY_COLORS.get(agent.strategy, "#94A3B8"),
                "x": x,
                "y": y,
                "size": scaled_size,
                "cash": agent.cash,
                "wealth": wealth,
                "inventory_count": summary["inventory_count"],
                "inventory_preview": inv_preview,
                "locked": agent.is_locked(day),
                "trades": trade_counts[agent_id],
                "steals_won": agent.steals_won,
                "steals_lost": agent.steals_lost,
                "passive_income": agent.passive_income_total,
            }
        )

    recent_events = simulation.events[-max_events:]
    edge_map: dict[tuple[str, str, str], dict] = {}
    for event in recent_events:
        source = f"a_{event.actor_id}"
        target = "shop" if event.target_id is None else f"a_{event.target_id}"
        if event.kind == "shop_buy":
            source, target = "shop", f"a_{event.actor_id}"
        key = (source, target, event.kind)
        if key not in edge_map:
            edge_map[key] = {
                "source": source,
                "target": target,
                "kind": event.kind,
                "kind_label": EVENT_LABELS.get(event.kind, event.kind),
                "color": EVENT_COLORS.get(event.kind, "#94A3B8"),
                "count": 0,
                "total_value": 0,
                "last_day": event.day,
                "last_item": event.brainrot_name or "",
            }
        entry = edge_map[key]
        entry["count"] += 1
        entry["total_value"] += event.value
        if event.day >= entry["last_day"]:
            entry["last_day"] = event.day
            if event.brainrot_name:
                entry["last_item"] = event.brainrot_name

    edges = sorted(
        edge_map.values(),
        key=lambda e: (e["last_day"], e["count"]),
        reverse=True,
    )

    shocks_payload = [
        {
            "day": s.day,
            "kind": s.kind,
            "label": s.label,
            "detail": s.detail,
        }
        for s in getattr(simulation, "shocks", [])[-8:]
    ]

    return {
        "day": day,
        "steal_mode": simulation.config.steal_mode,
        "outer_radius": label_radius + 26,
        "sectors": sectors,
        "nodes": nodes,
        "edges": edges,
        "shocks": shocks_payload,
    }


def render_obsidian_graph_html(payload: dict, height: int = 560) -> str:
    """Return a clean, accessible, fixed-layout interaction map component."""
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 100%; height: 100%; overflow: hidden;
    background: transparent; color: #E2E8F0;
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  #shell {{
    display: grid;
    grid-template-columns: 1fr 276px;
    grid-template-rows: auto 1fr auto;
    width: 100%; height: {height}px;
    background: #0F1622;
    border: 1px solid #1E293B;
    border-radius: 10px;
    overflow: hidden;
  }}
  .toolbar {{
    grid-column: 1 / -1;
    display: flex; align-items: center; justify-content: space-between;
    gap: 10px; flex-wrap: wrap;
    padding: 8px 12px;
    background: #0B111B;
    border-bottom: 1px solid #1E293B;
  }}
  .toolbar-group {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
  .toolbar input {{
    background: #111827; color: #F1F5F9; border: 1px solid #2A3649;
    border-radius: 6px; padding: 5px 9px; font-size: 12px; width: 158px;
  }}
  .toolbar select {{
    background: #111827; color: #E2E8F0; border: 1px solid #2A3649;
    border-radius: 6px; padding: 4px 8px; font-size: 12px; cursor: pointer;
  }}
  button.chip {{
    font: inherit; font-size: 11.5px; font-weight: 500;
    padding: 4px 10px; border-radius: 6px; cursor: pointer;
    border: 1px solid #2A3649; background: #111827; color: #94A3B8;
    transition: border-color 0.12s ease, color 0.12s ease, background 0.12s ease;
  }}
  button.chip:hover {{ border-color: #475569; color: #F1F5F9; }}
  button.chip:focus-visible, .toolbar input:focus-visible, .toolbar select:focus-visible {{
    outline: 2px solid #60A5FA; outline-offset: 1px;
  }}
  button.chip[aria-pressed="true"] {{ color: #0B111B; font-weight: 600; border-color: transparent; }}
  button.chip.trade[aria-pressed="true"] {{ background: #60A5FA; }}
  button.chip.shop_buy[aria-pressed="true"] {{ background: #34D399; }}
  button.chip.steal_success[aria-pressed="true"] {{ background: #F87171; }}
  button.chip.steal_blocked[aria-pressed="true"] {{ background: #FBBF24; }}
  .canvas-pane {{
    position: relative;
    background-color: #0F1622;
    background-image: radial-gradient(#1E293B 1px, transparent 1px);
    background-size: 24px 24px;
    min-width: 0; min-height: 0;
  }}
  canvas {{ display: block; width: 100%; height: 100%; cursor: grab; touch-action: none; }}
  canvas:active {{ cursor: grabbing; }}
  .inspector {{
    background: #0B111B;
    border-left: 1px solid #1E293B;
    padding: 14px;
    overflow-y: auto;
    font-size: 12px;
  }}
  .inspector h3 {{ font-size: 14px; font-weight: 700; color: #F8FAFC; margin-bottom: 6px; }}
  .inspector-sub {{ display: flex; align-items: center; gap: 6px; margin-bottom: 12px; flex-wrap: wrap; }}
  .tag {{
    font-size: 10.5px; font-weight: 600; padding: 2px 7px; border-radius: 4px;
    background: #1E293B; color: #CBD5E1; text-transform: uppercase; letter-spacing: 0.04em;
  }}
  .tag.locked {{ background: rgba(52, 211, 153, 0.14); color: #6EE7B7; }}
  .tag.open {{ background: rgba(248, 113, 113, 0.14); color: #FCA5A5; }}
  .stat-row {{
    display: flex; justify-content: space-between; padding: 5px 0;
    border-bottom: 1px solid #162032; color: #94A3B8;
  }}
  .stat-row strong {{ color: #F1F5F9; font-weight: 600; font-variant-numeric: tabular-nums; }}
  .sec-head {{
    margin-top: 12px; margin-bottom: 6px;
    font-size: 10.5px; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.06em; color: #64748B;
  }}
  .conn-list {{ list-style: none; display: flex; flex-direction: column; gap: 4px; }}
  .conn-item {{
    display: flex; justify-content: space-between; gap: 6px;
    padding: 5px 7px; border-radius: 5px; background: #111827;
    border-left: 2px solid #334155; font-size: 11.5px; color: #E2E8F0;
  }}
  .conn-meta {{ color: #94A3B8; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  .inv-list {{ list-style: none; display: flex; flex-direction: column; gap: 3px; color: #CBD5E1; font-size: 11.5px; }}
  .hint {{ color: #64748B; line-height: 1.45; margin-top: 10px; font-size: 11.5px; }}
  .footer {{
    grid-column: 1 / -1;
    display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
    padding: 6px 12px;
    background: #0B111B;
    border-top: 1px solid #1E293B;
    font-size: 11px; color: #94A3B8;
  }}
  .legend {{ display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }}
  .legend-item {{ display: inline-flex; align-items: center; gap: 5px; }}
  .dot {{ width: 7px; height: 7px; border-radius: 50%; display: inline-block; }}
  @media (max-width: 780px) {{
    #shell {{ grid-template-columns: 1fr; grid-template-rows: auto 1fr 180px auto; }}
    .inspector {{ border-left: none; border-top: 1px solid #1E293B; }}
  }}
</style>
</head>
<body>
<div id="shell" role="region" aria-label="Interaction network map">
  <div class="toolbar">
    <div class="toolbar-group">
      <input id="search" type="search" placeholder="Filter agent # or strategy" aria-label="Filter agents by number or strategy" />
      <button type="button" class="chip trade" data-kind="trade" aria-pressed="true">Trades</button>
      <button type="button" class="chip shop_buy" data-kind="shop_buy" aria-pressed="true">Shop</button>
      <button type="button" class="chip steal_success" data-kind="steal_success" aria-pressed="true">Steals</button>
      <button type="button" class="chip steal_blocked" data-kind="steal_blocked" aria-pressed="true">Blocked</button>
    </div>
    <div class="toolbar-group">
      <label for="edgeLimit" style="font-size:11px;color:#64748B;">Links</label>
      <select id="edgeLimit" aria-label="Maximum visible links">
        <option value="50" selected>Top 50</option>
        <option value="120">Top 120</option>
        <option value="9999">All</option>
      </select>
      <button type="button" class="chip" id="resetView">Reset view</button>
    </div>
  </div>

  <div class="canvas-pane">
    <canvas id="graph" aria-label="Fixed radial graph of shop and agents"></canvas>
  </div>

  <aside class="inspector" id="inspector" aria-live="polite"></aside>

  <div class="footer">
    <div class="legend">
      <span class="legend-item"><span class="dot" style="background:#F59E0B"></span>Shop</span>
      <span class="legend-item"><span class="dot" style="background:#60A5FA"></span>Collector</span>
      <span class="legend-item"><span class="dot" style="background:#34D399"></span>Trader</span>
      <span class="legend-item"><span class="dot" style="background:#A78BFA"></span>Hoarder</span>
      <span class="legend-item"><span class="dot" style="background:#FBBF24"></span>Follower</span>
      <span class="legend-item"><span class="dot" style="background:#94A3B8"></span>Random</span>
    </div>
    <span>Solid ring = locked · Dashed red = open · Fixed layout</span>
  </div>
</div>

<script>
const DATA = {data_json};
const canvas = document.getElementById("graph");
const ctx = canvas.getContext("2d");
const pane = canvas.parentElement;
const inspector = document.getElementById("inspector");
const searchInput = document.getElementById("search");
const edgeLimitSelect = document.getElementById("edgeLimit");
const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

let W = pane.clientWidth || 700;
let H = pane.clientHeight || 460;
const DPR = window.devicePixelRatio || 1;
let camX = 0, camY = 0, zoom = 1;

function fitView() {{
  const span = (DATA.outer_radius || 280) * 2.06;
  zoom = Math.max(0.42, Math.min(1.45, Math.min((W - 28) / span, (H - 28) / span)));
  camX = 0;
  camY = 0;
}}

function resize() {{
  W = pane.clientWidth || 700;
  H = pane.clientHeight || 460;
  canvas.width = W * DPR;
  canvas.height = H * DPR;
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  fitView();
}}
resize();
window.addEventListener("resize", resize);

const nodes = DATA.nodes;
const nodeById = Object.fromEntries(nodes.map(n => [n.id, n]));
const allEdges = DATA.edges
  .filter(e => nodeById[e.source] && nodeById[e.target])
  .map(e => ({{ ...e, s: nodeById[e.source], t: nodeById[e.target] }}));

const activeKinds = new Set(["trade", "shop_buy", "steal_success", "steal_blocked"]);
let edgeLimit = Number(edgeLimitSelect.value) || 50;
let hovered = null, selected = null, panning = false;
let lastMouse = {{ x: 0, y: 0 }};
let query = "";

function toWorld(mx, my) {{
  return {{ x: (mx - W / 2) / zoom + camX, y: (my - H / 2) / zoom + camY }};
}}

function findNode(mx, my) {{
  const p = toWorld(mx, my);
  for (let i = nodes.length - 1; i >= 0; i--) {{
    const n = nodes[i];
    const dx = p.x - n.x, dy = p.y - n.y;
    const hitR = n.size + 5;
    if (dx * dx + dy * dy <= hitR * hitR) return n;
  }}
  return null;
}}

function matchesQuery(n) {{
  if (!query) return true;
  return (
    n.label.toLowerCase().includes(query) ||
    n.short_label.toLowerCase() === query ||
    n.strategy.toLowerCase().includes(query)
  );
}}

function updateInspector(n) {{
  if (!n) {{
    const steals = allEdges.filter(e => e.kind === "steal_success").reduce((a, e) => a + e.count, 0);
    const blocked = allEdges.filter(e => e.kind === "steal_blocked").reduce((a, e) => a + e.count, 0);
    const shocks = DATA.shocks || [];
    const shocksHtml = shocks.length
      ? `<div class="sec-head">Recent shocks (${{shocks.length}})</div><ul class="conn-list">` +
        shocks.slice(-4).reverse().map(s =>
          `<li class="conn-item" style="border-left-color:#F59E0B"><span>D${{s.day}} · ${{s.label}}</span><span class="conn-meta">⚡</span></li>`
        ).join("") + `</ul>`
      : "";
    inspector.innerHTML = `
      <h3>Overview</h3>
      <div class="stat-row"><span>Day</span><strong>${{DATA.day}}</strong></div>
      <div class="stat-row"><span>Agents</span><strong>${{Math.max(0, nodes.length - 1)}}</strong></div>
      <div class="stat-row"><span>Unique links</span><strong>${{allEdges.length}}</strong></div>
      <div class="stat-row"><span>Steals (ok / blk)</span><strong>${{steals}} / ${{blocked}}</strong></div>
      <div class="stat-row"><span>Mode</span><strong>${{DATA.steal_mode ? "Steal" : "Classic"}}</strong></div>
      <div class="stat-row"><span>Shocks</span><strong>${{shocks.length}}</strong></div>
      ${{shocksHtml}}
      <p class="hint">
        Hover or select any node to trace its exact connections. Node coordinates stay fixed across ticks so movement patterns stay legible.
      </p>`;
    return;
  }}

  const stateTag = n.kind === "agent"
    ? (n.locked ? `<span class="tag locked">Locked</span>` : `<span class="tag open">Open</span>`)
    : `<span class="tag">Hub</span>`;

  const relEdges = allEdges
    .filter(e => e.s.id === n.id || e.t.id === n.id)
    .slice(0, 6);

  const relHtml = relEdges.length
    ? `<div class="sec-head">Connections</div><ul class="conn-list">` +
      relEdges.map(e => {{
        const other = e.s.id === n.id ? e.t : e.s;
        const dir = e.s.id === n.id ? "→" : "←";
        return `<li class="conn-item" style="border-left-color:${{e.color}}">
          <span>${{dir}} ${{other.label}} · ${{e.kind_label}}</span>
          <span class="conn-meta">${{e.count}}×</span>
        </li>`;
      }}).join("") + `</ul>`
    : `<p class="hint">No interactions recorded yet.</p>`;

  const invHtml = n.inventory_preview && n.inventory_preview.length
    ? `<div class="sec-head">Inventory (${{n.inventory_count}})</div><ul class="inv-list">` +
      n.inventory_preview.map(i => `<li>${{i}}</li>`).join("") + `</ul>`
    : `<div class="sec-head">Items: ${{n.inventory_count}}</div>`;

  inspector.innerHTML = `
    <h3>${{n.label}}</h3>
    <div class="inspector-sub">
      <span class="tag" style="color:${{n.color}}">${{n.strategy}}</span>${{stateTag}}
    </div>
    <div class="stat-row"><span>Cash</span><strong>${{n.cash.toLocaleString()}}</strong></div>
    <div class="stat-row"><span>Est. wealth</span><strong>${{n.wealth.toLocaleString()}}</strong></div>
    <div class="stat-row"><span>Trades</span><strong>${{n.trades}}</strong></div>
    <div class="stat-row"><span>Steals won / lost</span><strong>${{n.steals_won}} / ${{n.steals_lost}}</strong></div>
    <div class="stat-row"><span>Passive income</span><strong>${{n.passive_income.toLocaleString()}}</strong></div>
    ${{relHtml}}
    ${{invHtml}}
  `;
}}
updateInspector(null);

function drawEdge(e, tick, emphasized, alpha) {{
  const sx = e.s.x, sy = e.s.y, tx = e.t.x, ty = e.t.y;
  const dx = tx - sx, dy = ty - sy;
  const dist = Math.hypot(dx, dy) || 1;
  const curve = Math.min(34, dist * 0.14);
  const cx = (sx + tx) / 2 - (dy / dist) * curve;
  const cy = (sy + ty) / 2 + (dx / dist) * curve;

  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.strokeStyle = e.color;
  ctx.lineWidth = emphasized ? Math.min(3.2, 1.4 + Math.log1p(e.count) * 0.65) : 1.0;
  if (e.kind === "steal_blocked") ctx.setLineDash([5, 4]);
  ctx.beginPath();
  ctx.moveTo(sx, sy);
  ctx.quadraticCurveTo(cx, cy, tx, ty);
  ctx.stroke();

  if (emphasized && !reduceMotion) {{
    const speed = e.kind === "steal_success" ? 0.015 : 0.009;
    const t = ((tick * speed) + (e.count * 0.17)) % 1;
    const inv = 1 - t;
    const px = inv * inv * sx + 2 * inv * t * cx + t * t * tx;
    const py = inv * inv * sy + 2 * inv * t * cy + t * t * ty;
    ctx.setLineDash([]);
    ctx.globalAlpha = 1;
    ctx.fillStyle = e.color;
    ctx.beginPath();
    ctx.arc(px, py, 3, 0, Math.PI * 2);
    ctx.fill();
  }}
  ctx.restore();
}}

let tick = 0;
function draw() {{
  tick += 1;
  ctx.clearRect(0, 0, W, H);
  ctx.save();
  ctx.translate(W / 2, H / 2);
  ctx.scale(zoom, zoom);
  ctx.translate(-camX, -camY);

  // Clean hairline guide rings
  ctx.save();
  ctx.strokeStyle = "#1B2638";
  ctx.lineWidth = 1;
  for (const r of [165, 232, 299, 366, 433]) {{
    if (r < (DATA.outer_radius || 300) - 25) {{
      ctx.beginPath();
      ctx.arc(0, 0, r, 0, Math.PI * 2);
      ctx.stroke();
    }}
  }}
  ctx.restore();

  // Crisp sector headings
  for (const sec of DATA.sectors) {{
    if (sec.count === 0) continue;
    ctx.save();
    ctx.font = "700 10.5px -apple-system, BlinkMacSystemFont, sans-serif";
    ctx.fillStyle = sec.color;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(`${{sec.label}} (${{sec.count}})`, sec.x, sec.y);
    ctx.restore();
  }}

  const focus = hovered || selected;
  const connected = new Set();
  const visibleEdges = allEdges.filter(e => activeKinds.has(e.kind));
  const cappedEdges = focus ? visibleEdges : visibleEdges.slice(0, edgeLimit);

  if (focus) {{
    connected.add(focus.id);
    for (const e of visibleEdges) {{
      if (e.s.id === focus.id) connected.add(e.t.id);
      if (e.t.id === focus.id) connected.add(e.s.id);
    }}
  }}

  for (const e of cappedEdges) {{
    const isHit = focus && (e.s.id === focus.id || e.t.id === focus.id);
    if (focus) {{
      if (isHit) drawEdge(e, tick, true, 0.92);
    }} else {{
      const baseAlpha = edgeLimit <= 60 ? 0.28 : edgeLimit <= 150 ? 0.16 : 0.08;
      drawEdge(e, tick, false, baseAlpha);
    }}
  }}

  for (const n of nodes) {{
    const isMatch = matchesQuery(n);
    const isFocused = focus && focus.id === n.id;
    const isConnected = focus && connected.has(n.id);
    const dim = (focus && !isConnected) || !isMatch;

    ctx.save();
    ctx.globalAlpha = dim ? 0.18 : 1;

    // Non-color-only base status ring (solid green = locked, dashed red = open)
    if (n.kind === "agent" && DATA.steal_mode) {{
      ctx.strokeStyle = n.locked ? "#34D399" : "#F87171";
      ctx.lineWidth = n.locked ? 1.8 : 2.0;
      if (!n.locked) ctx.setLineDash([3, 2]);
      ctx.beginPath();
      ctx.arc(n.x, n.y, n.size + 3.2, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);
    }}

    ctx.fillStyle = n.color;
    ctx.beginPath();
    ctx.arc(n.x, n.y, n.size, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = isFocused ? "#FFFFFF" : "#0F1622";
    ctx.lineWidth = isFocused ? 2.4 : 1.5;
    ctx.stroke();

    ctx.fillStyle = "#0B111B";
    ctx.font = n.kind === "shop" ? "800 9px sans-serif" : "700 9.5px sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(n.short_label, n.x, n.y + 0.5);

    ctx.restore();
  }}

  ctx.restore();
  if (!reduceMotion || focus) requestAnimationFrame(draw);
}}
requestAnimationFrame(draw);

canvas.addEventListener("mousemove", e => {{
  const rect = canvas.getBoundingClientRect();
  const mx = e.clientX - rect.left, my = e.clientY - rect.top;
  if (panning) {{
    camX -= (mx - lastMouse.x) / zoom;
    camY -= (my - lastMouse.y) / zoom;
  }} else {{
    const nextHover = findNode(mx, my);
    if (nextHover !== hovered) {{
      hovered = nextHover;
      canvas.style.cursor = hovered ? "pointer" : "grab";
      if (!selected) updateInspector(hovered);
      if (reduceMotion) draw();
    }}
  }}
  lastMouse = {{ x: mx, y: my }};
}});

canvas.addEventListener("mousedown", e => {{
  const rect = canvas.getBoundingClientRect();
  const mx = e.clientX - rect.left, my = e.clientY - rect.top;
  lastMouse = {{ x: mx, y: my }};
  const hit = findNode(mx, my);
  if (hit) {{
    selected = hit;
    updateInspector(hit);
  }} else {{
    panning = true;
    selected = null;
    updateInspector(null);
  }}
  if (reduceMotion) draw();
}});

window.addEventListener("mouseup", () => {{ panning = false; }});

canvas.addEventListener("wheel", e => {{
  e.preventDefault();
  const factor = e.deltaY < 0 ? 1.1 : 0.9;
  zoom = Math.max(0.38, Math.min(3.2, zoom * factor));
  if (reduceMotion) draw();
}}, {{ passive: false }});

searchInput.addEventListener("input", () => {{
  query = searchInput.value.trim().toLowerCase();
  if (reduceMotion) draw();
}});

edgeLimitSelect.addEventListener("change", () => {{
  edgeLimit = Number(edgeLimitSelect.value) || 50;
  if (reduceMotion) draw();
}});

document.querySelectorAll("button.chip[data-kind]").forEach(el => {{
  el.addEventListener("click", () => {{
    const kind = el.dataset.kind;
    const pressed = el.getAttribute("aria-pressed") === "true";
    el.setAttribute("aria-pressed", String(!pressed));
    if (pressed) activeKinds.delete(kind);
    else activeKinds.add(kind);
    if (reduceMotion) draw();
  }});
}});

document.getElementById("resetView").addEventListener("click", () => {{
  fitView();
  if (reduceMotion) draw();
}});
</script>
</body>
</html>"""
