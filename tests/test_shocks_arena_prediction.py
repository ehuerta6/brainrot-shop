import pytest

from app.simulation import (
    SimulationAnalytics,
    SimulationConfig,
    SimulationEngine,
    build_arena_config,
    build_graph_payload,
    render_live_arena_html,
    run_strategy_experiment,
)
from app.simulation.engine import STRATEGIES
from app.simulation.models import InteractionEvent

# --- Issue #19: Market Shocks / God Mode ---


def test_purge_day_unlocks_all_bases_and_logs_shock():
    sim = SimulationEngine(SimulationConfig(seed=3, population=10, item_count=20, duration=5, steal_mode=True))
    sim.step()
    for agent in sim.agents.values():
        agent.lock_until_day = sim.current_day + 3

    shock = sim.trigger_purge_day()
    assert shock.kind == "purge_day"
    assert all(not agent.is_locked(sim.current_day) for agent in sim.agents.values())
    assert sim.shocks[-1] == shock

    for agent in sim.agents.values():
        agent.lock_until_day = sim.current_day + 3
    state = sim.step()
    assert state.day == shock.day
    assert all(not agent.is_locked(state.day) for agent in sim.agents.values())

    highlights = SimulationAnalytics(sim).highlights(limit=5)
    assert highlights[0]["kind"] == "purge_day"

    payload = build_graph_payload(sim)
    assert len(payload["shocks"]) == 1
    assert payload["shocks"][0]["kind"] == "purge_day"


def test_hype_wave_multiplies_reference_price_deterministically():
    cfg = SimulationConfig(seed=7, population=12, item_count=30, duration=10, steal_mode=True)
    sim_a = SimulationEngine(cfg)
    sim_b = SimulationEngine(cfg)
    target_type = next(iter(sim_a.type_supply))

    before = sim_a.reference_price(target_type)
    shock_a = sim_a.trigger_hype_wave(item_type=target_type, multiplier=2.5)
    shock_b = sim_b.trigger_hype_wave(item_type=target_type, multiplier=2.5)

    assert shock_a == shock_b
    assert sim_a.reference_price(target_type) == max(1, round(before * 2.5))
    assert sim_a.hype_multipliers[target_type] == 2.5


def test_supply_drop_adds_items_and_preserves_supply_invariants():
    sim = SimulationEngine(
        SimulationConfig(
            seed=5,
            population=10,
            starting_coins=10_000,
            item_count=20,
            duration=5,
            steal_mode=True,
        )
    )
    initial_items = len(sim.items)
    initial_supply = sum(sim.type_supply.values())
    initial_wealth = sum(agent.cash for agent in sim.agents.values()) + sim.shop_cash

    shock = sim.trigger_supply_drop(count=3, discount=0.7)
    assert shock.kind == "supply_drop"
    assert len(sim.items) == initial_items + 3
    assert sum(sim.type_supply.values()) == initial_supply + 3
    shop_listings = [listing for listing in sim.listings.values() if listing.seller_id == 0]
    assert len(shop_listings) == 3
    listing = shop_listings[0]
    item = sim.items[listing.item_id]
    assert item.owner_id == 0
    assert listing.price < item.base_value

    buyer = sim.agents[1]
    cash_before = buyer.cash
    trade = sim._execute_purchase(listing.listing_id, buyer.agent_id, day=1)
    assert trade.seller_id == 0
    assert item.owner_id == buyer.agent_id
    assert buyer.cash == cash_before - listing.price
    assert sim.shop_cash == listing.price
    assert sum(agent.cash for agent in sim.agents.values()) + sim.shop_cash == initial_wealth
    assert sim.events[-1].kind == "shop_buy"


def test_purge_day_is_visible_in_daily_shock_chart_data():
    sim = SimulationEngine(
        SimulationConfig(seed=3, population=10, item_count=20, duration=5, steal_mode=True)
    )
    shock = sim.trigger_purge_day()
    sim.step()

    daily = SimulationAnalytics(sim).daily_sales()
    assert daily[0]["day"] == shock.day
    assert daily[0]["shock_count"] == 1


def test_cash_shock_stimulus_and_crash_floor_at_zero():
    sim = SimulationEngine(SimulationConfig(seed=2, population=6, starting_coins=20, item_count=12, duration=5))
    before = sum(a.cash for a in sim.agents.values())

    stim = sim.trigger_cash_shock(delta_per_agent=50)
    assert stim.kind == "stimulus"
    assert sum(a.cash for a in sim.agents.values()) == before + 6 * 50

    crash = sim.trigger_cash_shock(delta_per_agent=-1000)
    assert crash.kind == "crash"
    assert all(a.cash == 0 for a in sim.agents.values())
    assert sum(a.cash for a in sim.agents.values()) == 0


def test_market_shocks_cannot_change_a_completed_run():
    sim = SimulationEngine(
        SimulationConfig(seed=2, population=4, item_count=4, duration=1)
    ).run()

    with pytest.raises(ValueError, match="active simulation run"):
        sim.trigger_cash_shock(delta_per_agent=50)


# --- Issue #22: Strategy Arena, Mix & Economy Metrics ---


def test_strategy_mix_validation_and_assignment():
    mix = {
        "collector": 4,
        "trader": 3,
        "hoarder": 2,
        "follower": 1,
        "random": 0,
    }
    sim = SimulationEngine(SimulationConfig(seed=1, population=10, item_count=20, duration=3, strategy_mix=mix))
    counts = {s: sum(a.strategy == s for a in sim.agents.values()) for s in STRATEGIES}
    assert counts == mix

    try:
        SimulationConfig(population=10, strategy_mix={"collector": 5})
        assert False, "expected ValueError for mismatched strategy_mix sum"
    except ValueError:
        pass

    try:
        SimulationConfig(population=10, strategy_mix={"unknown": 10})
        assert False, "expected ValueError for unknown strategy"
    except ValueError:
        pass


