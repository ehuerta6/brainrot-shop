import streamlit as st

from simulation import SimulationAnalytics, SimulationConfig, SimulationEngine


DEFAULT_SETTINGS = SimulationConfig()


def _initialize_session() -> None:
    settings = {
        "seed": DEFAULT_SETTINGS.seed,
        "population": DEFAULT_SETTINGS.population,
        "starting_coins": DEFAULT_SETTINGS.starting_coins,
        "item_count": DEFAULT_SETTINGS.item_count,
        "type_count": DEFAULT_SETTINGS.type_count,
        "preference_interval": DEFAULT_SETTINGS.preference_interval,
        "duration": DEFAULT_SETTINGS.duration,
    }
    for name, value in settings.items():
        st.session_state.setdefault(f"setting_{name}", value)
    st.session_state.setdefault("simulation", None)
    st.session_state.setdefault("running", False)
    st.session_state.setdefault("settings_error", None)


def _current_settings() -> dict:
    return {
        name: st.session_state[f"setting_{name}"]
        for name in (
            "seed",
            "population",
            "starting_coins",
            "item_count",
            "type_count",
            "preference_interval",
            "duration",
        )
    }


def _start_simulation() -> None:
    try:
        config = SimulationConfig(**_current_settings())
    except ValueError as error:
        st.session_state.settings_error = str(error)
        return
    st.session_state.simulation = SimulationEngine(config)
    st.session_state.running = True
    st.session_state.settings_error = None


def _pause_simulation() -> None:
    st.session_state.running = False


def _resume_simulation() -> None:
    st.session_state.running = True


def _reset_simulation() -> None:
    st.session_state.simulation = None
    st.session_state.running = False
    st.session_state.settings_error = None


def _render_settings() -> None:
    st.sidebar.header("Simulation settings")
    with st.sidebar.form("simulation-settings"):
        st.number_input("Seed", step=1, key="setting_seed")
        st.number_input(
            "Agents", min_value=2, step=1, key="setting_population"
        )
        st.number_input(
            "Starting coins per agent", min_value=0, step=1,
            key="setting_starting_coins",
        )
        st.number_input(
            "Items", min_value=0, step=1, key="setting_item_count"
        )
        st.number_input(
            "Item types", min_value=1, step=1, key="setting_type_count"
        )
        st.number_input(
            "Preference interval (days)", min_value=1, step=1,
            key="setting_preference_interval",
        )
        st.number_input(
            "Duration (days)", min_value=1, step=1, key="setting_duration"
        )
        st.form_submit_button("Apply settings", key="apply-settings")


def _render_controls() -> None:
    simulation = st.session_state.simulation
    is_running = st.session_state.running
    is_complete = (
        simulation is not None
        and simulation.current_day >= simulation.config.duration
    )

    start_column, pause_column = st.sidebar.columns(2)
    start_column.button(
        "Start",
        disabled=is_running,
        key="start-simulation",
        on_click=_start_simulation,
    )
    pause_column.button(
        "Pause",
        disabled=not is_running,
        key="pause-simulation",
        on_click=_pause_simulation,
    )

    resume_column, reset_column = st.sidebar.columns(2)
    resume_column.button(
        "Resume",
        disabled=simulation is None or is_running or is_complete,
        key="resume-simulation",
        on_click=_resume_simulation,
    )

    reset_column.button(
        "Reset",
        disabled=simulation is None,
        key="reset-simulation",
        on_click=_reset_simulation,
    )
    if st.session_state.settings_error:
        st.sidebar.error(st.session_state.settings_error)


