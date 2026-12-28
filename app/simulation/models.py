from dataclasses import dataclass


@dataclass
class Agent:
    agent_id: int
    strategy: str
    cash: int
    preferred_type: str
    next_preference_change_day: int


@dataclass
class Item:
    item_id: int
    item_type: str
    owner_id: int
    base_value: int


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


@dataclass(frozen=True)
class DayState:
    day: int
    trades: tuple[Trade, ...]
    total_cash: int
    active_listings: int
