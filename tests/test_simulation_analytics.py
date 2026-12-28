from copy import deepcopy
from statistics import median

from simulation.analytics import SimulationAnalytics
from simulation.engine import SimulationConfig, SimulationEngine
from simulation.models import DayState, Listing, Trade


def _simulation_with_sales_and_quiet_day():
    simulation = SimulationEngine(
        SimulationConfig(
            seed=14,
            population=3,
            starting_coins=100,
            item_count=6,
            type_count=2,
            duration=3,
        )
    )
    sale_items = [
        item for item in simulation.items.values()
        if item.item_type == "tiki_toki_tamborin"
    ][:2]

    for day, (item, price) in enumerate(zip(sale_items, (8, 12)), start=1):
        seller_id = item.owner_id
        buyer_id = next(
            agent_id for agent_id in simulation.agents
            if agent_id != seller_id
        )
        listing_id = len(simulation.listings) + 1
        simulation.listings[listing_id] = Listing(
            listing_id, item.item_id, seller_id, price, day
        )
        trade = simulation._execute_purchase(listing_id, buyer_id, day)
        simulation.daily_history.append(
            DayState(
                day,
                (trade,),
                sum(agent.cash for agent in simulation.agents.values()),
                0,
            )
        )

    unsold_item = next(
        item for item in simulation.items.values()
        if item.item_type == "pizzapuma_mozzarelli"
    )
    listing_id = len(simulation.listings) + 1
    simulation.listings[listing_id] = Listing(
        listing_id, unsold_item.item_id, unsold_item.owner_id, 100, 2
    )
    simulation.current_day = 3
    simulation.daily_history.append(
        DayState(
            day=3,
            trades=(),
            total_cash=sum(agent.cash for agent in simulation.agents.values()),
            active_listings=1,
        )
    )
    return simulation


def test_daily_sales_ignore_unsold_listings_and_keep_quiet_days():
    analytics = SimulationAnalytics(_simulation_with_sales_and_quiet_day())
    daily_sales = analytics.daily_sales()

    assert daily_sales == [
        {"day": 1, "sale_count": 1, "volume": 8, "shock_count": 0},
        {"day": 2, "sale_count": 1, "volume": 12, "shock_count": 0},
        {"day": 3, "sale_count": 0, "volume": 0, "shock_count": 0},
    ]
    assert sum(day["sale_count"] for day in daily_sales) == 2
    assert sum(day["volume"] for day in daily_sales) == 20


def test_reference_prices_and_price_history_use_completed_sales_only():
    analytics = SimulationAnalytics(_simulation_with_sales_and_quiet_day())

    assert analytics.reference_prices()["tiki_toki_tamborin"] == {
        "price": 10,
        "uses_base_value_estimate": False,
    }
    assert analytics.reference_prices()["pizzapuma_mozzarelli"]["uses_base_value_estimate"]
    assert analytics.price_history_by_type()["tiki_toki_tamborin"] == [
        {"day": 1, "price": 8},
        {"day": 2, "price": 12},
    ]
    assert analytics.price_history_by_type()["pizzapuma_mozzarelli"] == []


def test_type_without_items_has_no_reference_price_or_base_estimate():
    analytics = SimulationAnalytics(
        SimulationEngine(
            SimulationConfig(population=3, item_count=1, type_count=3)
        )
    )

    assert analytics.reference_prices()["pizzapuma_mozzarelli"] == {
        "price": None,
        "uses_base_value_estimate": False,
    }


def test_agent_wealth_marks_base_value_estimates_and_includes_inventory():
    analytics = SimulationAnalytics(_simulation_with_sales_and_quiet_day())
    summaries = analytics.agent_summaries()
    unsold_item = next(
        item for item in analytics.simulation.items.values()
        if item.item_type == "pizzapuma_mozzarelli"
    )
    owner_summary = next(
        summary for summary in summaries
        if summary["agent_id"] == unsold_item.owner_id
    )

    assert owner_summary["uses_base_value_estimate"]
    assert any(
        item["item_id"] == unsold_item.item_id
        and item["uses_base_value_estimate"]
        for item in owner_summary["inventory"]
    )
    assert owner_summary["estimated_wealth"] == (
        owner_summary["cash"] + owner_summary["inventory_value"]
    )


