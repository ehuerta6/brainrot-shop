from dataclasses import dataclass

from .catalog import get_brainrot


@dataclass
class Agent:
    agent_id: int
    strategy: str
    cash: int
    preferred_type: str
    next_preference_change_day: int
    lock_until_day: int = 0
    steals_won: int = 0
    steals_lost: int = 0
    passive_income_total: int = 0

    def is_locked(self, day: int) -> bool:
        return day <= self.lock_until_day


@dataclass
class Item:
    item_id: int
    item_type: str
    owner_id: int
    base_value: int

    @property
    def brainrot_name(self) -> str:
        return get_brainrot(self.item_type).name

    @property
    def rarity(self) -> str:
        return get_brainrot(self.item_type).rarity


@dataclass
class Listing:
    listing_id: int
    item_id: int
    seller_id: int
    price: int
    created_day: int
    is_active: bool = True


@dataclass(frozen=True)
class Trade:
    day: int
    item_id: int
    item_type: str
    buyer_id: int
    seller_id: int
    price: int

    @property
    def brainrot_name(self) -> str:
        return get_brainrot(self.item_type).name

    @property
    def rarity(self) -> str:
        return get_brainrot(self.item_type).rarity


@dataclass(frozen=True)
class InteractionEvent:
    day: int
    kind: str  # "trade" | "shop_buy" | "steal_success" | "steal_blocked"
    actor_id: int  # buyer, thief, or agent id
    target_id: int | None  # seller, victim, or None for shop
    item_id: int | None
    item_type: str | None
    value: int = 0

    @property
    def brainrot_name(self) -> str | None:
        if not self.item_type:
            return None
        return get_brainrot(self.item_type).name


@dataclass(frozen=True)
class MarketShock:
    day: int
    kind: str  # "purge_day" | "hype_wave" | "supply_drop" | "stimulus" | "crash"
    label: str
    detail: str
    target_type: str | None = None
    amount: int = 0


@dataclass(frozen=True)
class DayState:
    day: int
    trades: tuple[Trade, ...]
    total_cash: int
    active_listings: int
