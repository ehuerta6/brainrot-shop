import pytest

from simulation.engine import (
    SimulationConfig,
    SimulationEngine,
    SimulationPurchaseError,
)
from simulation.models import Listing


def test_config_rejects_invalid_settings():
    with pytest.raises(ValueError, match="population must be at least 2"):
        SimulationConfig(population=1)
    with pytest.raises(ValueError, match="type_count must be at least 1"):
        SimulationConfig(type_count=0)
    with pytest.raises(ValueError, match="brainrots in the catalog"):
        SimulationConfig(type_count=11)
    with pytest.raises(ValueError, match="duration must be at least 1"):
        SimulationConfig(duration=0)


def test_default_setup_has_unequal_supply_and_one_owner_per_item():
    simulation = SimulationEngine()

    assert len(simulation.items) == 150
    assert len(simulation.agents) == 50
    assert len(set(simulation.type_supply.values())) > 1
    assert all(item.owner_id in simulation.agents for item in simulation.items.values())
    assert len({item.item_id for item in simulation.items.values()}) == 150


def test_preferences_change_on_staggered_days():
    simulation = SimulationEngine(SimulationConfig(seed=12))
    first_preference = simulation.agents[1].preferred_type
    second_preference = simulation.agents[2].preferred_type

    simulation.step()

    assert simulation.agents[1].preferred_type != first_preference
    assert simulation.agents[2].preferred_type == second_preference


def test_same_seed_reproduces_trades_and_final_state():
    config = SimulationConfig(seed=41, duration=30)
    first = SimulationEngine(config).run()
    second = SimulationEngine(config).run()

    assert first.trades == second.trades
    assert first.daily_history == second.daily_history
    assert first.agents == second.agents
    assert first.items == second.items
    assert [item.brainrot_name for item in first.items.values()] == [
        item.brainrot_name for item in second.items.values()
    ]
    assert [item.rarity for item in first.items.values()] == [
        item.rarity for item in second.items.values()
    ]


def test_default_simulation_runs_to_completion():
    simulation = SimulationEngine().run()

    assert simulation.current_day == 365
    assert len(simulation.daily_history) == 365
    assert simulation.daily_history[-1].total_cash == 50 * 100


def test_daily_steps_preserve_coins_and_single_item_owners():
    simulation = SimulationEngine(SimulationConfig(seed=27, duration=30))

    while simulation.current_day < simulation.config.duration:
        state = simulation.step()
        assert state.total_cash == 50 * 100
        assert all(agent.cash >= 0 for agent in simulation.agents.values())
        assert all(item.owner_id in simulation.agents for item in simulation.items.values())
        assert all(trade.day == state.day for trade in state.trades)

    assert simulation.daily_history[-1].day == 30
    assert simulation.trades


def test_day_without_sales_is_still_recorded():
    simulation = SimulationEngine(
        SimulationConfig(population=5, item_count=0, type_count=4, duration=1)
    )

    state = simulation.step()

    assert state.day == 1
    assert state.trades == ()
    assert state.total_cash == 5 * 100
    assert simulation.daily_history == [state]


def test_competing_buyer_cannot_complete_the_same_listing_twice():
    simulation = SimulationEngine(
        SimulationConfig(seed=5, population=3, starting_coins=20, item_count=1, type_count=1)
    )
    item = next(iter(simulation.items.values()))
    seller_id = item.owner_id
    buyer_ids = [agent_id for agent_id in simulation.agents if agent_id != seller_id]
    simulation.listings[1] = Listing(1, item.item_id, seller_id, 5, 1)

    trade = simulation._execute_purchase(1, buyer_ids[0], 1)
    with pytest.raises(SimulationPurchaseError, match="missing or inactive"):
        simulation._execute_purchase(1, buyer_ids[1], 1)

    assert trade.buyer_id == buyer_ids[0]
    assert len(simulation.trades) == 1
    assert item.owner_id == buyer_ids[0]


def test_rejected_purchases_leave_cash_ownership_and_listing_unchanged():
    simulation = SimulationEngine(
        SimulationConfig(seed=8, population=3, starting_coins=20, item_count=1, type_count=1)
    )
    item = next(iter(simulation.items.values()))
    seller_id = item.owner_id
    buyer_id = next(agent_id for agent_id in simulation.agents if agent_id != seller_id)
    listing = Listing(1, item.item_id, seller_id, 25, 1)
    simulation.listings[1] = listing
    buyer_cash = simulation.agents[buyer_id].cash
    seller_cash = simulation.agents[seller_id].cash

    with pytest.raises(SimulationPurchaseError, match="own listings"):
        simulation._execute_purchase(1, seller_id, 1)
    with pytest.raises(SimulationPurchaseError, match="insufficient coins"):
        simulation._execute_purchase(1, buyer_id, 1)

    assert simulation.agents[buyer_id].cash == buyer_cash
    assert simulation.agents[seller_id].cash == seller_cash
    assert item.owner_id == seller_id
    assert listing.is_active
    assert not simulation.trades


def test_unsold_listings_are_repriced_down_over_time():
    simulation = SimulationEngine(
        SimulationConfig(seed=9, population=3, item_count=1, type_count=1)
    )
    item = next(iter(simulation.items.values()))
    seller = simulation.agents[item.owner_id]
    listing = Listing(1, item.item_id, seller.agent_id, 50, 1)
    simulation.listings[1] = listing

    simulation._revise_listings(day=8)

    assert listing.price < 50


def test_reference_price_uses_base_value_then_completed_sale():
    simulation = SimulationEngine(
        SimulationConfig(seed=9, population=3, item_count=1, type_count=1)
    )
    item = next(iter(simulation.items.values()))
    seller_id = item.owner_id
    buyer_id = next(agent_id for agent_id in simulation.agents if agent_id != seller_id)

    assert simulation.reference_price(item.item_type) == item.base_value

    simulation.listings[1] = Listing(1, item.item_id, seller_id, 23, 1)
    trade = simulation._execute_purchase(1, buyer_id, 1)

    assert simulation.reference_price(item.item_type) == trade.price
    assert trade.brainrot_name == item.brainrot_name
    assert trade.rarity == item.rarity


def test_old_unsold_listing_is_cancelled():
    simulation = SimulationEngine(
        SimulationConfig(seed=9, population=3, item_count=1, type_count=1)
    )
    item = next(iter(simulation.items.values()))
    seller = simulation.agents[item.owner_id]
    seller.strategy = "trader"
    listing = Listing(1, item.item_id, seller.agent_id, 50, 1)
    simulation.listings[1] = listing

    simulation._cancel_stale_listings(day=15)

    assert not listing.is_active
