from collections import Counter, defaultdict
from dataclasses import replace
from statistics import median

from .catalog import get_brainrot
from .engine import STRATEGIES, SimulationConfig, SimulationEngine


class SimulationAnalytics:
    def __init__(self, simulation: SimulationEngine):
        self.simulation = simulation

    def daily_sales(self) -> list[dict]:
        shocks_by_day = Counter(
            shock.day for shock in getattr(self.simulation, "shocks", [])
        )
        return [
            {
                "day": state.day,
                "sale_count": len(state.trades),
                "volume": sum(trade.price for trade in state.trades),
                "shock_count": shocks_by_day[state.day],
            }
            for state in self.simulation.daily_history
        ]

    def price_history_by_type(self) -> dict[str, list[dict]]:
        history = {item_type: [] for item_type in self.simulation.type_supply}
        for trade in self.simulation.trades:
            history[trade.item_type].append(
                {"day": trade.day, "price": trade.price}
            )
        return history

    def brainrot_market_stats(self) -> list[dict]:
        items_by_type: dict[str, list] = defaultdict(list)
        for item in self.simulation.items.values():
            items_by_type[item.item_type].append(item)

        trades_by_type: dict[str, list[int]] = defaultdict(list)
        for trade in self.simulation.trades:
            trades_by_type[trade.item_type].append(trade.price)

        active_listings_by_type: Counter[str] = Counter()
        for listing in self.simulation.listings.values():
            if listing.is_active:
                active_listings_by_type[
                    self.simulation.items[listing.item_id].item_type
                ] += 1

        stats = []
        for brainrot_id, supply in self.simulation.type_supply.items():
            brainrot = get_brainrot(brainrot_id)
            items = items_by_type.get(brainrot_id, [])
            prices = trades_by_type.get(brainrot_id, [])
            previous_window = prices[-10:-5]
            recent_window = prices[-5:]
            price_change_percent = None
            if len(prices) >= 10:
                previous_price = median(previous_window)
                recent_price = median(recent_window)
                price_change_percent = round(
                    (recent_price - previous_price) / previous_price * 100,
                    1,
                )

            stats.append(
                {
                    "brainrot_id": brainrot_id,
                    "name": brainrot.name,
                    "rarity": brainrot.rarity,
                    "supply_count": supply,
                    "owner_count": len({item.owner_id for item in items}),
                    "active_listing_count": active_listings_by_type[brainrot_id],
                    "sale_count": len(prices),
                    "trade_volume": sum(prices),
                    "observed_reference_price": (
                        self.simulation.reference_price(brainrot_id)
                        if prices else None
                    ),
                    "base_value_estimate": (
                        max(item.base_value for item in items) if items else None
                    ),
                    "price_change_percent": price_change_percent,
                }
            )
        return stats

    def reference_prices(self) -> dict[str, dict]:
        traded_types = {trade.item_type for trade in self.simulation.trades}
        return {
            item_type: {
                "price": self.simulation.reference_price(item_type),
                "uses_base_value_estimate": (
                    self.simulation.type_supply[item_type] > 0
                    and item_type not in traded_types
                ),
            }
            for item_type in self.simulation.type_supply
        }

    def agent_summaries(self) -> list[dict]:
        traded_types = {trade.item_type for trade in self.simulation.trades}
        items_by_owner: dict[int, list] = defaultdict(list)
        for item in self.simulation.items.values():
            items_by_owner[item.owner_id].append(item)

        summaries = []
        for agent in self.simulation.agents.values():
            inventory = [
                {
                    "item_id": item.item_id,
                    "item_type": item.item_type,
                    "brainrot_name": item.brainrot_name,
                    "rarity": item.rarity,
                    "estimated_value": self.simulation.reference_price(
                        item.item_type
                    ),
                    "uses_base_value_estimate": item.item_type not in traded_types,
                }
                for item in items_by_owner.get(agent.agent_id, [])
            ]
            inventory_value = sum(
                item["estimated_value"] for item in inventory
            )
            summaries.append(
                {
                    "agent_id": agent.agent_id,
                    "strategy": agent.strategy,
                    "cash": agent.cash,
                    "inventory": inventory,
                    "inventory_count": len(inventory),
                    "inventory_value": inventory_value,
                    "estimated_wealth": agent.cash + inventory_value,
                    "uses_base_value_estimate": any(
                        item["uses_base_value_estimate"] for item in inventory
                    ),
                }
            )
        return summaries

    def wealth_distribution(self) -> list[dict]:
        return sorted(
            [
                {
                    "agent_id": summary["agent_id"],
                    "strategy": summary["strategy"],
                    "estimated_wealth": summary["estimated_wealth"],
                }
                for summary in self.agent_summaries()
            ],
            key=lambda summary: summary["estimated_wealth"],
        )

    def strategy_comparison(self) -> list[dict]:
        summaries = self.agent_summaries()
        traded_agents = {
            agent_id
            for trade in self.simulation.trades
            for agent_id in (trade.buyer_id, trade.seller_id)
        }
        strategies: dict[str, list[dict]] = {}
        for summary in summaries:
            strategies.setdefault(summary["strategy"], []).append(summary)

        comparison = []
        for strategy, agents in strategies.items():
            participants = sum(
                agent["agent_id"] in traded_agents for agent in agents
            )
            comparison.append(
                {
                    "strategy": strategy,
                    "agent_count": len(agents),
                    "median_wealth": median(
                        agent["estimated_wealth"] for agent in agents
                    ),
                    "trade_participant_count": participants,
                    "trade_participation_rate": participants / len(agents),
                }
            )
        return comparison

    def leaderboard(self, top_n: int = 5, bottom_n: int = 3) -> dict[str, list[dict]]:
        """Return deterministic Top N and Bottom N wealth rankings with tick rank delta."""
        summaries = self.agent_summaries()
        ordered = sorted(
            summaries,
            key=lambda row: (
                -row["estimated_wealth"],
                -row["cash"],
                row["agent_id"],
            ),
        )
        previous_ranks = getattr(self.simulation, "previous_ranks", {})
        ranked = []
        for rank, row in enumerate(ordered, start=1):
            agent = self.simulation.agents[row["agent_id"]]
            prev_rank = previous_ranks.get(row["agent_id"], rank)
            ranked.append(
                {
                    "rank": rank,
                    "agent_id": row["agent_id"],
                    "strategy": row["strategy"],
                    "cash": row["cash"],
                    "inventory_count": row["inventory_count"],
                    "estimated_wealth": row["estimated_wealth"],
                    "rank_delta": prev_rank - rank,
                    "steals_won": agent.steals_won,
                    "steals_lost": agent.steals_lost,
                }
            )

        top_count = max(0, top_n)
        bottom_count = max(0, bottom_n)
        return {
            "top": ranked[:top_count],
            "bottom": ranked[-bottom_count:] if bottom_count else [],
        }

    def dynamic_titles(self) -> list[dict]:
        """Derive earned narrative titles strictly from current run state."""
        summaries = self.agent_summaries()
        if not summaries:
            return []

        titles: list[dict] = []
        kingpin = min(
            summaries,
            key=lambda r: (-r["estimated_wealth"], -r["cash"], r["agent_id"]),
        )
        titles.append(
            {
                "title": "Kingpin",
                "agent_id": kingpin["agent_id"],
                "strategy": kingpin["strategy"],
                "metric_label": "Est. wealth",
                "metric_value": kingpin["estimated_wealth"],
            }
        )

        summary_by_id = {r["agent_id"]: r for r in summaries}
        raiders = [a for a in self.simulation.agents.values() if a.steals_won > 0]
        if raiders:
            top_raider = min(
                raiders,
                key=lambda a: (
                    -a.steals_won,
                    -summary_by_id[a.agent_id]["estimated_wealth"],
                    a.agent_id,
                ),
            )
            titles.append(
                {
                    "title": "Most Wanted",
                    "agent_id": top_raider.agent_id,
                    "strategy": top_raider.strategy,
                    "metric_label": "Steals won",
                    "metric_value": top_raider.steals_won,
                }
            )

        victims = [a for a in self.simulation.agents.values() if a.steals_lost > 0]
        if victims:
            top_victim = min(
                victims,
                key=lambda a: (
                    -a.steals_lost,
                    summary_by_id[a.agent_id]["estimated_wealth"],
                    a.agent_id,
                ),
            )
            titles.append(
                {
                    "title": "Biggest Victim",
                    "agent_id": top_victim.agent_id,
                    "strategy": top_victim.strategy,
                    "metric_label": "Steals lost",
                    "metric_value": top_victim.steals_lost,
                }
            )

        volume_by_agent: Counter[int] = Counter()
        trade_count_by_agent: Counter[int] = Counter()
        for trade in self.simulation.trades:
            volume_by_agent[trade.buyer_id] += trade.price
            trade_count_by_agent[trade.buyer_id] += 1
            if trade.seller_id in self.simulation.agents:
                volume_by_agent[trade.seller_id] += trade.price
                trade_count_by_agent[trade.seller_id] += 1
        if volume_by_agent:
            maker_id = min(
                volume_by_agent,
                key=lambda aid: (
                    -volume_by_agent[aid],
                    -trade_count_by_agent[aid],
                    aid,
                ),
            )
            maker = self.simulation.agents[maker_id]
            titles.append(
                {
                    "title": "Market Maker",
                    "agent_id": maker_id,
                    "strategy": maker.strategy,
                    "metric_label": "Trade volume",
                    "metric_value": volume_by_agent[maker_id],
                }
            )

        return titles

    def rivalries(self, limit: int = 5) -> list[dict]:
        """Rank agent pairs by weighted steals, blocked raids, and trades."""
        if limit <= 0:
            return []

        pairs: dict[tuple[int, int], dict] = {}
        weights = {"steal_success": 3, "steal_blocked": 2, "trade": 1}
        for event in self.simulation.events:
            if event.target_id is None or event.kind not in weights:
                continue
            a, b = sorted((event.actor_id, event.target_id))
            entry = pairs.setdefault(
                (a, b),
                {
                    "agent_a": a,
                    "agent_b": b,
                    "steals": 0,
                    "blocked": 0,
                    "trades": 0,
                    "total_interactions": 0,
                    "total_value": 0,
                    "intensity_score": 0,
                    "a_to_b": 0,
                    "b_to_a": 0,
                },
            )
            if event.kind == "steal_success":
                entry["steals"] += 1
            elif event.kind == "steal_blocked":
                entry["blocked"] += 1
            else:
                entry["trades"] += 1
            entry["total_interactions"] += 1
            entry["total_value"] += event.value
            entry["intensity_score"] += weights[event.kind]
            if event.actor_id == a:
                entry["a_to_b"] += 1
            else:
                entry["b_to_a"] += 1

        ordered = sorted(
            pairs.values(),
            key=lambda p: (
                -p["intensity_score"],
                -p["steals"],
                -p["trades"],
                -p["total_value"],
                p["agent_a"],
                p["agent_b"],
            ),
        )
        return ordered[:limit]

    def highlights(self, limit: int = 10) -> list[dict]:
        """Return notable shocks, heists, and high-value trades, filtering routine ticks."""
        if limit <= 0:
            return []

        scored: list[tuple[tuple, dict]] = []

        # Market shocks always sit at top priority
        for shock in getattr(self.simulation, "shocks", []):
            priority = 2000 + abs(shock.amount)
            sort_key = (-priority, -shock.day, -abs(shock.amount), shock.kind, -1, -1, -1)
            scored.append(
                (
                    sort_key,
                    {
                        "day": shock.day,
                        "kind": shock.kind,
                        "label": shock.label,
                        "actor_id": 0,
                        "target_id": None,
                        "brainrot_name": shock.target_type or "-",
                        "value": shock.amount,
                        "priority": priority,
                        "summary": f"{shock.label}: {shock.detail}",
                    },
                )
            )

        trade_values = [
            ev.value for ev in self.simulation.events if ev.kind == "trade"
        ]
        trade_threshold = (
            max(20, round(median(trade_values) * 1.5))
            if trade_values
            else 20
        )

        for ev in self.simulation.events:
            if ev.kind == "steal_success":
                priority = 1000 + ev.value * 2
                label = "Heist"
            elif ev.kind == "trade" and ev.value >= trade_threshold:
                priority = 500 + ev.value * 1.5
                label = "High-value trade"
            elif ev.kind == "steal_blocked" and ev.value >= 50:
                priority = 300 + ev.value
                label = "Major raid blocked"
            else:
                continue

            item_name = ev.brainrot_name or "item"
            target_label = "Shop" if ev.target_id is None else f"Agent {ev.target_id}"
            if ev.kind == "steal_success":
                summary = (
                    f"Agent {ev.actor_id} stole {item_name} "
                    f"from {target_label} ({ev.value:,} coins)"
                )
            elif ev.kind == "steal_blocked":
                summary = (
                    f"{target_label} blocked Agent {ev.actor_id}'s raid "
                    f"for {item_name} ({ev.value:,} coins)"
                )
            else:
                summary = (
                    f"Agent {ev.actor_id} bought {item_name} "
                    f"from {target_label} for {ev.value:,} coins"
                )

            sort_key = (
                -priority,
                -ev.day,
                -ev.value,
                ev.kind,
                ev.actor_id,
                ev.target_id if ev.target_id is not None else -1,
                ev.item_id if ev.item_id is not None else -1,
            )
            scored.append(
                (
                    sort_key,
                    {
                        "day": ev.day,
                        "kind": ev.kind,
                        "label": label,
                        "actor_id": ev.actor_id,
                        "target_id": ev.target_id,
                        "brainrot_name": item_name,
                        "value": ev.value,
                        "priority": priority,
                        "summary": summary,
                    },
                )
            )

        scored.sort(key=lambda pair: pair[0])
        return [item for _, item in scored[:limit]]

    # --- Economy metrics (Issue #22) ---

    def gini_coefficient(self) -> float:
        """Compute agent wealth Gini in [0, 1], excluding the shop account.

        Formula: sum_{i,j} |w_i - w_j| / (2 * n * sum(w)).
        Returns 0.0 for empty populations or zero total wealth.
        """
        wealths = sorted(max(0, s["estimated_wealth"]) for s in self.agent_summaries())
        n = len(wealths)
        total = sum(wealths)
        if n <= 1 or total == 0:
            return 0.0
        weighted_sum = sum((2 * i - n - 1) * w for i, w in enumerate(wealths, start=1))
        gini = weighted_sum / (n * total)
        return round(max(0.0, min(1.0, gini)), 4)

    def turnover_rate(self) -> float:
        """Compute market turnover rate: total completed trade volume / total wealth.

        Returns 0.0 when total estimated wealth or trade volume is 0.
        """
        total_wealth = (
            sum(s["estimated_wealth"] for s in self.agent_summaries())
            + self.simulation.shop_cash
            + self.shop_stock_value()
        )
        total_volume = sum(t.price for t in self.simulation.trades)
        if total_wealth <= 0 or total_volume <= 0:
            return 0.0
        return round(total_volume / total_wealth, 4)

    def economy_metrics(self) -> dict:
        """Return Gini coefficient, turnover rate, total wealth, and trade volume."""
        total_wealth = (
            sum(s["estimated_wealth"] for s in self.agent_summaries())
            + self.simulation.shop_cash
            + self.shop_stock_value()
        )
        total_volume = sum(t.price for t in self.simulation.trades)
        return {
            "gini_coefficient": self.gini_coefficient(),
            "turnover_rate": self.turnover_rate(),
            "total_wealth": total_wealth,
            "total_volume": total_volume,
            "trade_count": len(self.simulation.trades),
            "shock_count": len(getattr(self.simulation, "shocks", [])),
        }

    def shop_stock_value(self) -> int:
        return sum(
            self.simulation.reference_price(item.item_type) or item.base_value
            for item in self.simulation.items.values()
            if item.owner_id == 0
        )

    # --- Spectator pick evaluation (Issue #20) ---

    def evaluate_prediction(self, prediction: dict | None) -> dict | None:
        """Evaluate an optional spectator prediction against current/final run state."""
        if not prediction or prediction.get("kind") not in ("agent", "strategy"):
            return None

        target = prediction["target"]
        kind = prediction["kind"]
        is_complete = self.simulation.current_day >= self.simulation.config.duration

        if kind == "agent":
            agent_id = int(target)
            if agent_id not in self.simulation.agents:
                return None
            lb = self.leaderboard(
                top_n=len(self.simulation.agents), bottom_n=0
            )["top"]
            entry = next(r for r in lb if r["agent_id"] == agent_id)
            raid_alerts = []
            for event in reversed(self.simulation.events):
                if event.kind not in ("steal_success", "steal_blocked"):
                    continue
                if event.actor_id == agent_id:
                    text = (
                        f"Day {event.day}: Agent {agent_id} "
                        f"{'stole from' if event.kind == 'steal_success' else 'was blocked by'} "
                        f"Agent {event.target_id}"
                    )
                elif event.target_id == agent_id:
                    text = (
                        f"Day {event.day}: Agent {agent_id} "
                        f"{'was raided by' if event.kind == 'steal_success' else 'blocked'} "
                        f"Agent {event.actor_id}"
                    )
                else:
                    continue
                raid_alerts.append(text)
                if len(raid_alerts) == 3:
                    break
            return {
                "kind": "agent",
                "target": f"Agent {agent_id}",
                "strategy": entry["strategy"],
                "rank": entry["rank"],
                "total_ranked": len(lb),
                "rank_delta": entry["rank_delta"],
                "wealth": entry["estimated_wealth"],
                "wealth_delta": (
                    entry["estimated_wealth"]
                    - self.simulation.starting_wealth_by_agent[agent_id]
                ),
                "steals_won": entry["steals_won"],
                "steals_lost": entry["steals_lost"],
                "raid_alerts": raid_alerts,
                "is_leading": entry["rank"] == 1,
                "is_complete": is_complete,
                "won": is_complete and entry["rank"] == 1,
            }

        strategy_name = str(target)
        comp = sorted(
            self.strategy_comparison(),
            key=lambda r: (-r["median_wealth"], r["strategy"]),
        )
        matched = next((r for r in comp if r["strategy"] == strategy_name), None)
        if matched is None:
            return {
                "kind": "strategy",
                "target": strategy_name,
                "strategy": strategy_name,
                "rank": 0,
                "total_ranked": len(comp),
                "rank_delta": 0,
                "wealth": 0,
                "wealth_delta": 0,
                "steals_won": 0,
                "steals_lost": 0,
                "raid_alerts": [],
                "is_leading": False,
                "is_complete": is_complete,
                "won": False,
                "no_agents": True,
            }
        rank = comp.index(matched) + 1
        steals_won = sum(
            a.steals_won for a in self.simulation.agents.values()
            if a.strategy == strategy_name
        )
        steals_lost = sum(
            a.steals_lost for a in self.simulation.agents.values()
            if a.strategy == strategy_name
        )
        agent_ids = {
            agent.agent_id
            for agent in self.simulation.agents.values()
            if agent.strategy == strategy_name
        }
        raid_alerts = []
        for event in reversed(self.simulation.events):
            if event.kind not in ("steal_success", "steal_blocked"):
                continue
            actor = self.simulation.agents.get(event.actor_id)
            target_agent = self.simulation.agents.get(event.target_id)
            if event.actor_id not in agent_ids and event.target_id not in agent_ids:
                continue
            names = []
            if actor is not None and actor.strategy == strategy_name:
                names.append(f"Agent {actor.agent_id} raided")
            if target_agent is not None and target_agent.strategy == strategy_name:
                names.append(f"Agent {target_agent.agent_id} was targeted")
            raid_alerts.append(f"Day {event.day}: {', '.join(names)}")
            if len(raid_alerts) == 3:
                break
        return {
            "kind": "strategy",
            "target": strategy_name,
            "strategy": strategy_name,
            "rank": rank,
            "total_ranked": len(comp),
            "rank_delta": self.simulation.previous_strategy_ranks.get(
                strategy_name, rank
            ) - rank,
            "wealth": matched["median_wealth"],
            "wealth_delta": round(
                matched["median_wealth"]
                - self.simulation.starting_wealth_by_strategy[strategy_name]
            ),
            "steals_won": steals_won,
            "steals_lost": steals_lost,
            "raid_alerts": raid_alerts,
            "is_leading": rank == 1,
            "is_complete": is_complete,
            "won": is_complete and rank == 1,
        }


