import json

from .catalog import BRAINROT_CATALOG
from .engine import STRATEGIES, SimulationConfig

STRATEGY_COLORS = {
    "collector": "#60A5FA",
    "trader": "#34D399",
    "hoarder": "#A78BFA",
    "follower": "#FBBF24",
    "random": "#94A3B8",
}


def build_arena_config(
    config: SimulationConfig | None = None,
    *,
    days_per_tick: int = 1,
    auto_start: bool = True,
    spectator_pick: dict | None = None,
    arena_nonce: int = 0,
) -> dict:
    """Build JSON-serializable initial config for the 60fps browser Live Arena."""
    cfg = config or SimulationConfig()
    catalog = [
        {
            "id": b.brainrot_id,
            "name": b.name,
            "rarity": b.rarity,
            "baseValue": b.base_value,
        }
        for b in BRAINROT_CATALOG[: cfg.type_count]
    ]
    return {
        "seed": cfg.seed,
        "population": max(2, min(80, cfg.population)),
        "startingCoins": max(0, cfg.starting_coins),
        "itemCount": max(0, cfg.item_count),
        "duration": max(10, min(300, cfg.duration)),
        "preferenceInterval": max(4, min(30, cfg.preference_interval)),
        "stealMode": bool(cfg.steal_mode),
        "speedMultiplier": max(1, min(8, int(days_per_tick))),
        "autoStart": bool(auto_start),
        "spectatorPick": spectator_pick,
        "arenaNonce": int(arena_nonce),
        "strategies": list(STRATEGIES),
        "strategyColors": STRATEGY_COLORS,
        "strategyMix": cfg.strategy_mix,
        "catalog": catalog,
    }


