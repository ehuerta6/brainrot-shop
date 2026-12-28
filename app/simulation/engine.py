import random
from collections import Counter
from dataclasses import dataclass
from statistics import median

from .catalog import BRAINROT_CATALOG, get_brainrot
from .models import Agent, DayState, Item, Listing, Trade


STRATEGIES = ("collector", "trader", "hoarder", "follower", "random")


@dataclass(frozen=True)
class SimulationConfig:
    seed: int = 0
    population: int = 50
    starting_coins: int = 100
    item_count: int = 150
    type_count: int = 10
    preference_interval: int = 7
    duration: int = 365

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
                raise ValueError(f"{name} must be an integer")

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
        self.daily_history: list[DayState] = []
        self.type_supply = self._create_type_supply()
        self._create_agents()
        self._create_items()

    def step(self) -> DayState:
        if self.current_day >= self.config.duration:
            raise RuntimeError("simulation has reached its configured duration")

        day = self.current_day + 1
        first_trade = len(self.trades)
        self._update_preferences(day)
        self._cancel_stale_listings(day)
        self._revise_listings(day)

        agent_ids = list(self.agents)
        self.random.shuffle(agent_ids)
        for agent_id in agent_ids:
            self._post_items(self.agents[agent_id], day)

        self.random.shuffle(agent_ids)
        for agent_id in agent_ids:
            self._try_purchase(self.agents[agent_id], day)

        self.current_day = day
        state = DayState(
            day=day,
            trades=tuple(self.trades[first_trade:]),
            total_cash=sum(agent.cash for agent in self.agents.values()),
            active_listings=sum(
                listing.is_active for listing in self.listings.values()
            ),
        )
        self.daily_history.append(state)
        return state

    def run(self) -> "SimulationEngine":
        while self.current_day < self.config.duration:
            self.step()
        return self

    def _create_type_supply(self) -> dict[str, int]:
        types = [
            brainrot.brainrot_id
            for brainrot in BRAINROT_CATALOG[:self.config.type_count]
        ]
        counts = [0] * len(types)
        item_count = self.config.item_count

        if item_count <= len(types):
            if item_count:
                counts[0] = item_count
        else:
            per_type = max(1, item_count // (2 * len(types)))
            counts = [per_type] * len(types)
            counts[0] += item_count - sum(counts)

        return dict(zip(types, counts))

    def _create_agents(self) -> None:
        types = [item_type for item_type, count in self.type_supply.items() if count]
        if not types:
            types = list(self.type_supply)
        for index in range(self.config.population):
            agent_id = index + 1
            self.agents[agent_id] = Agent(
                agent_id=agent_id,
                strategy=STRATEGIES[index % len(STRATEGIES)],
                cash=self.config.starting_coins,
                preferred_type=self.random.choice(types),
                next_preference_change_day=(
                    index % self.config.preference_interval
                ) + 1,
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
            self.items[item_id] = Item(
                item_id=item_id,
                item_type=item_type,
                owner_id=self.random.randrange(1, self.config.population + 1),
                base_value=brainrot.base_value + scarcity,
            )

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
        return any(
            listing.is_active and listing.item_id == item_id
            for listing in self.listings.values()
        )

    def _post_items(self, agent: Agent, day: int) -> None:
        owned_items = self._owned_items(agent.agent_id)
        owned_type_counts = Counter(item.item_type for item in owned_items)
        for item in owned_items:
            if self._is_listed(item.item_id):
                continue
            if not self._should_list(agent, item, owned_type_counts):
                continue

            listing_id = len(self.listings) + 1
            self.listings[listing_id] = Listing(
                listing_id=listing_id,
                item_id=item.item_id,
                seller_id=agent.agent_id,
                price=self._starting_price(agent, item),
                created_day=day,
            )

    def _should_list(
        self, agent: Agent, item: Item, owned_type_counts: Counter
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
            probability = 0.3 if item.item_type != self._most_demanded_type() else 0.1
        else:
            probability = 0.18
        return self.random.random() < probability

    def _starting_price(self, agent: Agent, item: Item) -> int:
        markup = {
            "collector": 1,
            "trader": 3,
            "hoarder": 5,
            "follower": 2,
            "random": 0,
        }[agent.strategy]
        if agent.strategy == "random":
            markup = self.random.randint(0, 4)
        return self.reference_price(item.item_type) + markup

    def reference_price(self, item_type: str) -> int | None:
        """Return the latest sales median, or the base estimate before a sale."""
        if not self.type_supply[item_type]:
            return None
        recent_prices = [
            trade.price
            for trade in self.trades
            if trade.item_type == item_type
        ][-5:]
        if recent_prices:
            return max(1, round(median(recent_prices)))
        return max(
            item.base_value
            for item in self.items.values()
            if item.item_type == item_type
        )

    def _cancel_stale_listings(self, day: int) -> None:
        for listing in self.listings.values():
            if not listing.is_active:
                continue
            agent = self.agents[listing.seller_id]
            age = day - listing.created_day
            threshold = self.config.preference_interval * (
                2 if agent.strategy in ("trader", "random") else 4
            )
            if age >= threshold:
                listing.is_active = False

    def _revise_listings(self, day: int) -> None:
        for listing in self.listings.values():
            if not listing.is_active:
                continue
            item = self.items[listing.item_id]
            agent = self.agents[listing.seller_id]
            age = day - listing.created_day
            competing = sum(
                other.is_active
                and other.listing_id != listing.listing_id
                and self.items[other.item_id].item_type == item.item_type
                for other in self.listings.values()
            )
            markdown = age // max(1, self.config.preference_interval // 2)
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
        recent_types = [trade.item_type for trade in self.trades[-50:]]
        if not recent_types:
            return ""
        counts = Counter(recent_types)
        return max(self.type_supply, key=lambda item_type: counts[item_type])

    def _try_purchase(self, agent: Agent, day: int) -> Trade | None:
        candidates = [
            listing for listing in self.listings.values()
            if listing.is_active
            and listing.seller_id != agent.agent_id
            and agent.cash >= listing.price
            and self._wants_item(agent, self.items[listing.item_id], listing)
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda listing: (listing.price, listing.listing_id))
        if agent.strategy == "random" and self.random.random() >= 0.25:
            return None
        return self._execute_purchase(candidates[0].listing_id, agent.agent_id, day)

    def _wants_item(self, agent: Agent, item: Item, listing: Listing) -> bool:
        reference = self.reference_price(item.item_type)
        if agent.strategy == "collector":
            return (
                item.item_type == agent.preferred_type
                and listing.price <= reference * 2
            )
        if agent.strategy == "trader":
            return listing.price <= reference
        if agent.strategy == "hoarder":
            rarest_supply = min(self.type_supply.values(), default=0)
            return (
                self.type_supply[item.item_type] <= rarest_supply + 1
                and listing.price <= reference * 2
            )
        if agent.strategy == "follower":
            wanted_type = self._most_demanded_type() or agent.preferred_type
            return item.item_type == wanted_type and listing.price <= reference * 2
        return True

    def _execute_purchase(
        self, listing_id: int, buyer_id: int, day: int
    ) -> Trade:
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

        seller = self.agents[listing.seller_id]
        item = self.items[listing.item_id]
        buyer.cash -= listing.price
        seller.cash += listing.price
        item.owner_id = buyer_id
        listing.is_active = False
        trade = Trade(
            day=day,
            item_id=item.item_id,
            item_type=item.item_type,
            buyer_id=buyer_id,
            seller_id=seller.agent_id,
            price=listing.price,
        )
        self.trades.append(trade)
        return trade
