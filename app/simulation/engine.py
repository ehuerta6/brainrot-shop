import random
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from statistics import median

from .catalog import BRAINROT_CATALOG, get_brainrot
from .models import (
    Agent,
    DayState,
    InteractionEvent,
    Item,
    Listing,
    MarketShock,
    Trade,
)

STRATEGIES = ("collector", "trader", "hoarder", "follower", "random")

RARITY_WEIGHTS = {
    "Common": 5,
    "Rare": 4,
    "Epic": 3,
    "Legendary": 2,
    "Mythic": 1,
}


@dataclass(frozen=True)
class SimulationConfig:
    seed: int = 0
    population: int = 50
    starting_coins: int = 100
    item_count: int = 150
    type_count: int = 10
    preference_interval: int = 7
    duration: int = 365
    steal_mode: bool = False
    strategy_mix: dict[str, int] | None = None

    def __post_init__(self):
        integer_settings = {
            "seed": self.seed,
            "population": self.population,
            "starting_coins": self.starting_coins,
            "item_count": self.item_count,
            "type_count": self.type_count,
            "preference_interval": self.preference_interval,
            "duration": self.duration,
        }
        for name, value in integer_settings.items():
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an integer")

        if self.population < 2:
            raise ValueError("population must be at least 2")
        if self.starting_coins < 0:
            raise ValueError("starting_coins cannot be negative")
        if self.item_count < 0:
            raise ValueError("item_count cannot be negative")
        if self.type_count < 1:
            raise ValueError("type_count must be at least 1")
        if self.type_count > len(BRAINROT_CATALOG):
            raise ValueError(
                f"type_count cannot exceed the {len(BRAINROT_CATALOG)} "
                "brainrots in the catalog"
            )
        if self.preference_interval < 1:
            raise ValueError("preference_interval must be at least 1")
        if self.duration < 1:
            raise ValueError("duration must be at least 1")

        if self.strategy_mix is not None:
            for strat, count in self.strategy_mix.items():
                if strat not in STRATEGIES:
                    raise ValueError(f"unknown strategy in strategy_mix: {strat}")
                if isinstance(count, bool) or not isinstance(count, int):
                    raise TypeError(f"strategy_mix[{strat}] must be an integer")
                if count < 0:
                    raise ValueError(f"strategy_mix[{strat}] cannot be negative")
            if sum(self.strategy_mix.values()) != self.population:
                raise ValueError(
                    "strategy_mix counts must sum to population"
                )


class SimulationPurchaseError(ValueError):
    """Raised when a simulated listing cannot be purchased."""