def _render_live_dashboard() -> None:
    simulation = st.session_state.simulation
    if simulation is None:
        st.info("Set the simulation options and select Start to begin.")
        return

    if st.session_state.running:
        simulation.step()
        if simulation.current_day >= simulation.config.duration:
            st.session_state.running = False
            st.rerun()

    analytics = SimulationAnalytics(simulation)
    status = "Running" if st.session_state.running else "Paused or complete"
    if simulation.current_day >= simulation.config.duration:
        status = "Complete"
    st.caption(f"Status: {status}")

    metric_columns = st.columns(3)
    metric_columns[0].metric(
        "Current day", f"{simulation.current_day} / {simulation.config.duration}"
    )
    metric_columns[1].metric(
        "Total money (coins)",
        f"{sum(agent.cash for agent in simulation.agents.values()):,}",
    )
    metric_columns[2].metric("Completed sales", f"{len(simulation.trades):,}")

    st.subheader("Daily market activity")
    daily_sales = analytics.daily_sales()
    if daily_sales:
        sales_column, volume_column = st.columns(2)
        sales_column.caption("Completed sales each day")
        sales_column.line_chart(
            daily_sales,
            x="day",
            y="sale_count",
            x_label="Day",
            y_label="Completed sales",
        )
        volume_column.caption("Total sale value each day")
        volume_column.line_chart(
            daily_sales,
            x="day",
            y="volume",
            x_label="Day",
            y_label="Volume (coins)",
        )
    else:
        st.info("No daily results are available yet.")

    st.subheader("Sale price history by brainrot")
    price_history = analytics.price_history_by_type()
    brainrot_stats = {
        row["brainrot_id"]: row for row in analytics.brainrot_market_stats()
    }
    price_rows = [
        {
            "day": point["day"],
            "brainrot": brainrot_stats[brainrot_id]["name"],
            "rarity": brainrot_stats[brainrot_id]["rarity"],
            "price": point["price"],
        }
        for brainrot_id, points in price_history.items()
        for point in points
    ]
    if price_rows:
        st.line_chart(
            price_rows,
            x="day",
            y="price",
            color="brainrot",
            x_label="Day",
            y_label="Sale price (coins)",
        )
    else:
        st.info("No completed sales yet; no sale prices are available.")

    reference_rows = [
        {
            "Brainrot": row["name"],
            "Rarity": row["rarity"],
            "In collection": row["supply_count"],
            "Completed sales": row["sale_count"],
            "Market price (coins)": row["observed_reference_price"],
            "Price status": (
                "Observed"
                if row["observed_reference_price"] is not None
                else "No sales"
                if row["supply_count"]
                else "No items"
            ),
            "Movement (%)": row["price_change_percent"],
            "Movement status": (
                "Observed"
                if row["price_change_percent"] is not None
                else "Need 10 sales"
                if row["supply_count"]
                else "No items"
            ),
        }
        for row in brainrot_stats.values()
    ]
    st.dataframe(reference_rows, hide_index=True, width="stretch")

    summaries = analytics.agent_summaries()
    st.subheader("Wealth by agent")
    st.bar_chart(
        analytics.wealth_distribution(),
        x="agent_id",
        y="estimated_wealth",
        color="strategy",
        x_label="Agent",
        y_label="Estimated wealth (coins)",
    )

    strategy_rows = analytics.strategy_comparison()
    st.dataframe(
        [
            {
                "Strategy": row["strategy"],
                "Agents": row["agent_count"],
                "Median wealth (coins)": row["median_wealth"],
                "Agents with trades": row["trade_participant_count"],
                "Trade participation (%)": round(
                    row["trade_participation_rate"] * 100, 1
                ),
            }
            for row in strategy_rows
        ],
        hide_index=True,
        width="stretch",
    )

    st.subheader("Agent inventory and balances")
    st.dataframe(
        [
            {
                "Agent": row["agent_id"],
                "Strategy": row["strategy"],
                "Cash (coins)": row["cash"],
                "Inventory items": row["inventory_count"],
                "Inventory value (coins)": row["inventory_value"],
                "Estimated wealth (coins)": row["estimated_wealth"],
                "Uses base estimate": row["uses_base_value_estimate"],
            }
            for row in summaries
        ],
        hide_index=True,
        width="stretch",
    )

    st.subheader("Recent completed sales")
    recent_sales = list(reversed(simulation.trades[-20:]))
    if recent_sales:
        st.dataframe(
            [
                {
                    "Day": trade.day,
                    "Item": trade.item_id,
                    "Brainrot": trade.brainrot_name,
                    "Rarity": trade.rarity,
                    "Buyer": trade.buyer_id,
                    "Seller": trade.seller_id,
                    "Price (coins)": trade.price,
                }
                for trade in recent_sales
            ],
            hide_index=True,
            width="stretch",
        )
    else:
        st.info("No completed sales to display yet.")


def main() -> None:
    st.set_page_config(page_title="BrainrotShop Market Simulator", layout="wide")
    _initialize_session()
    st.title("Local market simulator")
    st.write(
        "Configure a seeded closed market, run it one day at a time, and inspect "
        "completed sales and wealth in this session."
    )
    _render_settings()
    _render_controls()

    run_every = 1 if st.session_state.running else None

    @st.fragment(run_every=run_every, key="simulation-dashboard")
    def live_dashboard() -> None:
        _render_live_dashboard()

    live_dashboard()


if __name__ == "__main__":
    main()
