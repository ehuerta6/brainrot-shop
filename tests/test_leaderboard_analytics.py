from simulation.analytics import SimulationAnalytics
from simulation.engine import SimulationConfig, SimulationEngine
from simulation.models import InteractionEvent, Listing, Trade


def test_leaderboard_rank_delta_and_deterministic_tie_breaking():
    simulation = SimulationEngine(
        SimulationConfig(
            seed=10,
            population=4,
            starting_coins=100,
            item_count=0,
            type_count=2,
            duration=3,
        )
    )
    analytics = SimulationAnalytics(simulation)

    # All tied at 100 coins -> ordered deterministically by agent_id
    initial = analytics.leaderboard(top_n=4, bottom_n=2)
    assert [row["agent_id"] for row in initial["top"]] == [1, 2, 3, 4]
    assert all(row["rank_delta"] == 0 for row in initial["top"])

    # Record previous ranks, then boost Agent 4 to become #1
    simulation.previous_ranks = {1: 1, 2: 2, 3: 3, 4: 4}
    simulation.agents[4].cash = 250
    simulation.agents[1].cash = 50
    updated = analytics.leaderboard(top_n=2, bottom_n=2)

    assert updated["top"][0]["agent_id"] == 4
    assert updated["top"][0]["rank"] == 1
    assert updated["top"][0]["rank_delta"] == 3
    assert updated["bottom"][-1]["agent_id"] == 1
    assert updated["bottom"][-1]["rank"] == 4
    assert updated["bottom"][-1]["rank_delta"] == -3


def test_dynamic_titles_rivalries_and_highlights_are_seeded_and_filtered():
    config = SimulationConfig(
        seed=42,
        population=10,
        starting_coins=100,
        item_count=20,
        type_count=4,
        duration=15,
        steal_mode=True,
    )
    first = SimulationEngine(config).run()
    second = SimulationEngine(config).run()
    a1 = SimulationAnalytics(first)
    a2 = SimulationAnalytics(second)

    assert a1.leaderboard() == a2.leaderboard()
    assert a1.dynamic_titles() == a2.dynamic_titles()
    assert a1.rivalries() == a2.rivalries()
    assert a1.highlights() == a2.highlights()

    titles = {t["title"] for t in a1.dynamic_titles()}
    assert "Kingpin" in titles
    assert "Market Maker" in titles
    assert all(ev["kind"] != "shop_buy" for ev in a1.highlights(limit=20))


def test_highlights_prioritize_heists_over_routine_trades():
    simulation = SimulationEngine(
        SimulationConfig(
            seed=1,
            population=3,
            starting_coins=100,
            item_count=2,
            type_count=2,
            duration=3,
        )
    )
    simulation.events = [
        InteractionEvent(
            day=1, kind="shop_buy", actor_id=1, target_id=None,
            item_id=1, item_type="tiki_toki_tamborin", value=12,
        ),
        InteractionEvent(
            day=1, kind="trade", actor_id=2, target_id=1,
            item_id=1, item_type="tiki_toki_tamborin", value=5,
        ),
        InteractionEvent(
            day=2, kind="trade", actor_id=3, target_id=1,
            item_id=2, item_type="pizzapuma_mozzarelli", value=120,
        ),
        InteractionEvent(
            day=2, kind="steal_success", actor_id=2, target_id=3,
            item_id=2, item_type="pizzapuma_mozzarelli", value=80,
        ),
    ]
    simulation.trades = [
        Trade(day=1, item_id=1, item_type="tiki_toki_tamborin", buyer_id=2, seller_id=1, price=5),
        Trade(day=2, item_id=2, item_type="pizzapuma_mozzarelli", buyer_id=3, seller_id=1, price=120),
    ]
    highlights = SimulationAnalytics(simulation).highlights(limit=5)

    assert len(highlights) == 2
    assert highlights[0]["kind"] == "steal_success"
    assert highlights[1]["kind"] == "trade"
    assert highlights[1]["value"] == 120


def test_rivalries_weight_steals_above_trades_and_break_ties():
    simulation = SimulationEngine(
        SimulationConfig(
            seed=2,
            population=4,
            starting_coins=100,
            item_count=2,
            type_count=2,
            duration=3,
        )
    )
    simulation.events = [
        InteractionEvent(
            day=1, kind="trade", actor_id=1, target_id=2,
            item_id=1, item_type="tiki_toki_tamborin", value=10,
        ),
        InteractionEvent(
            day=1, kind="trade", actor_id=2, target_id=1,
            item_id=1, item_type="tiki_toki_tamborin", value=12,
        ),
        InteractionEvent(
            day=2, kind="steal_success", actor_id=3, target_id=4,
            item_id=2, item_type="pizzapuma_mozzarelli", value=50,
        ),
    ]
    rivalries = SimulationAnalytics(simulation).rivalries(limit=3)

    assert rivalries[0]["agent_a"] == 3
    assert rivalries[0]["agent_b"] == 4
    assert rivalries[0]["steals"] == 1
    assert rivalries[0]["intensity_score"] == 3
    assert rivalries[1]["agent_a"] == 1
    assert rivalries[1]["agent_b"] == 2
    assert rivalries[1]["trades"] == 2
    assert rivalries[1]["intensity_score"] == 2


def test_titles_omit_steal_awards_when_no_steals_occur():
    simulation = SimulationEngine(
        SimulationConfig(
            seed=5,
            population=3,
            starting_coins=100,
            item_count=1,
            type_count=1,
            duration=2,
            steal_mode=False,
        )
    )
    item = next(iter(simulation.items.values()))
    seller_id = item.owner_id
    buyer_id = next(aid for aid in simulation.agents if aid != seller_id)
    simulation.listings[1] = Listing(1, item.item_id, seller_id, 20, 1)
    simulation._execute_purchase(1, buyer_id, 1)

    titles = {t["title"] for t in SimulationAnalytics(simulation).dynamic_titles()}
    assert "Kingpin" in titles
    assert "Market Maker" in titles
    assert "Most Wanted" not in titles
    assert "Biggest Victim" not in titles