def test_gini_and_turnover_metrics_and_edge_cases():
    empty_sim = SimulationEngine(SimulationConfig(seed=0, population=5, starting_coins=0, item_count=0, duration=2))
    empty_econ = SimulationAnalytics(empty_sim).economy_metrics()
    assert empty_econ["gini_coefficient"] == 0.0
    assert empty_econ["turnover_rate"] == 0.0

    equal_sim = SimulationEngine(SimulationConfig(seed=0, population=5, starting_coins=100, item_count=0, duration=2))
    assert SimulationAnalytics(equal_sim).gini_coefficient() == 0.0

    active_sim = SimulationEngine(SimulationConfig(seed=11, population=15, item_count=40, duration=20, steal_mode=True)).run()
    econ = SimulationAnalytics(active_sim).economy_metrics()
    assert 0.0 <= econ["gini_coefficient"] <= 1.0
    assert econ["turnover_rate"] >= 0.0


def test_run_strategy_experiment_reproducible_and_isolated():
    cfg = SimulationConfig(seed=4, population=10, item_count=20, duration=8, steal_mode=True)
    res_a = run_strategy_experiment(cfg, num_seeds=3)
    res_b = run_strategy_experiment(cfg, num_seeds=3)

    assert res_a == res_b
    assert res_a["num_seeds"] == 3
    assert len(res_a["runs"]) == 3
    assert sum(r["win_count"] for r in res_a["summary"]) == 3


# --- Issue #20: Spectator Pick / Prediction Mode ---


def test_evaluate_prediction_agent_and_strategy_and_none():
    sim = SimulationEngine(SimulationConfig(seed=9, population=10, item_count=25, duration=5, steal_mode=True))
    analytics = SimulationAnalytics(sim)
    assert analytics.evaluate_prediction(None) is None

    mid_agent = analytics.evaluate_prediction({"kind": "agent", "target": 1})
    assert mid_agent is not None
    assert mid_agent["kind"] == "agent"
    assert mid_agent["is_complete"] is False
    assert mid_agent["won"] is False
    assert mid_agent["wealth_delta"] == 0
    assert mid_agent["raid_alerts"] == []

    sim.run()
    top_agent_id = analytics.leaderboard(top_n=1, bottom_n=0)["top"][0]["agent_id"]
    won_agent = analytics.evaluate_prediction({"kind": "agent", "target": top_agent_id})
    assert won_agent["is_complete"] is True
    assert won_agent["won"] is True
    sim.events.append(
        InteractionEvent(
            day=sim.current_day,
            kind="steal_success",
            actor_id=next(aid for aid in sim.agents if aid != top_agent_id),
            target_id=top_agent_id,
            item_id=1,
            item_type="tiki_toki_tamborin",
            value=20,
        )
    )
    won_agent = analytics.evaluate_prediction({"kind": "agent", "target": top_agent_id})
    assert won_agent["raid_alerts"]
    assert won_agent["wealth_delta"] == (
        won_agent["wealth"] - sim.starting_wealth_by_agent[top_agent_id]
    )

    top_strat = min(
        analytics.strategy_comparison(),
        key=lambda r: (-r["median_wealth"], r["strategy"]),
    )["strategy"]
    won_strat = analytics.evaluate_prediction({"kind": "strategy", "target": top_strat})
    assert won_strat["is_complete"] is True
    assert won_strat["won"] is True
    assert isinstance(won_strat["rank_delta"], int)
    assert isinstance(won_strat["wealth_delta"], int)
    assert won_strat["raid_alerts"]


def test_prediction_reports_strategy_with_no_agents():
    sim = SimulationEngine(
        SimulationConfig(
            seed=1,
            population=4,
            item_count=0,
            type_count=1,
            duration=2,
            strategy_mix={"collector": 4},
        )
    )

    result = SimulationAnalytics(sim).evaluate_prediction(
        {"kind": "strategy", "target": "trader"}
    )

    assert result is not None
    assert result["no_agents"] is True
    assert result["is_complete"] is False


def test_live_arena_config_and_html_render():
    cfg = build_arena_config(
        SimulationConfig(
            seed=42,
            population=5,
            starting_coins=0,
            item_count=12,
            type_count=6,
            preference_interval=8,
            duration=35,
            steal_mode=False,
        ),
        days_per_tick=4,
        auto_start=False,
        spectator_pick={"kind": "agent", "target": 3},
        arena_nonce=7,
    )
    assert cfg["seed"] == 42
    assert cfg["population"] == 5
    assert cfg["startingCoins"] == 0
    assert cfg["itemCount"] == 12
    assert cfg["duration"] == 35
    assert cfg["preferenceInterval"] == 8
    assert cfg["stealMode"] is False
    assert cfg["speedMultiplier"] == 4
    assert cfg["autoStart"] is False
    assert cfg["spectatorPick"] == {"kind": "agent", "target": 3}
    assert cfg["arenaNonce"] == 7
    assert len(cfg["catalog"]) == 6

    html = render_live_arena_html(cfg, height=700)
    assert 'id="arena"' in html
    assert "Admin Weather" in html
    assert "spawnConveyorUnit" in html
    assert "startCarryHeist" in html
    assert "tryRebirth" in html
    assert "tryRitualTriangle" in html
    assert "itemEffectiveRate" in html
    assert '"stealMode": false' in html
    assert '"speedMultiplier": 4' in html
