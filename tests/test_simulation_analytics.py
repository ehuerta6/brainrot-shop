from copy import deepcopy
from statistics import median

from simulation.analytics import SimulationAnalytics
from simulation.engine import SimulationConfig, SimulationEngine
from simulation.models import DayState, Listing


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
        if item.item_type == "type-1"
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
        if item.item_type == "type-2"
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
        {"day": 1, "sale_count": 1, "volume": 8},
        {"day": 2, "sale_count": 1, "volume": 12},
        {"day": 3, "sale_count": 0, "volume": 0},
    ]
    assert sum(day["sale_count"] for day in daily_sales) == 2
    assert sum(day["volume"] for day in daily_sales) == 20


def test_reference_prices_and_price_history_use_completed_sales_only():
    analytics = SimulationAnalytics(_simulation_with_sales_and_quiet_day())

    assert analytics.reference_prices()["type-1"] == {
        "price": 10,
        "uses_base_value_estimate": False,
    }
    assert analytics.reference_prices()["type-2"]["uses_base_value_estimate"]
    assert analytics.price_history_by_type()["type-1"] == [
        {"day": 1, "price": 8},
        {"day": 2, "price": 12},
    ]
    assert analytics.price_history_by_type()["type-2"] == []


def test_type_without_items_has_no_reference_price_or_base_estimate():
    analytics = SimulationAnalytics(
        SimulationEngine(
            SimulationConfig(population=3, item_count=1, type_count=3)
        )
    )

    assert analytics.reference_prices()["type-2"] == {
        "price": None,
        "uses_base_value_estimate": False,
    }


def test_agent_wealth_marks_base_value_estimates_and_includes_inventory():
    analytics = SimulationAnalytics(_simulation_with_sales_and_quiet_day())
    summaries = analytics.agent_summaries()
    unsold_item = next(
        item for item in analytics.simulation.items.values()
        if item.item_type == "type-2"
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

    assert before == (
        simulation.current_day,
        simulation.agents,
        simulation.items,
        simulation.listings,
        simulation.trades,
        simulation.daily_history,
    )