def run_strategy_experiment(
    config: SimulationConfig,
    num_seeds: int = 10,
    start_seed: int | None = None,
) -> dict:
    """Run N independent seeds and summarize win rate, median wealth, and raids per strategy."""
    if isinstance(num_seeds, bool) or not isinstance(num_seeds, int) or num_seeds < 1:
        raise ValueError("num_seeds must be a positive integer")

    base_seed = config.seed if start_seed is None else start_seed
    wins: Counter[str] = Counter()
    wealth_samples: dict[str, list[float]] = defaultdict(list)
    steals_won_totals: Counter[str] = Counter()
    steals_lost_totals: Counter[str] = Counter()
    run_rows: list[dict] = []
    gini_values: list[float] = []
    turnover_values: list[float] = []

    for offset in range(num_seeds):
        seed = base_seed + offset
        sim = SimulationEngine(replace(config, seed=seed)).run()
        analytics = SimulationAnalytics(sim)
        comp = analytics.strategy_comparison()
        econ = analytics.economy_metrics()
        gini_values.append(econ["gini_coefficient"])
        turnover_values.append(econ["turnover_rate"])

        if comp:
            winner = min(comp, key=lambda r: (-r["median_wealth"], r["strategy"]))
            wins[winner["strategy"]] += 1
            winner_name = winner["strategy"]
            winner_wealth = winner["median_wealth"]
        else:
            winner_name = "-"
            winner_wealth = 0

        for row in comp:
            wealth_samples[row["strategy"]].append(row["median_wealth"])

        for agent in sim.agents.values():
            steals_won_totals[agent.strategy] += agent.steals_won
            steals_lost_totals[agent.strategy] += agent.steals_lost

        run_rows.append(
            {
                "seed": seed,
                "winning_strategy": winner_name,
                "winning_median_wealth": winner_wealth,
                "gini": econ["gini_coefficient"],
                "turnover": econ["turnover_rate"],
                "trades": econ["trade_count"],
            }
        )

    present_strategies = [s for s in STRATEGIES if s in wealth_samples]
    summary = [
        {
            "strategy": strat,
            "win_count": wins[strat],
            "win_rate": round(wins[strat] / num_seeds, 4),
            "median_wealth": median(wealth_samples[strat]),
            "avg_steals_won": round(steals_won_totals[strat] / num_seeds, 2),
            "avg_steals_lost": round(steals_lost_totals[strat] / num_seeds, 2),
        }
        for strat in present_strategies
    ]
    summary.sort(key=lambda r: (-r["win_rate"], -r["median_wealth"], r["strategy"]))

    return {
        "num_seeds": num_seeds,
        "start_seed": base_seed,
        "avg_gini": round(sum(gini_values) / len(gini_values), 4),
        "avg_turnover": round(sum(turnover_values) / len(turnover_values), 4),
        "summary": summary,
        "runs": run_rows,
    }
