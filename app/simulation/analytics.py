from statistics import median

from .engine import SimulationEngine


class SimulationAnalytics:
    def __init__(self, simulation: SimulationEngine):
        self.simulation = simulation

    def daily_sales(self) -> list[dict]:
        return [
            {
                "day": state.day,
                "sale_count": len(state.trades),
                "volume": sum(trade.price for trade in state.trades),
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
        summaries = []
        for agent in self.simulation.agents.values():
            inventory = []
            for item in self.simulation.items.values():
                if item.owner_id != agent.agent_id:
                    continue
                inventory.append(
                    {
                        "item_id": item.item_id,
                        "item_type": item.item_type,
                        "estimated_value": self.simulation.reference_price(
                            item.item_type
                        ),
                        "uses_base_value_estimate": item.item_type not in traded_types,
                    }
                )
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
