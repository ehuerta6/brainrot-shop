from pathlib import Path

import streamlit as st

from simulation import SimulationAnalytics, SimulationConfig, SimulationEngine
from simulation.catalog import BRAINROT_CATALOG


DEFAULT_SETTINGS = SimulationConfig()
BRAINROT_ROSTER_ART = Path(__file__).parent / "assets" / "brainrot-collection.png"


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


def _render_pulse_item(column, label: str, value: str, detail: str) -> None:
    with column:
        st.caption(label)
        st.markdown(f"**{value}**")
        st.caption(detail)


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
            "Brainrots in the collection",
            min_value=1,
            max_value=len(BRAINROT_CATALOG),
            step=1,
            key="setting_type_count",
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
    status = (
        "Complete"
        if simulation.current_day >= simulation.config.duration
        else "Running"
        if st.session_state.running
        else "Paused"
    )
    st.caption(f"Status: {status}")

    stats = analytics.brainrot_market_stats()
    total_volume = sum(row["trade_volume"] for row in stats)
    metric_columns = st.columns(3)
    metric_columns[0].metric(
        "Current day", f"{simulation.current_day} / {simulation.config.duration}"
    )
    metric_columns[1].metric("Completed sales", f"{len(simulation.trades):,}")
    metric_columns[2].metric("Coins traded", f"{total_volume:,}")

    traded = [row for row in stats if row["sale_count"]]
    circulating = [row for row in stats if row["supply_count"]]
    rising = [
        row for row in stats
        if row["price_change_percent"] is not None
        and row["price_change_percent"] > 0
    ]
    falling = [
        row for row in stats
        if row["price_change_percent"] is not None
        and row["price_change_percent"] < 0
    ]
    movement_wait = (
        "Needs 10 sales"
        if any(
            row["supply_count"] and row["price_change_percent"] is None
            for row in stats
        )
        else "No price movement"
        if circulating
        else "No items in this run"
    )
    most_traded = max(traded, key=lambda row: row["sale_count"], default=None)
    scarcest = min(circulating, key=lambda row: row["supply_count"], default=None)
    top_riser = max(
        rising,
        key=lambda row: row["price_change_percent"],
        default=None,
    )
    top_faller = min(
        falling,
        key=lambda row: row["price_change_percent"],
        default=None,
    )
    st.subheader("Market pulse")
    pulse_column, art_column = st.columns(
        [1.2, 0.8], gap="large", vertical_alignment="center"
    )
    with pulse_column:
        top_pulse_row = st.columns(2)
        bottom_pulse_row = st.columns(2)
        _render_pulse_item(
            top_pulse_row[0],
            "Most traded",
            most_traded["name"] if most_traded else "No sales yet",
            f"{most_traded['sale_count']} completed sales"
            if most_traded else "No completed sales yet",
        )
        _render_pulse_item(
            top_pulse_row[1],
            "Scarcest in collection",
            scarcest["name"] if scarcest else "No items",
            f"{scarcest['supply_count']} in circulation"
            if scarcest else "No items in this run",
        )
        _render_pulse_item(
            bottom_pulse_row[0],
            "Rising",
            top_riser["name"] if top_riser else "No signal",
            f"+{top_riser['price_change_percent']:.1f}%"
            if top_riser else movement_wait,
        )
        _render_pulse_item(
            bottom_pulse_row[1],
            "Falling",
            top_faller["name"] if top_faller else "No signal",
            f"{top_faller['price_change_percent']:.1f}%"
            if top_faller else movement_wait,
        )
    with art_column:
        st.image(
            BRAINROT_ROSTER_ART,
            width="stretch",
            caption="Original BrainrotShop character collection",
        )

    st.subheader("Brainrot collection")
    for start in range(0, len(stats), 3):
        card_columns = st.columns(3)
        for column, row in zip(card_columns, stats[start:start + 3]):
            with column:
                with st.container(border=True):
                    st.markdown(f"#### {row['name']}")
                    st.caption(f"{row['rarity']} rarity")
                    st.write(
                        f"{row['supply_count']} in collection · "
                        f"{row['sale_count']} completed sales"
                    )
                    if row["observed_reference_price"] is not None:
                        market_price = f"{row['observed_reference_price']:,}"
                    elif row["supply_count"]:
                        market_price = "No sales"
                    else:
                        market_price = "No items"
                    st.metric(
                        "Market price (coins)",
                        market_price,
                    )
                    if row["price_change_percent"] is not None:
                        movement = row["price_change_percent"]
                        direction = (
                            "Rising" if movement > 0
                            else "Falling" if movement < 0
                            else "Flat"
                        )
                        st.caption(f"{direction}: {movement:+.1f}%")
                    elif row["supply_count"]:
                        st.caption("Price trend appears after 10 completed sales.")
                    else:
                        st.caption("No items in this run.")

    with st.expander("Market history and recent sales"):
        st.subheader("Daily market activity")
        daily_sales = analytics.daily_sales()
        if daily_sales:
            sales_column, volume_column = st.columns(2)
            sales_column.line_chart(
                daily_sales,
                x="day",
                y="sale_count",
                x_label="Day",
                y_label="Completed sales",
            )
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
        brainrot_names = {row["brainrot_id"]: row["name"] for row in stats}
        price_rows = [
            {
                "day": point["day"],
                "brainrot": brainrot_names[brainrot_id],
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

        recent_sales = list(reversed(simulation.trades[-20:]))
        st.subheader("Recent completed sales")
        if recent_sales:
            st.dataframe(
                [
                    {
                        "Day": trade.day,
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

    summaries = analytics.agent_summaries()
    with st.expander("Agents and strategies"):
        st.subheader("Wealth by agent")
        st.bar_chart(
            analytics.wealth_distribution(),
            x="agent_id",
            y="estimated_wealth",
            color="strategy",
            x_label="Agent",
            y_label="Estimated wealth (coins)",
        )

        st.subheader("Strategy comparison")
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
                for row in analytics.strategy_comparison()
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
                }
                for row in summaries
            ],
            hide_index=True,
            width="stretch",
        )


def main() -> None:
    st.set_page_config(page_title="BrainrotShop Market Simulator", layout="wide")
    _initialize_session()
    st.title("Brainrot market")
    st.write(
        "A seeded collectible market to track rarity, trades, and price moves."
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