def test_wealth_distribution_and_strategy_comparison_are_reported():
    analytics = SimulationAnalytics(_simulation_with_sales_and_quiet_day())
    summaries = analytics.agent_summaries()
    distribution = analytics.wealth_distribution()
    traded_agents = {
        agent_id
        for trade in analytics.simulation.trades
        for agent_id in (trade.buyer_id, trade.seller_id)
    }

    assert [row["estimated_wealth"] for row in distribution] == sorted(
        row["estimated_wealth"] for row in summaries
    )
    for comparison in analytics.strategy_comparison():
        group = [
            summary for summary in summaries
            if summary["strategy"] == comparison["strategy"]
        ]
        assert comparison["median_wealth"] == median(
            summary["estimated_wealth"] for summary in group
        )
        assert comparison["trade_participant_count"] == sum(
            summary["agent_id"] in traded_agents for summary in group
        )
        assert 0 <= comparison["trade_participation_rate"] <= 1


def test_reading_analytics_does_not_change_simulation_state():
    simulation = _simulation_with_sales_and_quiet_day()
    analytics = SimulationAnalytics(simulation)
    before = deepcopy(
        (
            simulation.current_day,
            simulation.agents,
            simulation.items,
            simulation.listings,
            simulation.trades,
            simulation.daily_history,
        )
    )

    analytics.daily_sales()
    analytics.price_history_by_type()
    analytics.reference_prices()
    analytics.agent_summaries()
    analytics.wealth_distribution()
    analytics.strategy_comparison()
    analytics.brainrot_market_stats()

    assert before == (
        simulation.current_day,
        simulation.agents,
        simulation.items,
        simulation.listings,
        simulation.trades,
        simulation.daily_history,
    )


def test_brainrot_market_stats_report_empty_supply_without_inventing_values():
    analytics = SimulationAnalytics(
        SimulationEngine(
            SimulationConfig(population=3, item_count=0, type_count=2)
        )
    )

    first = analytics.brainrot_market_stats()[0]

    assert first["name"] == "Tiki Toki Tamborín"
    assert first["rarity"] == "Common"
    assert first["supply_count"] == 0
    assert first["owner_count"] == 0
    assert first["sale_count"] == 0
    assert first["observed_reference_price"] is None
    assert first["base_value_estimate"] is None
    assert first["price_change_percent"] is None


def test_brainrot_market_stats_distinguish_estimates_from_observed_sales():
    simulation = SimulationEngine(
        SimulationConfig(population=3, item_count=1, type_count=2)
    )
    analytics = SimulationAnalytics(simulation)

    stats = analytics.brainrot_market_stats()
    held = next(row for row in stats if row["supply_count"] == 1)
    absent = next(row for row in stats if row["supply_count"] == 0)

    assert held["owner_count"] == 1
    assert held["sale_count"] == 0
    assert held["observed_reference_price"] is None
    assert held["base_value_estimate"] is not None
    assert held["price_change_percent"] is None
    assert absent["owner_count"] == 0
    assert absent["base_value_estimate"] is None


def test_brainrot_market_stats_follow_sales_and_current_ownership():
    simulation = SimulationEngine(
        SimulationConfig(population=3, item_count=2, type_count=1)
    )
    item_ids = list(simulation.items)
    first_agent, second_agent = list(simulation.agents)[:2]
    for item_id in item_ids:
        simulation.items[item_id].owner_id = first_agent
    item = simulation.items[item_ids[0]]
    simulation.listings[1] = Listing(
        1, item.item_id, first_agent, 25, 1
    )
    trade = simulation._execute_purchase(1, second_agent, 1)
    stats = SimulationAnalytics(simulation).brainrot_market_stats()[0]

    assert stats["name"] == trade.brainrot_name
    assert stats["rarity"] == trade.rarity
    assert stats["supply_count"] == 2
    assert stats["owner_count"] == 2
    assert stats["sale_count"] == 1
    assert stats["trade_volume"] == 25
    assert stats["observed_reference_price"] == 25
    assert stats["price_change_percent"] is None


def test_brainrot_price_movement_requires_two_complete_trade_windows():
    simulation = SimulationEngine(
        SimulationConfig(population=3, item_count=1, type_count=1)
    )
    item = next(iter(simulation.items.values()))
    simulation.trades = [
        Trade(day=index + 1, item_id=item.item_id, item_type=item.item_type,
              buyer_id=1, seller_id=2, price=10 if index < 5 else 20)
        for index in range(10)
    ]

    stats = SimulationAnalytics(simulation).brainrot_market_stats()[0]

    assert stats["price_change_percent"] == 100.0