class SimulationEngine:
    def __init__(self, config: SimulationConfig | None = None):
        self.config = config or SimulationConfig()
        self.random = random.Random(self.config.seed)
        self.current_day = 0
        self.agents: dict[int, Agent] = {}
        self.items: dict[int, Item] = {}
        self.listings: dict[int, Listing] = {}
        self.trades: list[Trade] = []
        self.events: list[InteractionEvent] = []
        self.shocks: list[MarketShock] = []
        self.hype_multipliers: dict[str, float] = {}
        self.shop_cash = 0
        self.purge_until_day = 0
        self.daily_history: list[DayState] = []
        self.previous_ranks: dict[int, int] = {}
        self.previous_strategy_ranks: dict[str, int] = {}

        # In-memory indexes to avoid O(N) / O(L^2) full scans on each step
        self._active_listing_ids: set[int] = set()
        self._active_item_ids: set[int] = set()
        self._active_counts_by_type: Counter[str] = Counter()
        self._recent_prices_by_type: dict[str, deque[int]] = defaultdict(
            lambda: deque(maxlen=5)
        )
        self._recent_trade_types: deque[str] = deque(maxlen=50)
        self._base_values_by_type: dict[str, int] = {}
        self._synced_listings_len = 0
        self._synced_trades_len = 0

        self.type_supply = self._create_type_supply()
        self._create_agents()
        self._create_items()
        self.starting_wealth_by_agent = self._wealth_by_agent()
        self.starting_wealth_by_strategy = self._strategy_median_wealth(
            self.starting_wealth_by_agent
        )

    def _sync_listing_indexes(self) -> None:
        if len(self.listings) == self._synced_listings_len:
            return
        self._active_listing_ids.clear()
        self._active_item_ids.clear()
        self._active_counts_by_type.clear()
        for listing_id, listing in self.listings.items():
            if listing.is_active:
                self._active_listing_ids.add(listing_id)
                self._active_item_ids.add(listing.item_id)
                item = self.items.get(listing.item_id)
                if item is not None:
                    self._active_counts_by_type[item.item_type] += 1
        self._synced_listings_len = len(self.listings)

    def _sync_trade_indexes(self) -> None:
        if len(self.trades) == self._synced_trades_len:
            return
        self._recent_prices_by_type.clear()
        self._recent_trade_types.clear()
        for trade in self.trades:
            self._recent_prices_by_type[trade.item_type].append(trade.price)
            self._recent_trade_types.append(trade.item_type)
        self._synced_trades_len = len(self.trades)

    def _add_listing(self, listing: Listing) -> None:
        self._sync_listing_indexes()
        self.listings[listing.listing_id] = listing
        if listing.is_active:
            self._active_listing_ids.add(listing.listing_id)
            self._active_item_ids.add(listing.item_id)
            self._active_counts_by_type[self.items[listing.item_id].item_type] += 1
        self._synced_listings_len = len(self.listings)

    def _deactivate_listing(self, listing: Listing) -> None:
        if not listing.is_active:
            return
        listing.is_active = False
        self._active_listing_ids.discard(listing.listing_id)
        self._active_item_ids.discard(listing.item_id)
        item = self.items.get(listing.item_id)
        if item is not None:
            item_type = item.item_type
            if self._active_counts_by_type[item_type] > 0:
                self._active_counts_by_type[item_type] -= 1

    def _compute_wealth_ranks(self) -> dict[int, int]:
        wealth_by_agent = self._wealth_by_agent()
        ordered = sorted(
            self.agents.values(),
            key=lambda agent: (
                -wealth_by_agent[agent.agent_id],
                -agent.cash,
                agent.agent_id,
            ),
        )
        return {
            agent.agent_id: rank
            for rank, agent in enumerate(ordered, start=1)
        }

    def _wealth_by_agent(self) -> dict[int, int]:
        inventory_value: dict[int, int] = defaultdict(int)
        price_cache: dict[str, int] = {}
        for item in self.items.values():
            price = price_cache.get(item.item_type)
            if price is None:
                price = self.reference_price(item.item_type) or 0
                price_cache[item.item_type] = price
            inventory_value[item.owner_id] += price

        return {
            agent.agent_id: agent.cash + inventory_value[agent.agent_id]
            for agent in self.agents.values()
        }

    def _strategy_median_wealth(
        self, wealth_by_agent: dict[int, int]
    ) -> dict[str, float]:
        wealths_by_strategy: dict[str, list[int]] = defaultdict(list)
        for agent in self.agents.values():
            wealths_by_strategy[agent.strategy].append(
                wealth_by_agent[agent.agent_id]
            )
        return {
            strategy: float(median(values))
            for strategy, values in wealths_by_strategy.items()
        }

    def _compute_strategy_ranks(self) -> dict[str, int]:
        medians = self._strategy_median_wealth(self._wealth_by_agent())
        ordered = sorted(medians, key=lambda name: (-medians[name], name))
        return {strategy: rank for rank, strategy in enumerate(ordered, start=1)}

    # --- God Mode / Market Shock triggers (Issue #19) ---

    def _require_active_run_for_shock(self) -> None:
        if self.current_day >= self.config.duration:
            raise ValueError("market shocks require an active simulation run")

    def trigger_purge_day(self) -> MarketShock:
        """Unlock every agent base for the next complete simulation day."""
        self._require_active_run_for_shock()
        self.purge_until_day = min(
            self.config.duration,
            max(self.current_day + 1, self.purge_until_day),
        )
        for agent in self.agents.values():
            agent.lock_until_day = 0
        shock = MarketShock(
            day=min(self.current_day + 1, self.config.duration),
            kind="purge_day",
            label="Purge Day",
            detail="All base locks disabled across the server.",
            amount=len(self.agents),
        )
        self.shocks.append(shock)
        return shock

    def trigger_hype_wave(
        self,
        item_type: str | None = None,
        multiplier: float = 2.5,
    ) -> MarketShock:
        """Multiply the reference value of a chosen or random brainrot."""
        self._require_active_run_for_shock()
        if multiplier <= 0:
            raise ValueError("multiplier must be positive")
        active_types = [t for t, c in self.type_supply.items() if c > 0]
        if item_type is None:
            pool = active_types or list(self.type_supply)
            item_type = self.random.choice(pool)
        elif item_type not in self.type_supply:
            raise ValueError(f"unknown brainrot type in run: {item_type}")

        self.hype_multipliers[item_type] = multiplier
        name = get_brainrot(item_type).name
        shock = MarketShock(
            day=self.current_day,
            kind="hype_wave",
            label="Hype Wave",
            detail=f"{name} surged to {multiplier:.1f}x reference value.",
            target_type=item_type,
            amount=round(multiplier * 100),
        )
        self.shocks.append(shock)
        return shock

    def trigger_supply_drop(
        self,
        count: int = 3,
        discount: float = 0.7,
    ) -> MarketShock:
        """Spawn discounted high-rarity brainrots into the simulation."""
        self._require_active_run_for_shock()
        if count < 1:
            raise ValueError("supply drop count must be at least 1")
        if discount <= 0 or discount > 1:
            raise ValueError("discount must be in (0, 1]")

        high_rarity = [
            b for b in BRAINROT_CATALOG
            if b.rarity in ("Mythic", "Legendary", "Epic")
        ]
        selected = sorted(high_rarity, key=lambda b: b.base_value, reverse=True)

        dropped_names = []
        next_item_id = max(self.items, default=0) + 1
        for i in range(count):
            brainrot = selected[i % len(selected)]
            owner_id = 0
            base_val = brainrot.base_value
            self.items[next_item_id] = Item(
                item_id=next_item_id,
                item_type=brainrot.brainrot_id,
                owner_id=owner_id,
                base_value=base_val,
            )
            self.type_supply[brainrot.brainrot_id] = (
                self.type_supply.get(brainrot.brainrot_id, 0) + 1
            )
            prev_max = self._base_values_by_type.get(brainrot.brainrot_id)
            if prev_max is None or base_val > prev_max:
                self._base_values_by_type[brainrot.brainrot_id] = base_val
            listing_id = max(self.listings, default=0) + 1
            reference_price = self.reference_price(brainrot.brainrot_id) or base_val
            self._add_listing(
                Listing(
                    listing_id=listing_id,
                    item_id=next_item_id,
                    seller_id=0,
                    price=max(1, round(reference_price * discount)),
                    created_day=self.current_day,
                )
            )
            dropped_names.append(brainrot.name)
            next_item_id += 1

        shock = MarketShock(
            day=self.current_day,
            kind="supply_drop",
            label="Supply Drop",
            detail=(
                f"Added {count} discounted rare units to shop stock "
                f"({', '.join(dropped_names[:2])})."
            ),
            amount=count,
        )
        self.shocks.append(shock)
        return shock

    def trigger_cash_shock(self, delta_per_agent: int = 50) -> MarketShock:
        """Inject (stimulus, >0) or burn (crash, <0) cash globally across agents."""
        self._require_active_run_for_shock()
        if delta_per_agent == 0:
            raise ValueError("delta_per_agent cannot be zero")

        total_delta = 0
        for agent in self.agents.values():
            new_cash = max(0, agent.cash + delta_per_agent)
            total_delta += new_cash - agent.cash
            agent.cash = new_cash

        is_stimulus = delta_per_agent > 0
        kind = "stimulus" if is_stimulus else "crash"
        label = "Stimulus" if is_stimulus else "Market Crash"
        detail = (
            f"Injected {total_delta:,} coins globally (+{delta_per_agent}/agent)."
            if is_stimulus
            else f"Burned {abs(total_delta):,} coins globally ({delta_per_agent}/agent)."
        )
        shock = MarketShock(
            day=self.current_day,
            kind=kind,
            label=label,
            detail=detail,
            amount=total_delta,
        )
        self.shocks.append(shock)
        return shock

    def step(self) -> DayState:
        if self.current_day >= self.config.duration:
            raise RuntimeError("simulation has reached its configured duration")

        self._sync_listing_indexes()
        self._sync_trade_indexes()
        self.previous_ranks = self._compute_wealth_ranks()
        self.previous_strategy_ranks = self._compute_strategy_ranks()

        day = self.current_day + 1
        first_trade = len(self.trades)
        self._update_preferences(day)
        self._cancel_stale_listings(day)
        self._revise_listings(day)

        items_by_owner: dict[int, list[Item]] = defaultdict(list)
        for item in self.items.values():
            items_by_owner[item.owner_id].append(item)

        if self.config.steal_mode:
            self._apply_passive_income(items_by_owner)
            self._manage_base_locks(day)

        most_demanded = self._most_demanded_type()
        agent_ids = list(self.agents)
        self.random.shuffle(agent_ids)
        for agent_id in agent_ids:
            self._post_items(
                self.agents[agent_id],
                day,
                items_by_owner[agent_id],
                most_demanded,
            )

        rarest_supply = min(self.type_supply.values(), default=0)
        self.random.shuffle(agent_ids)
        for agent_id in agent_ids:
            self._try_purchase(
                self.agents[agent_id],
                day,
                most_demanded,
                rarest_supply,
            )

        if self.config.steal_mode:
            self._run_steal_phase(day, agent_ids)

        self.current_day = day
        state = DayState(
            day=day,
            trades=tuple(self.trades[first_trade:]),
            total_cash=(
                sum(agent.cash for agent in self.agents.values()) + self.shop_cash
            ),
            active_listings=len(self._active_listing_ids),
        )
        self.daily_history.append(state)
        return state

    def run(self) -> "SimulationEngine":
        while self.current_day < self.config.duration:
            self.step()
        return self

    def _apply_passive_income(self, items_by_owner: dict[int, list[Item]]) -> None:
        for agent_id, agent in self.agents.items():
            earned = sum(
                max(1, item.base_value // 8)
                for item in items_by_owner.get(agent_id, ())
            )
            if earned:
                agent.cash += earned
                agent.passive_income_total += earned

    def _manage_base_locks(self, day: int) -> None:
        if day <= self.purge_until_day:
            for agent in self.agents.values():
                agent.lock_until_day = 0
            return
        for agent in self.agents.values():
            if agent.is_locked(day):
                continue
            lock_chance = {
                "hoarder": 0.65,
                "collector": 0.50,
                "trader": 0.35,
                "follower": 0.40,
                "random": 0.25,
            }[agent.strategy]
            if self.random.random() < lock_chance:
                agent.lock_until_day = day + self.random.randint(1, 3)

    def _run_steal_phase(self, day: int, agent_ids: list[int]) -> None:
        items_by_owner: dict[int, list[Item]] = defaultdict(list)
        for item in self.items.values():
            items_by_owner[item.owner_id].append(item)

        unlocked_victims = [
            agent_id
            for agent_id in agent_ids
            if not self.agents[agent_id].is_locked(day)
            and items_by_owner.get(agent_id)
        ]
        if not unlocked_victims:
            return

        self.random.shuffle(agent_ids)
        for thief_id in agent_ids:
            thief = self.agents[thief_id]
            steal_chance = {
                "random": 0.22,
                "trader": 0.16,
                "follower": 0.14,
                "collector": 0.10,
                "hoarder": 0.08,
            }[thief.strategy]
            if self.random.random() >= steal_chance:
                continue

            candidates = [
                vid for vid in unlocked_victims
                if vid != thief_id and items_by_owner.get(vid)
            ]
            if not candidates:
                break
            victim_id = self.random.choice(candidates)
            victim = self.agents[victim_id]
            target_item = max(
                items_by_owner[victim_id],
                key=lambda item: item.base_value,
            )

            if self.random.random() < 0.45:
                if target_item.item_id in self._active_item_ids:
                    for lid in list(self._active_listing_ids):
                        if self.listings[lid].item_id == target_item.item_id:
                            self._deactivate_listing(self.listings[lid])
                            break
                target_item.owner_id = thief_id
                items_by_owner[victim_id].remove(target_item)
                items_by_owner[thief_id].append(target_item)
                thief.steals_won += 1
                victim.steals_lost += 1
                victim.lock_until_day = (
                    0 if day <= self.purge_until_day else day + 2
                )
                self.events.append(
                    InteractionEvent(
                        day=day,
                        kind="steal_success",
                        actor_id=thief_id,
                        target_id=victim_id,
                        item_id=target_item.item_id,
                        item_type=target_item.item_type,
                        value=self.reference_price(target_item.item_type) or target_item.base_value,
                    )
                )
            else:
                self.events.append(
                    InteractionEvent(
                        day=day,
                        kind="steal_blocked",
                        actor_id=thief_id,
                        target_id=victim_id,
                        item_id=target_item.item_id,
                        item_type=target_item.item_type,
                        value=target_item.base_value,
                    )
                )

    def _create_type_supply(self) -> dict[str, int]:
        selected = BRAINROT_CATALOG[:self.config.type_count]
        types = [brainrot.brainrot_id for brainrot in selected]
        item_count = self.config.item_count

        if item_count <= len(types):
            counts = [0] * len(types)
            if item_count:
                counts[0] = item_count
            return dict(zip(types, counts))

        counts = [1] * len(types)
        remaining = item_count - len(types)
        weights = [RARITY_WEIGHTS.get(b.rarity, 1) for b in selected]
        total_weight = sum(weights)

        additions = [remaining * w // total_weight for w in weights]
        leftover = remaining - sum(additions)
        for index in range(leftover):
            additions[index % len(types)] += 1

        counts = [base + extra for base, extra in zip(counts, additions)]
        return dict(zip(types, counts))

    def _build_strategy_sequence(self) -> list[str]:
        if self.config.strategy_mix is None:
            return [
                STRATEGIES[index % len(STRATEGIES)]
                for index in range(self.config.population)
            ]
        seq: list[str] = []
        for strategy in STRATEGIES:
            seq.extend([strategy] * self.config.strategy_mix.get(strategy, 0))
        return seq

    def _create_agents(self) -> None:
        types = [item_type for item_type, count in self.type_supply.items() if count]
        if not types:
            types = list(self.type_supply)
        strategy_seq = self._build_strategy_sequence()
        for index in range(self.config.population):
            agent_id = index + 1
            self.agents[agent_id] = Agent(
                agent_id=agent_id,
                strategy=strategy_seq[index],
                cash=self.config.starting_coins,
                preferred_type=self.random.choice(types),
                next_preference_change_day=(
                    index % self.config.preference_interval
                ) + 1,
                lock_until_day=1 if self.config.steal_mode else 0,
            )

    def _create_items(self) -> None:
        item_types = [
            item_type
            for item_type, count in self.type_supply.items()
            for _ in range(count)
        ]
        self.random.shuffle(item_types)
        average_supply = self.config.item_count // max(1, self.config.type_count)

        for index, item_type in enumerate(item_types):
            item_id = index + 1
            scarcity = max(0, average_supply - self.type_supply[item_type])
            brainrot = get_brainrot(item_type)
            base_value = brainrot.base_value + scarcity
            owner_id = self.random.randrange(1, self.config.population + 1)
            self.items[item_id] = Item(
                item_id=item_id,
                item_type=item_type,
                owner_id=owner_id,
                base_value=base_value,
            )
            if self.config.steal_mode:
                self.events.append(
                    InteractionEvent(
                        day=0,
                        kind="shop_buy",
                        actor_id=owner_id,
                        target_id=None,
                        item_id=item_id,
                        item_type=item_type,
                        value=base_value,
                    )
                )
            previous_max = self._base_values_by_type.get(item_type)
            if previous_max is None or base_value > previous_max:
                self._base_values_by_type[item_type] = base_value

    def _update_preferences(self, day: int) -> None:
        types = [item_type for item_type, count in self.type_supply.items() if count]
        if not types:
            types = list(self.type_supply)
        for agent in self.agents.values():
            if day < agent.next_preference_change_day:
                continue
            alternatives = [
                item_type for item_type in types
                if item_type != agent.preferred_type
            ]
            if alternatives:
                agent.preferred_type = self.random.choice(alternatives)
            agent.next_preference_change_day += self.config.preference_interval

    def _owned_items(self, agent_id: int) -> list[Item]:
        return [
            item for item in self.items.values()
            if item.owner_id == agent_id
        ]

    def _is_listed(self, item_id: int) -> bool:
        self._sync_listing_indexes()
        return item_id in self._active_item_ids

    def _post_items(
        self,
        agent: Agent,
        day: int,
        owned_items: list[Item] | None = None,
        most_demanded: str | None = None,
    ) -> None:
        if owned_items is None:
            owned_items = self._owned_items(agent.agent_id)
        if most_demanded is None:
            most_demanded = self._most_demanded_type()
        owned_type_counts = Counter(item.item_type for item in owned_items)
        for item in owned_items:
            if self._is_listed(item.item_id):
                continue
            if not self._should_list(agent, item, owned_type_counts, most_demanded):
                continue

            listing_id = len(self.listings) + 1
            self._add_listing(
                Listing(
                    listing_id=listing_id,
                    item_id=item.item_id,
                    seller_id=agent.agent_id,
                    price=self._starting_price(agent, item),
                    created_day=day,
                )
            )

    def _should_list(
        self,
        agent: Agent,
        item: Item,
        owned_type_counts: Counter,
        most_demanded: str,
    ) -> bool:
        if agent.strategy == "collector":
            probability = (
                0.35 if item.item_type != agent.preferred_type
                and owned_type_counts[item.item_type] > 1 else 0.02
            )
        elif agent.strategy == "trader":
            probability = 0.55 if item.item_type != agent.preferred_type else 0.3
        elif agent.strategy == "hoarder":
            probability = 0.25 if self.type_supply[item.item_type] > 1 else 0.04
        elif agent.strategy == "follower":
            probability = 0.3 if item.item_type != most_demanded else 0.1
        else:
            probability = 0.18
        return self.random.random() < probability

    def _starting_price(self, agent: Agent, item: Item) -> int:
        markup = self._strategy_markup(agent.strategy)
        if agent.strategy == "random":
            markup = self.random.randint(0, 4)
        return self.reference_price(item.item_type) + markup

    def reference_price(self, item_type: str) -> int | None:
        """Return the latest sales median (with any hype multiplier), or base value."""
        if not self.type_supply.get(item_type, 0):
            return None
        self._sync_trade_indexes()
        recent_prices = self._recent_prices_by_type.get(item_type)
        base = (
            max(1, round(median(recent_prices)))
            if recent_prices
            else self._base_values_by_type.get(item_type)
        )
        if base is None:
            return None
        mult = self.hype_multipliers.get(item_type, 1.0)
        return max(1, round(base * mult))

    def _cancel_stale_listings(self, day: int) -> None:
        self._sync_listing_indexes()
        for listing_id in list(self._active_listing_ids):
            listing = self.listings[listing_id]
            if listing.seller_id == 0:
                continue
            agent = self.agents[listing.seller_id]
            age = day - listing.created_day
            threshold = self.config.preference_interval * (
                2 if agent.strategy in ("trader", "random") else 4
            )
            if age >= threshold:
                self._deactivate_listing(listing)

    def _revise_listings(self, day: int) -> None:
        self._sync_listing_indexes()
        step_interval = max(1, self.config.preference_interval // 2)
        for listing_id in list(self._active_listing_ids):
            listing = self.listings[listing_id]
            if listing.seller_id == 0:
                continue
            item = self.items[listing.item_id]
            agent = self.agents[listing.seller_id]
            age = day - listing.created_day
            competing = max(0, self._active_counts_by_type[item.item_type] - 1)
            markdown = age // step_interval
            listing.price = max(
                1,
                self.reference_price(item.item_type)
                + self._strategy_markup(agent.strategy)
                - markdown
                - competing,
            )

    @staticmethod
    def _strategy_markup(strategy: str) -> int:
        return {
            "collector": 1,
            "trader": 3,
            "hoarder": 5,
            "follower": 2,
            "random": 1,
        }[strategy]

    def _most_demanded_type(self) -> str:
        self._sync_trade_indexes()
        if not self._recent_trade_types:
            return ""
        counts = Counter(self._recent_trade_types)
        return max(self.type_supply, key=lambda item_type: counts[item_type])

    def _try_purchase(
        self,
        agent: Agent,
        day: int,
        most_demanded: str | None = None,
        rarest_supply: int | None = None,
    ) -> Trade | None:
        self._sync_listing_indexes()
        if most_demanded is None:
            most_demanded = self._most_demanded_type()
        if rarest_supply is None:
            rarest_supply = min(self.type_supply.values(), default=0)

        candidates = []
        for listing_id in self._active_listing_ids:
            listing = self.listings[listing_id]
            if (
                listing.seller_id == agent.agent_id
                or agent.cash < listing.price
            ):
                continue
            item = self.items[listing.item_id]
            if self._wants_item(agent, item, listing, most_demanded, rarest_supply):
                candidates.append(listing)

        if not candidates:
            return None
        candidates.sort(key=lambda listing: (listing.price, listing.listing_id))
        if agent.strategy == "random" and self.random.random() >= 0.25:
            return None
        return self._execute_purchase(candidates[0].listing_id, agent.agent_id, day)

    def _wants_item(
        self,
        agent: Agent,
        item: Item,
        listing: Listing,
        most_demanded: str,
        rarest_supply: int,
    ) -> bool:
        reference = self.reference_price(item.item_type)
        if agent.strategy == "collector":
            return (
                item.item_type == agent.preferred_type
                and listing.price <= reference * 2
            )
        if agent.strategy == "trader":
            return listing.price <= reference
        if agent.strategy == "hoarder":
            return (
                self.type_supply[item.item_type] <= rarest_supply + 1
                and listing.price <= reference * 2
            )
        if agent.strategy == "follower":
            wanted_type = most_demanded or agent.preferred_type
            return item.item_type == wanted_type and listing.price <= reference * 2
        return True

    def _execute_purchase(
        self, listing_id: int, buyer_id: int, day: int
    ) -> Trade:
        self._sync_listing_indexes()
        self._sync_trade_indexes()
        listing = self.listings.get(listing_id)
        buyer = self.agents.get(buyer_id)
        if listing is None or not listing.is_active:
            raise SimulationPurchaseError("listing is missing or inactive")
        if buyer is None:
            raise SimulationPurchaseError("buyer does not exist")
        if listing.seller_id == buyer_id:
            raise SimulationPurchaseError("agents cannot buy their own listings")
        if buyer.cash < listing.price:
            raise SimulationPurchaseError("buyer has insufficient coins")

        seller = self.agents.get(listing.seller_id)
        if seller is None and listing.seller_id != 0:
            raise SimulationPurchaseError("seller does not exist")
        item = self.items[listing.item_id]
        buyer.cash -= listing.price
        if seller is None:
            self.shop_cash += listing.price
        else:
            seller.cash += listing.price
        item.owner_id = buyer_id
        self._deactivate_listing(listing)
        trade = Trade(
            day=day,
            item_id=item.item_id,
            item_type=item.item_type,
            buyer_id=buyer_id,
            seller_id=listing.seller_id,
            price=listing.price,
        )
        self.trades.append(trade)
        self.events.append(
            InteractionEvent(
                day=day,
                kind="shop_buy" if seller is None else "trade",
                actor_id=buyer_id,
                target_id=None if seller is None else seller.agent_id,
                item_id=item.item_id,
                item_type=item.item_type,
                value=listing.price,
            )
        )
        self._recent_prices_by_type[trade.item_type].append(trade.price)
        self._recent_trade_types.append(trade.item_type)
        self._synced_trades_len = len(self.trades)
        return trade