def render_live_arena_html(arena_config: dict, height: int = 756) -> str:
    """Return a 60fps Live Arena with Conveyor Outbidding, Carry+Slap, Weathers, Mutations, Rebirths & House Mode."""
    cfg_json = json.dumps(arena_config, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 100%; height: 100%; overflow: hidden;
    background: #0B0F14; color: #E2E8F0;
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
    -webkit-font-smoothing: antialiased;
    user-select: none;
  }}
  #app {{
    display: grid;
    grid-template-columns: 1fr 316px;
    grid-template-rows: auto 1fr auto;
    width: 100%; height: {height}px;
    background: #0F1622;
    border: 1px solid #1E293B;
    border-radius: 12px;
    overflow: hidden;
  }}
  .hud {{
    grid-column: 1 / -1;
    display: flex; align-items: center; justify-content: space-between;
    gap: 8px; flex-wrap: wrap;
    padding: 8px 14px;
    background: #0B111B;
    border-bottom: 1px solid #1E293B;
  }}
  .hud-group {{ display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }}
  .pill {{
    display: inline-flex; align-items: center; gap: 5px;
    padding: 4px 9px; border-radius: 6px;
    background: #111827; border: 1px solid #243044;
    font-size: 11.5px; color: #94A3B8;
    font-variant-numeric: tabular-nums;
  }}
  .pill strong {{ color: #F8FAFC; font-weight: 700; }}
  .pill.gold strong {{ color: #FBBF24; }}
  .pill.green strong {{ color: #34D399; }}
  .pill.red strong {{ color: #F87171; }}
  .pill.purple strong {{ color: #C4B5FD; }}
  .pill.cyan strong {{ color: #38BDF8; }}
  .energy-wrap {{
    display: inline-flex; align-items: center; gap: 6px;
    padding: 4px 9px; border-radius: 6px;
    background: #111827; border: 1px solid #243044;
    font-size: 11.5px; color: #94A3B8;
  }}
  .energy-bar {{
    width: 66px; height: 7px; border-radius: 99px;
    background: #1E293B; overflow: hidden;
  }}
  .energy-fill {{
    height: 100%; width: 60%;
    background: linear-gradient(90deg, #3B82F6, #A78BFA);
    transition: width 0.15s linear;
  }}
  button.btn {{
    font: inherit; font-size: 11.5px; font-weight: 600;
    padding: 5px 10px; border-radius: 6px; cursor: pointer;
    border: 1px solid #2A3649; background: #111827; color: #CBD5E1;
    transition: background 0.12s, border-color 0.12s, transform 0.08s;
  }}
  button.btn:hover:not(:disabled) {{ border-color: #475569; color: #FFFFFF; background: #182235; }}
  button.btn:active:not(:disabled) {{ transform: scale(0.97); }}
  button.btn:disabled {{ opacity: 0.38; cursor: not-allowed; }}
  button.btn.primary {{ background: #3B82F6; border-color: #3B82F6; color: #FFFFFF; }}
  button.btn.primary:hover:not(:disabled) {{ background: #2563EB; }}
  button.btn.active {{ background: #1D4ED8; border-color: #60A5FA; color: #FFFFFF; }}

  .stage {{
    position: relative;
    background-color: #0F1622;
    background-image: radial-gradient(#1B2638 1px, transparent 1px);
    background-size: 24px 24px;
    min-width: 0; min-height: 0;
    overflow: hidden;
    transition: box-shadow 0.25s ease;
  }}
  .stage.purge-active {{
    box-shadow: inset 0 0 0 2px rgba(248, 113, 113, 0.75), inset 0 0 46px rgba(248, 113, 113, 0.2);
  }}
  .stage.weather-blood {{
    box-shadow: inset 0 0 54px rgba(185, 28, 28, 0.28);
  }}
  .stage.weather-storm {{
    box-shadow: inset 0 0 44px rgba(56, 189, 248, 0.18);
  }}
  .stage.weather-meteor {{
    box-shadow: inset 0 0 44px rgba(167, 139, 250, 0.22);
  }}
  .stage.weather-taco {{
    box-shadow: inset 0 0 44px rgba(251, 191, 36, 0.2);
  }}
  canvas {{ display: block; width: 100%; height: 100%; cursor: pointer; }}
  .banner-toast {{
    position: absolute; top: 12px; left: 50%; transform: translateX(-50%);
    padding: 6px 14px; border-radius: 99px;
    background: rgba(11, 17, 27, 0.94);
    border: 1px solid #334155;
    font-size: 12px; font-weight: 700; color: #F8FAFC;
    pointer-events: none; opacity: 0; transition: opacity 0.2s ease;
    white-space: nowrap;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.5);
  }}
  .banner-toast.show {{ opacity: 1; }}
  .banner-toast.red {{ border-color: #F87171; color: #FCA5A5; }}
  .banner-toast.gold {{ border-color: #FBBF24; color: #FDE68A; }}
  .banner-toast.purple {{ border-color: #A78BFA; color: #DDD6FE; }}
  .banner-toast.green {{ border-color: #34D399; color: #6EE7B7; }}
  .banner-toast.cyan {{ border-color: #38BDF8; color: #BAE6FD; }}

  .overlay {{
    position: absolute; inset: 0;
    background: rgba(9, 13, 20, 0.85);
    backdrop-filter: blur(4px);
    display: none; align-items: center; justify-content: center;
    padding: 20px; z-index: 10;
  }}
  .overlay.show {{ display: flex; }}
  .modal {{
    width: 100%; max-width: 410px;
    background: #111827; border: 1px solid #2A3649;
    border-radius: 12px; padding: 20px;
    box-shadow: 0 20px 50px rgba(0, 0, 0, 0.6);
  }}
  .modal h2 {{ font-size: 18px; color: #F8FAFC; margin-bottom: 4px; }}
  .modal .sub {{ font-size: 12.5px; color: #94A3B8; margin-bottom: 14px; }}
  .modal-row {{
    display: flex; justify-content: space-between; padding: 7px 0;
    border-bottom: 1px solid #1E293B; font-size: 13px; color: #CBD5E1;
  }}
  .modal-row strong {{ color: #F8FAFC; font-variant-numeric: tabular-nums; }}
  .modal-row.pos strong {{ color: #34D399; }}
  .modal-row.neg strong {{ color: #F87171; }}
  .modal-actions {{ display: flex; gap: 8px; margin-top: 16px; }}
  .modal-actions button {{ flex: 1; padding: 8px 12px; }}

  .side {{
    background: #0B111B;
    border-left: 1px solid #1E293B;
    display: flex; flex-direction: column;
    min-height: 0;
  }}
  .side-tabs {{
    display: grid; grid-template-columns: 1fr 1fr 1fr;
    border-bottom: 1px solid #1E293B;
  }}
  .side-tab {{
    padding: 9px 6px; text-align: center; cursor: pointer;
    font-size: 11px; font-weight: 700; color: #64748B;
    background: transparent; border: none; border-bottom: 2px solid transparent;
    text-transform: uppercase; letter-spacing: 0.05em;
  }}
  .side-tab.active {{ color: #F8FAFC; border-bottom-color: #3B82F6; background: #111827; }}
  .side-body {{
    flex: 1; overflow-y: auto; padding: 12px;
    display: flex; flex-direction: column; gap: 11px;
    font-size: 12px;
  }}
  .sec-label {{
    font-size: 10.5px; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.06em; color: #64748B; margin-bottom: 5px;
    display: flex; justify-content: space-between; align-items: center;
  }}
  .lb-list {{ list-style: none; display: flex; flex-direction: column; gap: 4px; }}
  .lb-row {{
    display: flex; align-items: center; justify-content: space-between; gap: 6px;
    padding: 6px 8px; border-radius: 6px;
    background: #111827; border: 1px solid #1B2638;
    cursor: pointer; transition: border-color 0.12s;
  }}
  .lb-row:hover {{ border-color: #3B82F6; }}
  .lb-row.king {{ border-color: rgba(251, 191, 36, 0.55); background: rgba(251, 191, 36, 0.06); }}
  .lb-left {{ display: flex; align-items: center; gap: 6px; min-width: 0; }}
  .lb-rank {{ font-weight: 800; width: 18px; color: #94A3B8; font-variant-numeric: tabular-nums; }}
  .lb-row.king .lb-rank {{ color: #FBBF24; }}
  .lb-dot {{ width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }}
  .lb-name {{ font-weight: 600; color: #F1F5F9; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .lb-meta {{ font-size: 11px; color: #94A3B8; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  .badge {{
    font-size: 9.5px; font-weight: 700; padding: 1px 5px; border-radius: 4px;
    background: #1E293B; color: #CBD5E1;
  }}
  .badge.gold {{ background: rgba(251, 191, 36, 0.18); color: #FCD34D; }}
  .badge.cyan {{ background: rgba(56, 189, 248, 0.18); color: #7DD3FC; }}

  .feed {{ list-style: none; display: flex; flex-direction: column; gap: 4px; }}
  .feed-item {{
    padding: 5px 8px; border-radius: 5px; background: #111827;
    border-left: 2.5px solid #334155; font-size: 11.3px; line-height: 1.35;
    color: #CBD5E1;
  }}
  .feed-item.steal {{ border-left-color: #F87171; }}
  .feed-item.slap {{ border-left-color: #38BDF8; background: rgba(56, 189, 248, 0.08); }}
  .feed-item.vendetta {{ border-left-color: #A78BFA; background: rgba(167, 139, 250, 0.09); }}
  .feed-item.bounty {{ border-left-color: #FBBF24; background: rgba(251, 191, 36, 0.09); }}
  .feed-item.shock {{ border-left-color: #34D399; background: rgba(52, 211, 153, 0.08); }}
  .feed-item.ritual {{ border-left-color: #E879F9; background: rgba(232, 121, 249, 0.12); color: #FAE8FF; }}
  .feed-item.mythic {{ border-left-color: #F59E0B; background: rgba(245, 158, 11, 0.12); color: #FEF3C7; }}

  .card {{
    background: #111827; border: 1px solid #1E293B;
    border-radius: 8px; padding: 10px;
  }}
  .bet-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5px; margin-top: 6px; }}
  .bet-opt {{
    padding: 6px 7px; border-radius: 6px; cursor: pointer;
    border: 1px solid #243044; background: #0B111B; color: #CBD5E1;
    font-size: 11px; font-weight: 600; text-align: left;
    display: flex; justify-content: space-between; align-items: center;
  }}
  .bet-opt:hover {{ border-color: #475569; }}
  .bet-opt.selected {{ border-color: #3B82F6; background: rgba(59, 130, 246, 0.16); color: #FFFFFF; }}
  .bet-odds {{ color: #34D399; font-size: 10.5px; font-weight: 700; }}
  .stake-row {{ display: flex; gap: 5px; margin-top: 8px; }}
  .stake-row button {{ flex: 1; }}
  .slider-row {{ display: flex; align-items: center; gap: 8px; margin-top: 6px; }}
  .slider-row input[type=range] {{ flex: 1; accent-color: #3B82F6; }}

  .dock {{
    grid-column: 1 / -1;
    display: flex; align-items: center; justify-content: space-between;
    gap: 8px; flex-wrap: wrap;
    padding: 8px 14px;
    background: #0B111B;
    border-top: 1px solid #1E293B;
  }}
  .powers {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
  button.power {{
    font: inherit; font-size: 11.3px; font-weight: 700;
    padding: 6px 10px; border-radius: 7px; cursor: pointer;
    border: 1px solid #2A3649; background: #111827; color: #E2E8F0;
    display: inline-flex; align-items: center; gap: 5px;
    transition: transform 0.08s, border-color 0.12s, background 0.12s;
  }}
  button.power:hover:not(:disabled) {{ transform: translateY(-1px); background: #182235; }}
  button.power:disabled {{ opacity: 0.35; cursor: not-allowed; }}
  button.power.purge {{ border-color: rgba(248, 113, 113, 0.5); color: #FCA5A5; }}
  button.power.bounty {{ border-color: rgba(251, 191, 36, 0.5); color: #FDE68A; }}
  button.power.drop {{ border-color: rgba(52, 211, 153, 0.5); color: #6EE7B7; }}
  button.power.weather {{ border-color: rgba(56, 189, 248, 0.5); color: #7DD3FC; }}
  button.power.stim {{ border-color: rgba(96, 165, 250, 0.5); color: #93C5FD; }}
  button.power.crash {{ border-color: rgba(167, 139, 250, 0.5); color: #DDD6FE; }}
  .cost {{ font-size: 10px; opacity: 0.75; font-weight: 600; }}
  .legend {{ display: flex; align-items: center; gap: 9px; font-size: 10.8px; color: #94A3B8; flex-wrap: wrap; }}
  .leg-item {{ display: inline-flex; align-items: center; gap: 4px; }}
  .dot {{ width: 7px; height: 7px; border-radius: 50%; display: inline-block; }}

  @media (max-width: 820px) {{
    #app {{ grid-template-columns: 1fr; grid-template-rows: auto 1fr 220px auto; }}
    .side {{ border-left: none; border-top: 1px solid #1E293B; }}
  }}
</style>
</head>
<body>
<div id="app">
  <div class="hud">
    <div class="hud-group">
      <button type="button" class="btn primary" id="btnPlay">Pause</button>
      <button type="button" class="btn" id="btnSpeed">1×</button>
      <button type="button" class="btn" id="btnNewRound">New Round</button>
      <button type="button" class="btn active" id="btnAutoChaos">Auto Chaos: ON</button>
      <button type="button" class="btn" id="btnSound">Sound: OFF</button>
    </div>
    <div class="hud-group">
      <div class="pill cyan">Weather <strong id="valWeather">Clear</strong></div>
      <div class="pill purple">Mythic <strong id="valMythic">12s</strong></div>
      <div class="pill">Time <strong id="valTimer">60.0s</strong></div>
      <div class="pill gold">Bank <strong id="valBank">500</strong></div>
      <div class="pill green">Rake <strong id="valRake">+0</strong></div>
      <div class="energy-wrap">
        <span>Chaos</span>
        <div class="energy-bar"><div class="energy-fill" id="energyFill"></div></div>
        <strong id="valEnergy" style="color:#F8FAFC;font-variant-numeric:tabular-nums;">60</strong>
      </div>
    </div>
  </div>

  <div class="stage" id="stage">
    <canvas id="arena"></canvas>
    <div class="banner-toast" id="toast"></div>
    <div class="overlay" id="overlay">
      <div class="modal">
        <h2 id="modalTitle">Round Complete</h2>
        <div class="sub" id="modalSub">60-second market chaos settled.</div>
        <div id="modalBody"></div>
        <div class="modal-actions">
          <button type="button" class="btn primary" id="btnNextRound">Next Round</button>
          <button type="button" class="btn" id="btnEndless">Keep Watching</button>
        </div>
      </div>
    </div>
  </div>

  <aside class="side">
    <div class="side-tabs">
      <button type="button" class="side-tab active" data-tab="live">Live</button>
      <button type="button" class="side-tab" data-tab="house">House</button>
      <button type="button" class="side-tab" data-tab="agent">Inspect</button>
    </div>
    <div class="side-body" id="sideBody"></div>
  </aside>

  <div class="dock">
    <div class="powers">
      <button type="button" class="power purge" id="pwPurge">⚡ Purge <span class="cost">35</span></button>
      <button type="button" class="power weather" id="pwWeather">⛈ Admin Weather <span class="cost">25</span></button>
      <button type="button" class="power drop" id="pwDrop">💎 Mythic Drop <span class="cost">30</span></button>
      <button type="button" class="power bounty" id="pwBounty">🎯 2× Bounty <span class="cost">20</span></button>
      <button type="button" class="power stim" id="pwStim">📈 Stimulus <span class="cost">20</span></button>
      <button type="button" class="power crash" id="pwCrash">💥 Crash <span class="cost">30</span></button>
    </div>
    <div class="legend">
      <span class="leg-item"><span class="dot" style="background:#34D399"></span>Conveyor</span>
      <span class="leg-item"><span class="dot" style="background:#F87171"></span>Carry Heist</span>
      <span class="leg-item"><span class="dot" style="background:#38BDF8"></span>Slap Rescue</span>
      <span class="leg-item"><span class="dot" style="background:#A78BFA"></span>Vendetta</span>
      <span class="leg-item"><span class="dot" style="background:#E879F9"></span>Ritual</span>
    </div>
  </div>
</div>

<script>
const CFG = {cfg_json};
const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Authentic Steal a Brainrot + Grow a Garden mutation/trait tables
const MUTATIONS = [
  {{ name: "Normal", mult: 1.0, color: "#CBD5E1" }},
  {{ name: "Gold", mult: 1.25, color: "#FCD34D" }},
  {{ name: "Diamond", mult: 1.5, color: "#67E8F9" }},
  {{ name: "Bloodrot", mult: 2.0, color: "#F87171" }},
  {{ name: "Candy", mult: 4.0, color: "#F472B6" }},
  {{ name: "Galaxy", mult: 7.0, color: "#C084FC" }},
  {{ name: "Cursed", mult: 9.0, color: "#FB7185" }},
  {{ name: "Rainbow", mult: 10.0, color: "#FBBF24" }},
];

const TRAITS = {{
  Rain: {{ name: "Rain", mult: 2.5, color: "#60A5FA" }},
  Taco: {{ name: "Taco", mult: 3.0, color: "#FBBF24" }},
  Starfall: {{ name: "Starfall", mult: 3.5, color: "#C4B5FD" }},
  Galactic: {{ name: "Galactic", mult: 4.0, color: "#E879F9" }},
  Shocked: {{ name: "Shocked", mult: 6.0, color: "#38BDF8" }},
  Sleepy: {{ name: "Sleepy", mult: 0.5, color: "#94A3B8" }},
}};

const WEATHERS = [
  {{ id: "clear", label: "Clear", cls: "", duration: 10 }},
  {{ id: "rain", label: "🌧 Rain", cls: "weather-storm", trait: "Rain", duration: 12 }},
  {{ id: "storm", label: "⛈ Storm", cls: "weather-storm", trait: "Shocked", duration: 12 }},
  {{ id: "meteor", label: "☄️ Meteor", cls: "weather-meteor", trait: "Starfall", duration: 12 }},
  {{ id: "blood", label: "🩸 Blood Moon", cls: "weather-blood", mut: "Bloodrot", duration: 12 }},
  {{ id: "taco", label: "🌮 Taco Storm", cls: "weather-taco", trait: "Taco", duration: 11 }},
];

function makeRng(seed) {{
  let a = seed >>> 0;
  return function() {{
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }};
}}

// Procedural Web Audio SFX
let audioCtx = null;
let soundEnabled = false;
function playSfx(type) {{
  if (!soundEnabled) return;
  try {{
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const now = audioCtx.currentTime;
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.connect(gain); gain.connect(audioCtx.destination);
    if (type === "steal") {{
      osc.type = "sawtooth";
      osc.frequency.setValueAtTime(520, now);
      osc.frequency.exponentialRampToValueAtTime(140, now + 0.14);
      gain.gain.setValueAtTime(0.055, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.15);
      osc.start(now); osc.stop(now + 0.15);
    }} else if (type === "slap") {{
      osc.type = "triangle";
      osc.frequency.setValueAtTime(780, now);
      osc.frequency.exponentialRampToValueAtTime(220, now + 0.09);
      gain.gain.setValueAtTime(0.07, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.1);
      osc.start(now); osc.stop(now + 0.1);
    }} else if (type === "ritual" || type === "rebirth") {{
      osc.type = "sine";
      osc.frequency.setValueAtTime(440, now);
      osc.frequency.exponentialRampToValueAtTime(1046, now + 0.28);
      gain.gain.setValueAtTime(0.065, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.3);
      osc.start(now); osc.stop(now + 0.3);
    }} else if (type === "purge") {{
      osc.type = "triangle";
      osc.frequency.setValueAtTime(190, now);
      osc.frequency.linearRampToValueAtTime(95, now + 0.32);
      gain.gain.setValueAtTime(0.085, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.34);
      osc.start(now); osc.stop(now + 0.34);
    }} else {{
      osc.type = "sine";
      osc.frequency.setValueAtTime(587, now);
      osc.frequency.setValueAtTime(880, now + 0.08);
      gain.gain.setValueAtTime(0.05, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.18);
      osc.start(now); osc.stop(now + 0.18);
    }}
  }} catch (_) {{}}
}}

// Persistent House state
let houseBankroll = 500;
let roundNumber = 1;
let activeTab = "live";
let selectedAgentId = null;

// Per-round state
let rng = makeRng(CFG.seed + 1);
let agents = [];
let agentMap = {{}};
let projectiles = [];
let deliveries = [];   // 1.1 Conveyor deliveries with live outbidding
let carries = [];      // 1.2 Two-phase slow carries with Slap rescue
let rituals = [];      // 1.4 3-agent luminous ritual triangles
let lightningBolts = [];
let weatherParticles = [];
let rings = [];
let floats = [];
let feed = [];

let running = true;
let speed = 1;
let autoChaos = true;
let endlessMode = false;
let roundTimeLeft = 60.0;
let chaosEnergy = 60;
let shopTaxPct = 5;
let roundRake = 0;
let totalHeists = 0;
let totalSlaps = 0;
let totalHijacks = 0;
let totalRebirths = 0;
let totalRituals = 0;
let totalTrades = 0;
let totalVendettas = 0;
let dethroneCount = 0;
let purgeTimer = 0;
let kingpinId = null;
let kingpinBounty = 60;

let currentWeather = WEATHERS[0];
let weatherTimer = 9.0;
let mythicCountdown = 12.0;
let conveyorCooldown = 1.6;
let ritualCooldown = 8.0;
let simAccum = 0;
let shakeMag = 0;
let toastTimer = 0;

let activeBet = null;
let selectedBetChoice = {{ type: "strategy", target: "trader", label: "Trader wins", odds: 2.5 }};
let selectedStake = 100;
let outerRadius = 290;
let sectors = [];

function showToast(msg, tone = "") {{
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = "banner-toast show " + tone;
  toastTimer = 2.6;
}}

function pushFeed(text, cls = "") {{
  feed.unshift({{ text, cls }});
  if (feed.length > 26) feed.pop();
}}

// --- Economy & Multiplier Math (authentic Steal a Brainrot rules) ---
function baseRarityRate(rarity) {{
  if (rarity === "Mythic") return 40;
  if (rarity === "Legendary") return 20;
  if (rarity === "Epic") return 10;
  if (rarity === "Rare") return 5;
  return 2;
}}

function itemEffectiveRate(item) {{
  const base = baseRarityRate(item.rarity);
  const mutMult = item.mutation ? item.mutation.mult : 1.0;
  // Traits stack multiplicatively, descending order with -1x penalty per additional trait
  const sortedTraits = [...(item.traits || [])].sort((a, b) => b.mult - a.mult);
  let traitMult = 1.0;
  sortedTraits.forEach((tr, idx) => {{
    if (tr.mult < 1) {{
      traitMult *= tr.mult; // Sleepy 0.5x penalty
    }} else {{
      traitMult *= Math.max(1.0, tr.mult - idx);
    }}
  }});
  return Math.max(1, Math.round(base * mutMult * traitMult));
}}

function itemEffectiveValue(item) {{
  return Math.max(5, Math.round(item.baseValue * (item.mutation ? item.mutation.mult : 1) * (1 + (item.traits?.length || 0) * 0.45)));
}}

function agentPassiveRate(a) {{
  let sum = 0;
  for (const it of a.items) sum += itemEffectiveRate(it);
  return Math.round(sum * (1 + a.rebirths));
}}

function agentWealth(a) {{
  let inv = 0;
  for (const it of a.items) inv += itemEffectiveValue(it);
  return Math.round(a.cash + inv);
}}

function rebirthCost(rebirths) {{
  return Math.round(900 * Math.pow(2.35, rebirths));
}}

function rollMutation(boosted = false) {{
  const r = rng();
  if (boosted) {{
    if (r < 0.08) return MUTATIONS[7]; // Rainbow 10x
    if (r < 0.22) return MUTATIONS[5]; // Galaxy 7x
    if (r < 0.42) return MUTATIONS[4]; // Candy 4x
    if (r < 0.72) return MUTATIONS[2]; // Diamond 1.5x
    return MUTATIONS[1]; // Gold 1.25x
  }}
  if (r < 0.025) return MUTATIONS[7]; // Rainbow 10x
  if (r < 0.07) return MUTATIONS[2];  // Diamond 1.5x
  if (r < 0.18) return MUTATIONS[1];  // Gold 1.25x
  return MUTATIONS[0];                // Normal 1x
}}

function makeItem(catalogEntry, mutation = null, traits = []) {{
  return {{
    name: catalogEntry.name,
    rarity: catalogEntry.rarity,
    baseValue: catalogEntry.baseValue,
    mutation: mutation || MUTATIONS[0],
    traits: [...traits],
  }};
}}

function addItemWithSlotLimit(agent, item) {{
  if (agent.items.length < agent.maxSlots) {{
    agent.items.push(item);
    return true;
  }}
  // Replace lowest-rate unit if incoming is stronger (sell junk for cash!)
  let worstIdx = 0;
  for (let i = 1; i < agent.items.length; i++) {{
    if (itemEffectiveRate(agent.items[i]) < itemEffectiveRate(agent.items[worstIdx])) worstIdx = i;
  }}
  if (itemEffectiveRate(item) > itemEffectiveRate(agent.items[worstIdx])) {{
    const sold = agent.items.splice(worstIdx, 1)[0];
    agent.cash += Math.round(itemEffectiveValue(sold) * 0.6);
    agent.items.push(item);
    return true;
  }}
  return false;
}}

function computeFixedLayout(agentList) {{
  const byStrat = {{}};
  for (const s of CFG.strategies) byStrat[s] = [];
  for (const a of agentList) byStrat[a.strategy].push(a);

  const sectorCount = CFG.strategies.length;
  const sectorSpan = (Math.PI * 2) / sectorCount;
  const sectorGap = 0.24;
  const ringCaps = [4, 6, 8, 10, 12];
  const ringRadii = [148, 206, 264, 322, 380];
  let maxRing = 1;

  for (let sIdx = 0; sIdx < sectorCount; sIdx++) {{
    const strat = CFG.strategies[sIdx];
    const list = byStrat[strat];
    if (!list.length) continue;
    const startAngle = -Math.PI / 2 + sIdx * sectorSpan + sectorGap / 2;
    const usable = sectorSpan - sectorGap;
    let cursor = 0;
    for (let rIdx = 0; rIdx < ringCaps.length && cursor < list.length; rIdx++) {{
      const chunk = list.slice(cursor, cursor + ringCaps[rIdx]);
      cursor += chunk.length;
      maxRing = Math.max(maxRing, rIdx + 1);
      const radius = ringRadii[rIdx];
      const n = chunk.length;
      for (let i = 0; i < n; i++) {{
        const t = n === 1 ? 0.5 : i / (n - 1);
        const angle = startAngle + t * usable;
        chunk[i].x = Math.cos(angle) * radius;
        chunk[i].y = Math.sin(angle) * radius;
      }}
    }}
  }}

  const labelRadius = ringRadii[maxRing - 1] + 46;
  outerRadius = labelRadius + 24;
  sectors = CFG.strategies.map((strat, sIdx) => {{
    const mid = -Math.PI / 2 + (sIdx + 0.5) * sectorSpan;
    return {{
      strategy: strat,
      label: strat.toUpperCase(),
      color: CFG.strategyColors[strat],
      count: byStrat[strat].length,
      x: Math.cos(mid) * labelRadius,
      y: Math.sin(mid) * labelRadius,
    }};
  }});
}}

function pickCatalogItem(highOnly = false) {{
  const pool = highOnly
    ? CFG.catalog.filter(c => c.rarity === "Mythic" || c.rarity === "Legendary")
    : CFG.catalog;
  const list = pool.length ? pool : CFG.catalog;
  return list[Math.floor(rng() * list.length)];
}}

function setWeather(w) {{
  currentWeather = w;
  weatherTimer = Math.max(4, CFG.preferenceInterval || w.duration);
  const stageEl = document.getElementById("stage");
  stageEl.classList.remove("weather-blood", "weather-storm", "weather-meteor", "weather-taco");
  if (w.cls) stageEl.classList.add(w.cls);
  weatherParticles = [];
  if (w.id !== "clear") {{
    showToast(`${{w.label}} started — live mutations active!`, w.id === "blood" ? "red" : w.id === "taco" ? "gold" : "cyan");
    pushFeed(`${{w.label}} rolled across the server!`, "shock");
  }}
}}

function initRound(keepEndless = false) {{
  rng = makeRng(CFG.seed + roundNumber * 997);
  agents = [];
  agentMap = {{}};
  projectiles = [];
  deliveries = [];
  carries = [];
  rituals = [];
  lightningBolts = [];
  weatherParticles = [];
  rings = [];
  floats = [];
  feed = [];
  roundTimeLeft = Math.max(10, CFG.duration || 60.0);
  endlessMode = keepEndless;
  chaosEnergy = 60;
  roundRake = 0;
  totalHeists = 0;
  totalSlaps = 0;
  totalHijacks = 0;
  totalRebirths = 0;
  totalRituals = 0;
  totalTrades = 0;
  totalVendettas = 0;
  dethroneCount = 0;
  purgeTimer = 0;
  kingpinId = null;
  kingpinBounty = 60;
  mythicCountdown = 12.0;
  conveyorCooldown = 1.2;
  ritualCooldown = 8.0;
  activeBet = null;
  running = CFG.autoStart !== false;
  speed = Math.max(1, CFG.speedMultiplier || 1);

  const seq = [];
  if (CFG.strategyMix) {{
    for (const s of CFG.strategies) {{
      const c = CFG.strategyMix[s] || 0;
      for (let i = 0; i < c; i++) seq.push(s);
    }}
  }}
  while (seq.length < CFG.population) {{
    seq.push(CFG.strategies[seq.length % CFG.strategies.length]);
  }}

  const stealOn = CFG.stealMode !== false;
  for (let i = 0; i < CFG.population; i++) {{
    const id = i + 1;
    const strategy = seq[i];
    const a = {{
      id,
      label: `Agent ${{id}}`,
      strategy,
      color: CFG.strategyColors[strategy],
      x: 0, y: 0,
      cash: Math.max(0, CFG.startingCoins ?? 100),
      items: [],
      maxSlots: 5,
      rebirths: 0,
      lockedFor: stealOn && rng() < 0.5 ? 2 + rng() * 4 : 0,
      stealsWon: 0,
      stealsLost: 0,
      slapsLanded: 0,
      trades: 0,
      passiveEarned: 0,
      grudgeAgainst: null,
      flash: 0,
      rank: id,
    }};
    agents.push(a);
    agentMap[id] = a;
  }}

  // Distribute exact configured starting itemCount across agents
  const initialItems = typeof CFG.itemCount === "number" ? Math.max(0, CFG.itemCount) : CFG.population * 2;
  for (let k = 0; k < initialItems; k++) {{
    const target = agents[k % agents.length];
    const it = makeItem(pickCatalogItem(false), rollMutation(false), []);
    if (target.items.length < target.maxSlots) target.items.push(it);
    else target.maxSlots += 1, target.items.push(it);
  }}

  if (CFG.spectatorPick) {{
    if (CFG.spectatorPick.kind === "agent" && agentMap[CFG.spectatorPick.target]) {{
      selectedAgentId = CFG.spectatorPick.target;
    }} else if (CFG.spectatorPick.kind === "strategy") {{
      const st = CFG.spectatorPick.target;
      selectedBetChoice = {{ type: "strategy", target: st, label: `${{st[0].toUpperCase() + st.slice(1)}} wins`, odds: 2.6 }};
    }}
  }}

  computeFixedLayout(agents);
  updateRankings(true);
  setWeather(WEATHERS[0]);
  document.getElementById("overlay").classList.remove("show");
  document.getElementById("stage").classList.remove("purge-active");
  document.getElementById("btnPlay").textContent = running ? "Pause" : "Resume";
  document.getElementById("btnSpeed").textContent = `${{speed}}×`;
  pushFeed(
    `Round #${{roundNumber}} — ${{CFG.population}} agents · ${{initialItems}} items · ${{roundTimeLeft}}s · ${{stealOn ? "Steal" : "Classic"}} · ${{speed}}×`,
    "shock"
  );
  fitView();
  renderSide();
}}

function updateRankings(initial = false) {{
  const sorted = [...agents].sort((a, b) => agentWealth(b) - agentWealth(a) || a.id - b.id);
  sorted.forEach((a, idx) => {{ a.rank = idx + 1; }});
  const newKing = sorted[0]?.id ?? null;
  if (!initial && kingpinId !== null && newKing !== kingpinId) {{
    dethroneCount += 1;
    kingpinBounty = 80;
    const nk = agentMap[newKing];
    showToast(`👑 Agent ${{newKing}} (${{nk.strategy}}) dethroned Agent ${{kingpinId}}!`, "gold");
    pushFeed(`👑 DETHRONED! Agent ${{newKing}} took #1 from Agent ${{kingpinId}}!`, "bounty");
    rings.push({{ x: nk.x, y: nk.y, r: 10, maxR: 62, color: "#FBBF24", alpha: 0.95 }});
    playSfx("payout");
  }}
  kingpinId = newKing;
  return sorted;
}}

function addFloat(x, y, text, color) {{
  floats.push({{ x, y, text, color, life: 1.0 }});
}}

// --- 1.1 Conveyor Spawn + Live Outbidding ---
function spawnConveyorUnit(forceMythic = false) {{
  const entry = pickCatalogItem(forceMythic);
  let mut = rollMutation(forceMythic);
  if (currentWeather.mut && rng() < 0.5) {{
    mut = MUTATIONS.find(m => m.name === currentWeather.mut) || mut;
  }}
  const traits = [];
  if (currentWeather.trait && rng() < 0.65) {{
    traits.push(TRAITS[currentWeather.trait]);
  }} else if (rng() < 0.06) {{
    traits.push(TRAITS.Sleepy); // Troll 0.5x trait!
  }}
  const item = makeItem(entry, mut, traits);
  const price = Math.max(15, Math.round(itemEffectiveValue(item) * 0.75));

  // Find initial buyer who can afford it
  const affordable = agents.filter(a => a.cash >= price);
  if (!affordable.length) return;
  const buyer = affordable[Math.floor(rng() * affordable.length)];
  buyer.cash -= price;

  deliveries.push({{
    item,
    buyerId: buyer.id,
    price,
    sx: 0, sy: 0,
    x: 0, y: 0,
    t: 0,
    speed: forceMythic ? 0.36 : 0.52,
    outbids: 0,
    color: forceMythic || mut.mult >= 7 ? "#FBBF24" : "#34D399",
  }});

  if (forceMythic || mut.mult >= 7) {{
    showToast(`💎 CONVEYOR: ${{mut.name}} ${{item.name}} (${{itemEffectiveRate(item)}}/s) — OUTBID OPEN!`, "gold");
    pushFeed(`💎 Conveyor spawned ${{mut.name}} ${{item.name}} → Agent ${{buyer.id}} (${{price}}c)`, "mythic");
    playSfx("drop");
  }}
}}

// --- 1.2 Two-Phase Carry + Slap Rescue ---
function startCarryHeist(thief, victim, isVendetta) {{
  let bestIdx = 0;
  for (let k = 1; k < victim.items.length; k++) {{
    if (itemEffectiveRate(victim.items[k]) > itemEffectiveRate(victim.items[bestIdx])) bestIdx = k;
  }}
  const stolen = victim.items.splice(bestIdx, 1)[0];
  victim.flash = 1;
  carries.push({{
    thiefId: thief.id,
    victimId: victim.id,
    item: stolen,
    isVendetta,
    sx: victim.x, sy: victim.y,
    x: victim.x, y: victim.y,
    t: 0,
    speed: 0.44, // Slow carry so owner can react & slap!
    slapChecked: false,
  }});
  addFloat(victim.x, victim.y - 12, `GRABBED!`, "#F87171");
}}

// --- 1.4 Rebirth & 3-Agent Rituals ---
function tryRebirth(agent) {{
  const cost = rebirthCost(agent.rebirths);
  if (agent.cash < cost || agent.items.length < 2) return;
  agent.rebirths += 1;
  agent.maxSlots = Math.min(10, 5 + agent.rebirths);
  agent.cash = 120;
  agent.items = [makeItem(pickCatalogItem(false), MUTATIONS[1], [])]; // Starter Gold unit
  agent.lockedFor = 4.0 + agent.rebirths * 1.2;
  totalRebirths += 1;
  rings.push({{ x: agent.x, y: agent.y, r: 10, maxR: 72, color: "#38BDF8", alpha: 0.95 }});
  addFloat(agent.x, agent.y - 18, `🔄 REBIRTH R${{agent.rebirths}}!`, "#38BDF8");
  showToast(`🔄 Agent ${{agent.id}} hit REBIRTH R${{agent.rebirths}} (${{agent.rebirths + 1}}× mult, ${{agent.maxSlots}} slots)!`, "cyan");
  pushFeed(`🔄 Agent ${{agent.id}} (${{agent.strategy}}) Reborn to R${{agent.rebirths}}! Permanent ${{agent.rebirths + 1}}× income!`, "shock");
  playSfx("rebirth");
}}

function tryRitualTriangle() {{
  const holders = agents.filter(a => a.items.some(it => it.rarity === "Mythic" || it.rarity === "Legendary"));
  if (holders.length < 3) return;
  // Pick 3 distinct agents
  const trio = holders.slice(0, 3);
  totalRituals += 1;
  ritualCooldown = 18.0;
  rituals.push({{
    pts: trio.map(a => ({{ x: a.x, y: a.y }})),
    life: 2.4,
  }});
  for (const a of trio) {{
    if (a.items.length) {{
      a.items[0].mutation = MUTATIONS[5]; // Galaxy 7x
      if (!a.items[0].traits.some(t => t.name === "Galactic")) {{
        a.items[0].traits.push(TRAITS.Galactic);
      }}
    }}
    rings.push({{ x: a.x, y: a.y, r: 10, maxR: 58, color: "#E879F9", alpha: 0.95 }});
    addFloat(a.x, a.y - 16, `GALACTIC 7×!`, "#F0ABFC");
  }}
  shakeMag = 6;
  showToast(`🔺 GALACTIC RITUAL! Agents ${{trio.map(a => a.id).join(", ")}} formed a triangle!`, "purple");
  pushFeed(`🔺 RITUAL! Agents ${{trio.map(a => a.id).join(" + ")}} mutated units to Galaxy (7×)!`, "ritual");
  playSfx("ritual");
}}

// --- House Powers ---
function triggerPurge(free = false) {{
  if (!free && chaosEnergy < 35) return;
  if (!free) chaosEnergy -= 35;
  purgeTimer = 5.5;
  for (const a of agents) a.lockedFor = 0;
  document.getElementById("stage").classList.add("purge-active");
  rings.push({{ x: 0, y: 0, r: 15, maxR: outerRadius, color: "#F87171", alpha: 0.9 }});
  shakeMag = 7;
  showToast("⚡ PURGE DAY — All base locks shattered for 5.5s!", "red");
  pushFeed("⚡ PURGE DAY — every base lock disabled!", "shock");
  playSfx("purge");
}}

function triggerAdminWeather(free = false) {{
  if (!free && chaosEnergy < 25) return;
  if (!free) chaosEnergy -= 25;
  const pool = WEATHERS.slice(1);
  const next = pool[Math.floor(rng() * pool.length)];
  setWeather(next);
  playSfx("drop");
}}

function triggerMythicDrop(free = false) {{
  if (!free && chaosEnergy < 30) return;
  if (!free) chaosEnergy -= 30;
  spawnConveyorUnit(true);
}}

function triggerDoubleBounty(free = false) {{
  if (!free && chaosEnergy < 20) return;
  if (!free) chaosEnergy -= 20;
  kingpinBounty = Math.min(500, kingpinBounty * 2);
  const k = agentMap[kingpinId];
  if (k) {{
    k.lockedFor = 0;
    rings.push({{ x: k.x, y: k.y, r: 12, maxR: 74, color: "#FBBF24", alpha: 0.95 }});
    addFloat(k.x, k.y - 16, `BOUNTY ${{kingpinBounty}}!`, "#FBBF24");
  }}
  showToast(`🎯 2× BOUNTY on Agent ${{kingpinId}} (${{kingpinBounty}}c)!`, "gold");
  pushFeed(`🎯 Bounty on Kingpin Agent ${{kingpinId}} doubled to ${{kingpinBounty}}c!`, "bounty");
  playSfx("drop");
}}

function triggerStimulus(free = false) {{
  if (!free && chaosEnergy < 20) return;
  if (!free) chaosEnergy -= 20;
  for (const a of agents) a.cash += 120;
  rings.push({{ x: 0, y: 0, r: 10, maxR: outerRadius * 0.9, color: "#60A5FA", alpha: 0.85 }});
  showToast("📈 STIMULUS — +120 coins to every agent!", "green");
  pushFeed("📈 Stimulus wave: +120 coins to all agents!", "shock");
  playSfx("drop");
}}

function triggerCrash(free = false) {{
  if (!free && chaosEnergy < 30) return;
  if (!free) chaosEnergy -= 30;
  for (const a of agents) a.cash = Math.round(a.cash * 0.65);
  rings.push({{ x: 0, y: 0, r: outerRadius * 0.85, maxR: 10, color: "#A78BFA", alpha: 0.85 }});
  shakeMag = 6;
  showToast("💥 MARKET CRASH — 35% cash wiped!", "purple");
  pushFeed("💥 Market Crash wiped 35% of cash across the arena!", "shock");
  playSfx("purge");
}}

// --- Core Simulation Tick ---
function simTick(dtSim) {{
  const stealOn = CFG.stealMode !== false;
  // 1) Passive income (multiplicative mutations x traits x rebirths), locks, and rebirth checks
  for (const a of agents) {{
    if (stealOn) {{
      const earned = Math.max(0, Math.round(agentPassiveRate(a) * dtSim));
      if (earned > 0) {{
        a.cash += earned;
        a.passiveEarned += earned;
        if (earned >= 18 && rng() < 0.14) {{
          addFloat(a.x, a.y - 14, `+${{earned}}c`, "#34D399");
        }}
      }}
    }}
    if (a.flash > 0) a.flash = Math.max(0, a.flash - dtSim * 2.5);

    if (!stealOn || purgeTimer > 0) {{
      a.lockedFor = 0;
    }} else if (a.lockedFor > 0) {{
      a.lockedFor = Math.max(0, a.lockedFor - dtSim);
    }} else {{
      const lockProb = a.strategy === "hoarder" ? 0.15 : a.strategy === "collector" ? 0.10 : 0.06;
      if (rng() < lockProb) a.lockedFor = 2.5 + a.rebirths * 1.2 + rng() * 3.0;
    }}

    if (stealOn) tryRebirth(a);
  }}

  if (purgeTimer > 0) {{
    purgeTimer = Math.max(0, purgeTimer - dtSim);
    if (purgeTimer === 0) document.getElementById("stage").classList.remove("purge-active");
  }}

  // 2) Weather rotation & lightning / meteor strikes
  weatherTimer -= dtSim;
  if (weatherTimer <= 0 && autoChaos) {{
    const next = currentWeather.id === "clear"
      ? WEATHERS[1 + Math.floor(rng() * (WEATHERS.length - 1))]
      : WEATHERS[0];
    setWeather(next);
  }}
  if (currentWeather.id === "storm" && rng() < 0.25) {{
    const target = agents[Math.floor(rng() * agents.length)];
    if (target && target.items.length) {{
      const it = target.items[Math.floor(rng() * target.items.length)];
      if (!it.traits.some(t => t.name === "Shocked")) it.traits.push(TRAITS.Shocked);
      lightningBolts.push({{ x: target.x, y: target.y, life: 0.35 }});
      rings.push({{ x: target.x, y: target.y, r: 8, maxR: 38, color: "#38BDF8", alpha: 0.9 }});
      addFloat(target.x, target.y - 16, `⚡ SHOCKED 6×`, "#38BDF8");
    }}
  }} else if (currentWeather.id === "meteor" && rng() < 0.22) {{
    const target = agents[Math.floor(rng() * agents.length)];
    if (target && target.items.length) {{
      const it = target.items[Math.floor(rng() * target.items.length)];
      if (!it.traits.some(t => t.name === "Starfall")) it.traits.push(TRAITS.Starfall);
      rings.push({{ x: target.x, y: target.y, r: 8, maxR: 42, color: "#C084FC", alpha: 0.9 }});
      addFloat(target.x, target.y - 16, `☄️ STARFALL 3.5×`, "#C4B5FD");
    }}
  }}

  // 3) Conveyor spawns & guaranteed Mythic timer
  mythicCountdown -= dtSim;
  if (mythicCountdown <= 0) {{
    mythicCountdown = 14.0;
    spawnConveyorUnit(true);
  }}
  conveyorCooldown -= dtSim;
  if (conveyorCooldown <= 0 && deliveries.length < 5) {{
    conveyorCooldown = 1.6 + rng() * 1.1;
    spawnConveyorUnit(false);
  }}

  // 4) Peer-to-peer trades (with shop rake)
  const tradeAttempts = shopTaxPct <= 8 ? 2 : 1;
  for (let i = 0; i < tradeAttempts; i++) {{
    const seller = agents[Math.floor(rng() * agents.length)];
    const buyer = agents[Math.floor(rng() * agents.length)];
    if (!seller || !buyer || seller.id === buyer.id || !seller.items.length) continue;
    const itemIdx = Math.floor(rng() * seller.items.length);
    const item = seller.items[itemIdx];
    const price = Math.max(10, Math.round(itemEffectiveValue(item) * (0.85 + rng() * 0.4)));
    if (buyer.cash < price) continue;

    const rake = Math.max(1, Math.round(price * (shopTaxPct / 100)));
    buyer.cash -= price;
    seller.cash += Math.max(1, price - rake);
    roundRake += rake;
    seller.items.splice(itemIdx, 1);
    addItemWithSlotLimit(buyer, item);
    seller.trades += 1; buyer.trades += 1; totalTrades += 1;
    chaosEnergy = Math.min(100, chaosEnergy + 0.9);
    projectiles.push({{ sx: seller.x, sy: seller.y, tx: buyer.x, ty: buyer.y, color: "#60A5FA", t: 0, speed: 2.2 }});
  }}

  // 5) Two-phase Raids (Carry + Slap) & Vendettas (Steal mode only)
  const raidAttempts = !stealOn ? 0 : purgeTimer > 0 ? 4 : currentWeather.id === "blood" ? 3 : 2;
  for (let i = 0; i < raidAttempts; i++) {{
    if (carries.length >= 6) break;
    const thief = agents[Math.floor(rng() * agents.length)];
    if (!thief) continue;
    let victim = null;
    let isVendetta = false;

    if (thief.grudgeAgainst && agentMap[thief.grudgeAgainst] && rng() < 0.65) {{
      victim = agentMap[thief.grudgeAgainst];
      isVendetta = true;
    }} else if (kingpinId && kingpinId !== thief.id && rng() < 0.35) {{
      victim = agentMap[kingpinId];
    }} else {{
      const cand = agents[Math.floor(rng() * agents.length)];
      if (cand && cand.id !== thief.id) victim = cand;
    }}
    if (!victim || !victim.items.length) continue;

    const locked = victim.lockedFor > 0 && purgeTimer <= 0;
    if (locked) {{
      projectiles.push({{ sx: thief.x, sy: thief.y, tx: victim.x, ty: victim.y, color: "#FBBF24", t: 0, speed: 2.4 }});
      continue;
    }}
    startCarryHeist(thief, victim, isVendetta);
  }}

  // 6) Check 3-agent Ritual Triangle
  ritualCooldown -= dtSim;
  if (ritualCooldown <= 0) {{
    tryRitualTriangle();
  }}

  kingpinBounty = Math.min(500, kingpinBounty + 2);
  updateRankings(false);
}}

// --- Update Live Deliveries (Outbids) & Carries (Slaps) every frame ---
function updateEntities(dt) {{
  const dtMove = dt * (running ? Math.max(1, speed * 0.75) : 0);

  // 1.1 Conveyor Deliveries + Mid-Air Outbidding
  for (let i = deliveries.length - 1; i >= 0; i--) {{
    const d = deliveries[i];
    const buyer = agentMap[d.buyerId];
    if (!buyer) {{ deliveries.splice(i, 1); continue; }}
    d.t += dtMove * d.speed;
    d.x = d.sx + (buyer.x - d.sx) * Math.min(1, d.t);
    d.y = d.sy + (buyer.y - d.sy) * Math.min(1, d.t);

    // Mid-flight outbid check!
    if (running && d.t > 0.18 && d.t < 0.80 && d.outbids < 3 && rng() < dtMove * (d.item.mutation.mult >= 4 || d.item.rarity === "Mythic" ? 2.8 : 0.7)) {{
      const nextPrice = Math.round(d.price * 1.35);
      const challengers = agents.filter(a => a.id !== d.buyerId && a.cash >= nextPrice);
      if (challengers.length) {{
        const hijacker = challengers[Math.floor(rng() * challengers.length)];
        // Refund previous buyer, charge hijacker
        buyer.cash += d.price;
        hijacker.cash -= nextPrice;
        d.buyerId = hijacker.id;
        d.price = nextPrice;
        d.sx = d.x; d.sy = d.y;
        d.t = 0.05;
        d.outbids += 1;
        totalHijacks += 1;
        rings.push({{ x: d.x, y: d.y, r: 6, maxR: 34, color: "#FBBF24", alpha: 0.9 }});
        addFloat(d.x, d.y - 12, `OUTBID ${{nextPrice}}c!`, "#FBBF24");
        pushFeed(`💸 Agent ${{hijacker.id}} outbid Agent ${{buyer.id}} mid-air for ${{d.item.mutation.name}} ${{d.item.name}} (${{nextPrice}}c)!`, "bounty");
        playSfx("drop");
      }}
    }}

    if (d.t >= 1) {{
      const rake = Math.max(1, Math.round(d.price * (shopTaxPct / 100)));
      roundRake += rake;
      addItemWithSlotLimit(buyer, d.item);
      buyer.flash = 0.8;
      rings.push({{ x: buyer.x, y: buyer.y, r: 8, maxR: 30, color: d.color, alpha: 0.85 }});
      if (d.item.mutation.mult > 1 || d.item.traits.length) {{
        addFloat(buyer.x, buyer.y - 14, `+${{d.item.mutation.name !== 'Normal' ? d.item.mutation.name : d.item.traits[0].name}}`, d.color);
      }}
      deliveries.splice(i, 1);
    }}
  }}

  // 1.2 Slow Carry Heists + Mid-Way Slap Rescues
  for (let i = carries.length - 1; i >= 0; i--) {{
    const c = carries[i];
    const thief = agentMap[c.thiefId];
    const victim = agentMap[c.victimId];
    if (!thief || !victim) {{ carries.splice(i, 1); continue; }}
    c.t += dtMove * c.speed;
    c.x = c.sx + (thief.x - c.sx) * Math.min(1, c.t);
    c.y = c.sy + (thief.y - c.sy) * Math.min(1, c.t);

    // Mid-carry Slap defense check (victim gear scales with rebirths!)
    if (running && !c.slapChecked && c.t >= 0.48) {{
      c.slapChecked = true;
      const slapChance = Math.min(0.68, (c.isVendetta ? 0.24 : 0.38) + victim.rebirths * 0.08 - (purgeTimer > 0 ? 0.14 : 0));
      if (rng() < slapChance) {{
        // SLAPPED! Return brainrot to original owner!
        totalSlaps += 1;
        victim.slapsLanded += 1;
        addItemWithSlotLimit(victim, c.item);
        projectiles.push({{ sx: victim.x, sy: victim.y, tx: c.x, ty: c.y, color: "#38BDF8", t: 0, speed: 4.5 }});
        rings.push({{ x: c.x, y: c.y, r: 8, maxR: 40, color: "#38BDF8", alpha: 0.95 }});
        addFloat(c.x, c.y - 14, `✋ SLAPPED!`, "#38BDF8");
        pushFeed(`✋ Agent ${{victim.id}} SLAPPED Agent ${{thief.id}} mid-escape and rescued ${{c.item.name}}!`, "slap");
        playSfx("slap");
        carries.splice(i, 1);
        continue;
      }}
    }}

    if (c.t >= 1) {{
      // Heist delivered to thief's base!
      addItemWithSlotLimit(thief, c.item);
      thief.stealsWon += 1;
      victim.stealsLost += 1;
      victim.grudgeAgainst = thief.id;
      victim.lockedFor = purgeTimer > 0 ? 0 : 2.5 + victim.rebirths;
      totalHeists += 1;
      chaosEnergy = Math.min(100, chaosEnergy + 2.4);

      if (c.isVendetta) {{
        totalVendettas += 1;
        thief.grudgeAgainst = null;
      }}

      let bountyPaid = 0;
      if (victim.id === kingpinId) {{
        bountyPaid = kingpinBounty;
        thief.cash += bountyPaid;
        kingpinBounty = 60;
      }}

      const color = c.isVendetta ? "#A78BFA" : "#F87171";
      rings.push({{ x: thief.x, y: thief.y, r: 10, maxR: 46, color, alpha: 0.92 }});
      if (bountyPaid > 0) {{
        addFloat(thief.x, thief.y - 16, `+${{bountyPaid}} BOUNTY`, "#FBBF24");
        pushFeed(`🎯 Agent ${{thief.id}} escaped with Kingpin ${{victim.id}}'s ${{c.item.name}} (+${{bountyPaid}}c)!`, "bounty");
        shakeMag = Math.max(shakeMag, 5);
      }} else if (c.isVendetta) {{
        addFloat(thief.x, thief.y - 16, `REVENGE!`, "#C4B5FD");
        pushFeed(`⚡ VENDETTA! Agent ${{thief.id}} stole ${{c.item.name}} back from Agent ${{victim.id}}!`, "vendetta");
      }} else {{
        addFloat(thief.x, thief.y - 12, `STOLEN!`, "#F87171");
        pushFeed(`🔥 Agent ${{thief.id}} escaped with ${{c.item.mutation.name !== 'Normal' ? c.item.mutation.name + ' ' : ''}}${{c.item.name}} from Agent ${{victim.id}}`, "steal");
      }}
      playSfx("steal");
      carries.splice(i, 1);
    }}
  }}
}}

// --- Round Settlement ---
function finishRound() {{
  running = false;
  const sorted = updateRankings(false);
  const king = sorted[0];

  const stratWealth = {{}};
  for (const s of CFG.strategies) stratWealth[s] = [];
  for (const a of agents) stratWealth[a.strategy].push(agentWealth(a));
  let winStrat = CFG.strategies[0], bestMed = -1;
  for (const s of CFG.strategies) {{
    const arr = stratWealth[s].sort((a, b) => a - b);
    if (!arr.length) continue;
    const med = arr[Math.floor(arr.length / 2)];
    if (med > bestMed) {{ bestMed = med; winStrat = s; }}
  }}

  let betOutcomeText = "No bet placed";
  let betDelta = 0;
  if (activeBet) {{
    let won = false;
    if (activeBet.type === "strategy") won = winStrat === activeBet.target;
    else if (activeBet.type === "dethrone") won = dethroneCount >= 1;
    else if (activeBet.type === "heists20") won = totalHeists >= 20;
    if (won) {{
      betDelta = Math.round(activeBet.stake * activeBet.odds);
      houseBankroll += betDelta;
      betOutcomeText = `WON +${{betDelta}}c (${{activeBet.odds}}×)`;
    }} else {{
      betOutcomeText = `LOST -${{activeBet.stake}}c`;
    }}
  }}
  houseBankroll += roundRake;
  const netHouse = roundRake + betDelta - (activeBet ? activeBet.stake : 0);

  document.getElementById("modalTitle").textContent = `Round #${{roundNumber}} Settled`;
  document.getElementById("modalSub").textContent = `Kingpin: Agent ${{king.id}} (R${{king.rebirths}} ${{king.strategy}}) · ${{agentWealth(king).toLocaleString()}}c`;
  document.getElementById("modalBody").innerHTML = `
    <div class="modal-row"><span>Winning Strategy</span><strong>${{winStrat.toUpperCase()}} (${{bestMed.toLocaleString()}}c med)</strong></div>
    <div class="modal-row"><span>Heists / Slap Rescues</span><strong>${{totalHeists}} / ${{totalSlaps}}</strong></div>
    <div class="modal-row"><span>Outbids / Rebirths / Rituals</span><strong>${{totalHijacks}} / ${{totalRebirths}} / ${{totalRituals}}</strong></div>
    <div class="modal-row pos"><span>Shop Rake (${{shopTaxPct}}%)</span><strong>+${{roundRake.toLocaleString()}}c</strong></div>
    <div class="modal-row ${{betDelta > 0 ? 'pos' : activeBet ? 'neg' : ''}}"><span>Bet Result</span><strong>${{betOutcomeText}}</strong></div>
    <div class="modal-row ${{netHouse >= 0 ? 'pos' : 'neg'}}"><span>Round Net Profit</span><strong>${{netHouse >= 0 ? '+' : ''}}${{netHouse.toLocaleString()}}c</strong></div>
    <div class="modal-row"><span>House Bankroll</span><strong>${{houseBankroll.toLocaleString()}}c</strong></div>
  `;
  document.getElementById("overlay").classList.add("show");
  playSfx("payout");
}}

// --- Canvas Rendering (60fps) ---
const canvas = document.getElementById("arena");
const ctx = canvas.getContext("2d");
const stage = document.getElementById("stage");
const DPR = window.devicePixelRatio || 1;
let W = 640, H = 560, zoom = 1;

function fitView() {{
  const span = outerRadius * 2.08;
  zoom = Math.max(0.45, Math.min(1.35, Math.min((W - 24) / span, (H - 24) / span)));
}}
function resize() {{
  W = stage.clientWidth || 640;
  H = stage.clientHeight || 560;
  canvas.width = W * DPR;
  canvas.height = H * DPR;
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  fitView();
}}
resize();
window.addEventListener("resize", resize);

function renderCanvas(nowSec) {{
  ctx.clearRect(0, 0, W, H);

  // Screen-space subtle weather particles
  if (!reduceMotion && currentWeather.id !== "clear") {{
    if (weatherParticles.length < 36) {{
      weatherParticles.push({{
        x: Math.random() * W,
        y: -10,
        vx: currentWeather.id === "meteor" ? -160 : -35,
        vy: currentWeather.id === "rain" || currentWeather.id === "storm" ? 340 : 180,
      }});
    }}
    ctx.save();
    for (let i = weatherParticles.length - 1; i >= 0; i--) {{
      const wp = weatherParticles[i];
      wp.x += wp.vx * 0.016;
      wp.y += wp.vy * 0.016;
      if (wp.y > H + 10 || wp.x < -10) {{ weatherParticles.splice(i, 1); continue; }}
      ctx.strokeStyle = currentWeather.id === "blood" ? "rgba(248,113,113,0.35)"
        : currentWeather.id === "taco" ? "rgba(251,191,36,0.45)"
        : currentWeather.id === "meteor" ? "rgba(192,132,252,0.55)"
        : "rgba(96,165,250,0.32)";
      ctx.lineWidth = currentWeather.id === "meteor" ? 2.2 : 1.2;
      ctx.beginPath();
      ctx.moveTo(wp.x, wp.y);
      ctx.lineTo(wp.x - wp.vx * 0.04, wp.y - wp.vy * 0.04);
      ctx.stroke();
    }}
    ctx.restore();
  }}

  ctx.save();
  let sx = 0, sy = 0;
  if (shakeMag > 0.2 && !reduceMotion) {{
    sx = (Math.random() - 0.5) * shakeMag;
    sy = (Math.random() - 0.5) * shakeMag;
    shakeMag *= 0.86;
  }}
  ctx.translate(W / 2 + sx, H / 2 + sy);
  ctx.scale(zoom, zoom);

  // Guide rings
  ctx.strokeStyle = "#182234";
  ctx.lineWidth = 1;
  for (const r of [148, 206, 264, 322]) {{
    if (r < outerRadius - 20) {{
      ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.stroke();
    }}
  }}

  // Sector labels
  for (const sec of sectors) {{
    if (!sec.count) continue;
    ctx.font = "700 10.5px -apple-system, BlinkMacSystemFont, sans-serif";
    ctx.fillStyle = sec.color;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(`${{sec.label}} (${{sec.count}})`, sec.x, sec.y);
  }}

  // 1.4 Luminous Ritual Triangles
  for (const rit of rituals) {{
    ctx.save();
    ctx.globalAlpha = Math.min(1, rit.life / 1.2);
    ctx.strokeStyle = "#E879F9";
    ctx.fillStyle = "rgba(232, 121, 249, 0.12)";
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.moveTo(rit.pts[0].x, rit.pts[0].y);
    ctx.lineTo(rit.pts[1].x, rit.pts[1].y);
    ctx.lineTo(rit.pts[2].x, rit.pts[2].y);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }}

  // Shockwave rings
  for (const r of rings) {{
    ctx.save();
    ctx.globalAlpha = Math.max(0, r.alpha);
    ctx.strokeStyle = r.color;
    ctx.lineWidth = 2.2;
    ctx.beginPath(); ctx.arc(r.x, r.y, r.r, 0, Math.PI * 2); ctx.stroke();
    ctx.restore();
  }}

  // Lightning strikes
  for (const lb of lightningBolts) {{
    ctx.save();
    ctx.globalAlpha = Math.min(1, lb.life * 3);
    ctx.strokeStyle = "#7DD3FC";
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    ctx.moveTo(lb.x - 18, lb.y - 160);
    ctx.lineTo(lb.x + 10, lb.y - 95);
    ctx.lineTo(lb.x - 8, lb.y - 45);
    ctx.lineTo(lb.x, lb.y);
    ctx.stroke();
    ctx.restore();
  }}

  // Fast projectiles (trades, slaps, blocked)
  for (const p of projectiles) {{
    ctx.save();
    ctx.strokeStyle = p.color;
    ctx.globalAlpha = 0.35;
    ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.moveTo(p.sx, p.sy); ctx.lineTo(p.tx, p.ty); ctx.stroke();
    const t = Math.min(1, p.t);
    const px = p.sx + (p.tx - p.sx) * t;
    const py = p.sy + (p.ty - p.sy) * t;
    ctx.globalAlpha = 1;
    ctx.fillStyle = p.color;
    ctx.beginPath(); ctx.arc(px, py, 3.2, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
  }}

  // 1.1 Conveyor Deliveries (glowing orb + line to current buyer)
  for (const d of deliveries) {{
    const buyer = agentMap[d.buyerId];
    if (!buyer) continue;
    ctx.save();
    ctx.strokeStyle = d.color;
    ctx.globalAlpha = 0.45;
    ctx.lineWidth = 1.8;
    ctx.setLineDash([4, 4]);
    ctx.beginPath(); ctx.moveTo(d.x, d.y); ctx.lineTo(buyer.x, buyer.y); ctx.stroke();
    ctx.setLineDash([]);
    ctx.globalAlpha = 1;
    ctx.fillStyle = d.color;
    ctx.beginPath(); ctx.arc(d.x, d.y, d.item.rarity === "Mythic" ? 6.5 : 4.8, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "#0F1622"; ctx.lineWidth = 1.5; ctx.stroke();
    ctx.restore();
  }}

  // 1.2 Two-phase Slow Carry Heists (vulnerable orb fleeing to thief base)
  for (const c of carries) {{
    const thief = agentMap[c.thiefId];
    if (!thief) continue;
    const col = c.isVendetta ? "#A78BFA" : "#F87171";
    ctx.save();
    ctx.strokeStyle = col;
    ctx.globalAlpha = 0.5;
    ctx.lineWidth = 2.0;
    ctx.setLineDash([5, 3]);
    ctx.beginPath(); ctx.moveTo(c.sx, c.sy); ctx.lineTo(thief.x, thief.y); ctx.stroke();
    ctx.setLineDash([]);
    ctx.globalAlpha = 1;
    ctx.fillStyle = col;
    ctx.beginPath(); ctx.arc(c.x, c.y, 5.5 + Math.sin(nowSec * 14) * 1.1, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 1.4; ctx.stroke();
    ctx.restore();
  }}

  // Central SHOP Hub (Red Carpet Conveyor source)
  ctx.save();
  ctx.strokeStyle = "rgba(248, 113, 113, 0.45)";
  ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(0, 0, 29, 0, Math.PI * 2); ctx.stroke();
  ctx.fillStyle = "#F59E0B";
  ctx.beginPath(); ctx.arc(0, 0, 24, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = "#0F1622"; ctx.lineWidth = 2.2; ctx.stroke();
  ctx.fillStyle = "#0B111B";
  ctx.font = "800 9.5px sans-serif";
  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  ctx.fillText("SHOP", 0, 0.5);
  ctx.restore();

  // Fixed-position Agent Nodes
  const maxW = Math.max(1, ...agents.map(agentWealth));
  for (const a of agents) {{
    const w = agentWealth(a);
    const size = 10 + Math.round((w / maxW) * 7.5);
    const isKing = a.id === kingpinId;
    const isSelected = a.id === selectedAgentId;

    ctx.save();
    ctx.strokeStyle = a.lockedFor > 0 && purgeTimer <= 0 ? "#34D399" : "#F87171";
    ctx.lineWidth = 1.8;
    if (a.lockedFor <= 0 || purgeTimer > 0) ctx.setLineDash([3, 2.5]);
    ctx.beginPath(); ctx.arc(a.x, a.y, size + 3.4, 0, Math.PI * 2); ctx.stroke();
    ctx.setLineDash([]);

    if (isKing) {{
      ctx.save();
      ctx.translate(a.x, a.y);
      ctx.rotate(nowSec * 1.1);
      ctx.strokeStyle = "#FBBF24";
      ctx.lineWidth = 1.8;
      ctx.setLineDash([6, 4]);
      ctx.beginPath(); ctx.arc(0, 0, size + 8, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
    }}

    ctx.fillStyle = a.flash > 0.2 ? "#FFFFFF" : a.color;
    ctx.beginPath(); ctx.arc(a.x, a.y, size, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = isSelected ? "#FFFFFF" : "#0F1622";
    ctx.lineWidth = isSelected ? 2.6 : 1.5;
    ctx.stroke();

    ctx.fillStyle = "#0B111B";
    ctx.font = "700 9px sans-serif";
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText(String(a.id), a.x, a.y + 0.5);

    // Rebirth badge (R1, R2...) or Kingpin crown
    if (isKing) {{
      ctx.fillStyle = "#FDE68A";
      ctx.font = "700 10px sans-serif";
      ctx.fillText(`👑 ${{kingpinBounty}}`, a.x, a.y - size - 11);
    }} else if (a.rebirths > 0) {{
      ctx.fillStyle = "#7DD3FC";
      ctx.font = "800 9px sans-serif";
      ctx.fillText(`R${{a.rebirths}}`, a.x, a.y - size - 9);
    }}
    ctx.restore();
  }}

  // Floating combat / income text
  for (const f of floats) {{
    ctx.save();
    ctx.globalAlpha = Math.max(0, f.life);
    ctx.font = "800 10.8px -apple-system, BlinkMacSystemFont, sans-serif";
    ctx.fillStyle = f.color;
    ctx.textAlign = "center";
    ctx.fillText(f.text, f.x, f.y);
    ctx.restore();
  }}

  ctx.restore();
}}

// --- Sidebar DOM ---
let uiAccum = 0;
function updateHud() {{
  document.getElementById("valWeather").textContent = currentWeather.label;
  document.getElementById("valMythic").textContent = `${{Math.max(0, Math.ceil(mythicCountdown))}}s`;
  document.getElementById("valTimer").textContent = endlessMode ? "∞" : `${{Math.max(0, roundTimeLeft).toFixed(1)}}s`;
  document.getElementById("valBank").textContent = houseBankroll.toLocaleString();
  document.getElementById("valRake").textContent = `+${{roundRake.toLocaleString()}}`;
  document.getElementById("valEnergy").textContent = String(Math.floor(chaosEnergy));
  document.getElementById("energyFill").style.width = `${{Math.min(100, chaosEnergy)}}%`;

  document.getElementById("pwPurge").disabled = CFG.stealMode === false || chaosEnergy < 35;
  document.getElementById("pwWeather").disabled = chaosEnergy < 25;
  document.getElementById("pwDrop").disabled = chaosEnergy < 30;
  document.getElementById("pwBounty").disabled = chaosEnergy < 20;
  document.getElementById("pwStim").disabled = chaosEnergy < 20;
  document.getElementById("pwCrash").disabled = chaosEnergy < 30;
}}

function renderSide() {{
  const body = document.getElementById("sideBody");
  if (activeTab === "live") {{
    const top = [...agents].sort((a, b) => a.rank - b.rank).slice(0, 6);
    const lbHtml = top.map(a => {{
      const isKing = a.id === kingpinId;
      const rBadge = a.rebirths > 0 ? `<span class="badge cyan">R${{a.rebirths}}</span>` : "";
      const bBadge = isKing ? `<span class="badge gold">🎯 ${{kingpinBounty}}</span>` : "";
      return `<li class="lb-row ${{isKing ? 'king' : ''}}" data-aid="${{a.id}}">
        <div class="lb-left">
          <span class="lb-rank">#${{a.rank}}</span>
          <span class="lb-dot" style="background:${{a.color}}"></span>
          <span class="lb-name">${{a.label}}</span>
          ${{rBadge}}${{bBadge}}
        </div>
        <span class="lb-meta">+${{agentPassiveRate(a)}}/s · ${{agentWealth(a).toLocaleString()}}c</span>
      </li>`;
    }}).join("");

    const feedHtml = feed.slice(0, 12).map(f =>
      `<li class="feed-item ${{f.cls}}">${{f.text}}</li>`
    ).join("");

    body.innerHTML = `
      <div>
        <div class="sec-label"><span>Live Leaderboard</span><span>+${{totalSlaps}} slaps · ${{totalHijacks}} outbids</span></div>
        <ul class="lb-list">${{lbHtml}}</ul>
      </div>
      <div>
        <div class="sec-label"><span>Kill Feed</span><span>${{totalRebirths}} rebirths</span></div>
        <ul class="feed">${{feedHtml}}</ul>
      </div>
    `;
    body.querySelectorAll(".lb-row").forEach(el => {{
      el.addEventListener("click", () => {{
        selectedAgentId = Number(el.dataset.aid);
        setTab("agent");
      }});
    }});
  }} else if (activeTab === "house") {{
    const betStatus = activeBet
      ? `<div style="margin-top:8px;padding:7px 9px;border-radius:6px;background:rgba(52,211,153,0.12);border:1px solid rgba(52,211,153,0.35);color:#6EE7B7;font-size:11.5px;">
          Active bet: <strong>${{activeBet.stake}}c</strong> on <strong>${{activeBet.label}}</strong> (${{activeBet.odds}}×)
        </div>`
      : `<div class="stake-row">
          <button type="button" class="btn ${{selectedStake===50?'active':''}}" data-stake="50">50c</button>
          <button type="button" class="btn ${{selectedStake===100?'active':''}}" data-stake="100">100c</button>
          <button type="button" class="btn ${{selectedStake===250?'active':''}}" data-stake="250">250c</button>
        </div>
        <button type="button" class="btn primary" id="btnPlaceBet" style="width:100%;margin-top:8px;" ${{houseBankroll < selectedStake ? 'disabled' : ''}}>
          Place Bet (${{selectedStake}}c)
        </button>`;

    const opts = [
      {{ type: "strategy", target: "collector", label: "Collector wins", odds: 2.8 }},
      {{ type: "strategy", target: "trader", label: "Trader wins", odds: 2.5 }},
      {{ type: "strategy", target: "hoarder", label: "Hoarder wins", odds: 2.6 }},
      {{ type: "strategy", target: "follower", label: "Follower wins", odds: 3.0 }},
      {{ type: "dethrone", target: "yes", label: "Kingpin dethroned", odds: 1.9 }},
      {{ type: "heists20", target: "yes", label: "20+ Heists", odds: 2.1 }},
    ];

    const optsHtml = opts.map((o, idx) => {{
      const sel = selectedBetChoice.type === o.type && selectedBetChoice.target === o.target;
      return `<button type="button" class="bet-opt ${{sel ? 'selected' : ''}}" data-bidx="${{idx}}">
        <span>${{o.label}}</span><span class="bet-odds">${{o.odds}}×</span>
      </button>`;
    }}).join("");

    body.innerHTML = `
      <div class="card">
        <div class="sec-label"><span>Shop Commission (Rake)</span><strong style="color:#34D399">${{shopTaxPct}}%</strong></div>
        <div style="font-size:11px;color:#94A3B8;line-height:1.4;">Collect rake on conveyor sales &amp; trades. Above 8% slows volume.</div>
        <div class="slider-row">
          <input type="range" id="taxSlider" min="0" max="15" step="1" value="${{shopTaxPct}}" />
        </div>
      </div>
      <div class="card">
        <div class="sec-label"><span>Round #${{roundNumber}} Bet Slip</span><span>Bank: ${{houseBankroll}}c</span></div>
        <div class="bet-grid">${{optsHtml}}</div>
        ${{betStatus}}
      </div>
      <div class="card">
        <div class="sec-label"><span>Round Telemetry</span></div>
        <div style="display:flex;justify-content:space-between;padding:4px 0;color:#94A3B8;"><span>Heists / Slaps</span><strong style="color:#F8FAFC">${{totalHeists}} / ${{totalSlaps}}</strong></div>
        <div style="display:flex;justify-content:space-between;padding:4px 0;color:#94A3B8;"><span>Conveyor Outbids</span><strong style="color:#FBBF24">${{totalHijacks}}</strong></div>
        <div style="display:flex;justify-content:space-between;padding:4px 0;color:#94A3B8;"><span>Rebirths / Rituals</span><strong style="color:#7DD3FC">${{totalRebirths}} / ${{totalRituals}}</strong></div>
        <div style="display:flex;justify-content:space-between;padding:4px 0;color:#94A3B8;"><span>Vendettas</span><strong style="color:#C4B5FD">${{totalVendettas}}</strong></div>
      </div>
    `;

    const slider = document.getElementById("taxSlider");
    if (slider) slider.addEventListener("input", () => {{ shopTaxPct = Number(slider.value); renderSide(); }});
    body.querySelectorAll(".bet-opt").forEach(el => {{
      el.addEventListener("click", () => {{
        if (activeBet) return;
        selectedBetChoice = opts[Number(el.dataset.bidx)];
        renderSide();
      }});
    }});
    body.querySelectorAll("[data-stake]").forEach(el => {{
      el.addEventListener("click", () => {{ selectedStake = Number(el.dataset.stake); renderSide(); }});
    }});
    const placeBtn = document.getElementById("btnPlaceBet");
    if (placeBtn) {{
      placeBtn.addEventListener("click", () => {{
        if (activeBet || houseBankroll < selectedStake) return;
        houseBankroll -= selectedStake;
        activeBet = {{ ...selectedBetChoice, stake: selectedStake }};
        showToast(`Bet locked: ${{selectedStake}}c on ${{activeBet.label}} (${{activeBet.odds}}×)`, "green");
        playSfx("drop");
        updateHud();
        renderSide();
      }});
    }}
  }} else {{
    const a = agentMap[selectedAgentId] || agentMap[kingpinId];
    if (!a) return;
    const invHtml = a.items.map(it => {{
      const mutTag = it.mutation && it.mutation.mult !== 1 ? `<span style="color:${{it.mutation.color}};font-weight:700">${{it.mutation.name}} ${{it.mutation.mult}}×</span> ` : "";
      const trTag = it.traits && it.traits.length ? `<span style="color:#7DD3FC">[${{it.traits.map(t => t.name).join(",")}}]</span>` : "";
      return `<li style="display:flex;justify-content:space-between;gap:6px;padding:4px 0;border-bottom:1px solid #162032;">
        <span>${{mutTag}}${{it.name}} ${{trTag}}</span>
        <strong style="color:#34D399;white-space:nowrap">+${{itemEffectiveRate(it)}}/s</strong>
      </li>`;
    }}).join("") || `<li style="color:#64748B">Empty base</li>`;
    const grudgeText = a.grudgeAgainst ? `Hunting Agent ${{a.grudgeAgainst}}` : "None";
    body.innerHTML = `
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <strong style="font-size:15px;color:#F8FAFC">${{a.label}} ${{a.rebirths ? '· R' + a.rebirths : ''}}</strong>
          <span style="font-size:11px;font-weight:700;padding:2px 7px;border-radius:4px;background:#1E293B;color:${{a.color}}">${{a.strategy.toUpperCase()}}</span>
        </div>
        <div style="display:flex;justify-content:space-between;padding:4px 0;color:#94A3B8;"><span>Rank / Slots</span><strong style="color:#F8FAFC">#${{a.rank}} · ${{a.items.length}}/${{a.maxSlots}}</strong></div>
        <div style="display:flex;justify-content:space-between;padding:4px 0;color:#94A3B8;"><span>Cash (Next Rebirth)</span><strong style="color:#F8FAFC">${{a.cash.toLocaleString()}} / ${{rebirthCost(a.rebirths).toLocaleString()}}c</strong></div>
        <div style="display:flex;justify-content:space-between;padding:4px 0;color:#94A3B8;"><span>Passive Income</span><strong style="color:#34D399">+${{agentPassiveRate(a)}}/s (${{a.rebirths + 1}}×)</strong></div>
        <div style="display:flex;justify-content:space-between;padding:4px 0;color:#94A3B8;"><span>Base Status</span><strong style="color:${{a.lockedFor>0 && purgeTimer<=0 ? '#34D399' : '#F87171'}}">${{a.lockedFor>0 && purgeTimer<=0 ? 'LOCKED' : 'OPEN'}}</strong></div>
        <div style="display:flex;justify-content:space-between;padding:4px 0;color:#94A3B8;"><span>Steals W / L / Slaps</span><strong style="color:#F8FAFC">${{a.stealsWon}} / ${{a.stealsLost}} / ${{a.slapsLanded}}</strong></div>
        <div style="display:flex;justify-content:space-between;padding:4px 0;color:#94A3B8;"><span>Vendetta</span><strong style="color:#C4B5FD">${{grudgeText}}</strong></div>
      </div>
      <div class="card">
        <div class="sec-label"><span>Base Slots (${{a.items.length}}/${{a.maxSlots}})</span></div>
        <ul style="list-style:none;">${{invHtml}}</ul>
      </div>
    `;
  }}
}}

function setTab(tab) {{
  activeTab = tab;
  document.querySelectorAll(".side-tab").forEach(b => b.classList.toggle("active", b.dataset.tab === tab));
  renderSide();
}}

// --- Main 60fps Loop ---
let lastTs = performance.now();
function loop(ts) {{
  const dt = Math.min(0.05, (ts - lastTs) / 1000);
  lastTs = ts;

  if (toastTimer > 0) {{
    toastTimer -= dt;
    if (toastTimer <= 0) document.getElementById("toast").classList.remove("show");
  }}

  if (running) {{
    const dtScaled = dt * speed;
    chaosEnergy = Math.min(100, chaosEnergy + dtScaled * 4.5);

    if (!endlessMode) {{
      roundTimeLeft -= dt;
      if (roundTimeLeft <= 0) {{
        roundTimeLeft = 0;
        updateHud();
        finishRound();
      }}
    }}

    simAccum += dtScaled;
    const tickStep = 0.25;
    while (simAccum >= tickStep) {{
      simAccum -= tickStep;
      simTick(tickStep);
    }}
  }}

  updateEntities(dt);

  for (let i = projectiles.length - 1; i >= 0; i--) {{
    projectiles[i].t += dt * projectiles[i].speed;
    if (projectiles[i].t >= 1) projectiles.splice(i, 1);
  }}
  for (let i = rings.length - 1; i >= 0; i--) {{
    rings[i].r += (rings[i].maxR - rings[i].r) * Math.min(1, dt * 6);
    rings[i].alpha -= dt * 1.4;
    if (rings[i].alpha <= 0.02) rings.splice(i, 1);
  }}
  for (let i = rituals.length - 1; i >= 0; i--) {{
    rituals[i].life -= dt;
    if (rituals[i].life <= 0) rituals.splice(i, 1);
  }}
  for (let i = lightningBolts.length - 1; i >= 0; i--) {{
    lightningBolts[i].life -= dt;
    if (lightningBolts[i].life <= 0) lightningBolts.splice(i, 1);
  }}
  for (let i = floats.length - 1; i >= 0; i--) {{
    floats[i].y -= dt * 24;
    floats[i].life -= dt * 0.9;
    if (floats[i].life <= 0) floats.splice(i, 1);
  }}

  renderCanvas(ts / 1000);

  uiAccum += dt;
  if (uiAccum >= 0.22) {{
    uiAccum = 0;
    updateHud();
    if (activeTab !== "house") renderSide();
  }}

  requestAnimationFrame(loop);
}}

// --- Controls ---
canvas.addEventListener("click", e => {{
  const rect = canvas.getBoundingClientRect();
  const wx = (e.clientX - rect.left - W / 2) / zoom;
  const wy = (e.clientY - rect.top - H / 2) / zoom;
  for (const a of agents) {{
    if (Math.hypot(wx - a.x, wy - a.y) <= 22) {{
      selectedAgentId = a.id;
      setTab("agent");
      return;
    }}
  }}
}});

document.querySelectorAll(".side-tab").forEach(b => b.addEventListener("click", () => setTab(b.dataset.tab)));
document.getElementById("btnPlay").addEventListener("click", e => {{
  running = !running;
  e.target.textContent = running ? "Pause" : "Resume";
}});
const speeds = [1, 2, 4, 8];
document.getElementById("btnSpeed").addEventListener("click", e => {{
  const nextIdx = (speeds.indexOf(speed) + 1) % speeds.length;
  speed = speeds[nextIdx];
  e.target.textContent = `${{speed}}×`;
}});
document.getElementById("btnNewRound").addEventListener("click", () => {{ roundNumber += 1; initRound(false); }});
document.getElementById("btnAutoChaos").addEventListener("click", e => {{
  autoChaos = !autoChaos;
  e.target.textContent = `Auto Chaos: ${{autoChaos ? "ON" : "OFF"}}`;
  e.target.classList.toggle("active", autoChaos);
}});
document.getElementById("btnSound").addEventListener("click", e => {{
  soundEnabled = !soundEnabled;
  e.target.textContent = `Sound: ${{soundEnabled ? "ON" : "OFF"}}`;
  e.target.classList.toggle("active", soundEnabled);
  if (soundEnabled) playSfx("drop");
}});

document.getElementById("pwPurge").addEventListener("click", () => triggerPurge(false));
document.getElementById("pwWeather").addEventListener("click", () => triggerAdminWeather(false));
document.getElementById("pwDrop").addEventListener("click", () => triggerMythicDrop(false));
document.getElementById("pwBounty").addEventListener("click", () => triggerDoubleBounty(false));
document.getElementById("pwStim").addEventListener("click", () => triggerStimulus(false));
document.getElementById("pwCrash").addEventListener("click", () => triggerCrash(false));
document.getElementById("btnNextRound").addEventListener("click", () => {{ roundNumber += 1; initRound(false); }});
document.getElementById("btnEndless").addEventListener("click", () => {{
  endlessMode = true; running = true;
  document.getElementById("overlay").classList.remove("show");
  document.getElementById("btnPlay").textContent = "Pause";
}});

initRound(false);
requestAnimationFrame(loop);
</script>
</body>
</html>"""
