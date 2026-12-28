from simulation import (
    SimulationConfig,
    SimulationEngine,
    build_graph_payload,
    render_obsidian_graph_html,
)


def test_steal_mode_generates_income_locks_and_raids():
    sim = SimulationEngine(
        SimulationConfig(seed=42, population=12, item_count=30, type_count=5, duration=20, steal_mode=True)
    ).run()

    assert any(agent.passive_income_total > 0 for agent in sim.agents.values())
    assert any(ev.kind == "shop_buy" for ev in sim.events)
    assert any(ev.kind in ("steal_success", "steal_blocked") for ev in sim.events)
    assert all(item.owner_id in sim.agents for item in sim.items.values())


def test_graph_payload_and_html_render_nodes_and_edges():
    sim = SimulationEngine(
        SimulationConfig(seed=7, population=8, item_count=16, type_count=4, duration=10, steal_mode=True)
    ).run()

    payload = build_graph_payload(sim)
    assert payload["steal_mode"] is True
    assert len(payload["nodes"]) == 9  # 1 shop hub + 8 agents
    assert any(node["id"] == "shop" for node in payload["nodes"])
    assert payload["edges"]

    html = render_obsidian_graph_html(payload, height=480)
    assert '<canvas id="graph" aria-label="Fixed radial graph of shop and agents">' in html
    assert '<span class="legend-item"><span class="dot" style="background:#F59E0B"></span>Shop</span>' in html
