import streamlit as st
import streamlit.components.v1 as components
from simulation import (
    SimulationAnalytics,
    SimulationConfig,
    SimulationEngine,
    build_graph_payload,
    render_obsidian_graph_html,
)
from simulation.catalog import BRAINROT_CATALOG

DEFAULT_SETTINGS = SimulationConfig()

RARITY_STYLES = {
    "Common": ("#1E293B", "#CBD5E1"),
    "Rare": ("rgba(59, 130, 246, 0.16)", "#93C5FD"),
    "Epic": ("rgba(167, 139, 250, 0.16)", "#C4B5FD"),
    "Legendary": ("rgba(251, 191, 36, 0.16)", "#FCD34D"),
    "Mythic": ("rgba(248, 113, 113, 0.16)", "#FCA5A5"),
}

EVENT_LABELS = {
    "trade": "Trade",
    "shop_buy": "Shop buy",
    "steal_success": "Steal",
    "steal_blocked": "Blocked",
}


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1320px;
        }
        [data-testid="stMetric"] {
            background: #111827;
            border: 1px solid #1E293B;
            border-radius: 8px;
            padding: 12px 14px;
        }
        [data-testid="stMetricLabel"] {
            color: #94A3B8 !important;
            font-weight: 600 !important;
            font-size: 0.72rem !important;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }
        [data-testid="stMetricValue"] {
            color: #F8FAFC !important;
            font-weight: 700 !important;
            font-variant-numeric: tabular-nums;
            font-size: 1.55rem !important;
        }
        [data-testid="stSidebar"] {
            border-right: 1px solid #1E293B;
        }
        .topbar {
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            gap: 16px;
            flex-wrap: wrap;
            padding-bottom: 0.9rem;
            margin-bottom: 1rem;
            border-bottom: 1px solid #1E293B;
        }
        .topbar h1 {
            margin: 0 !important;
            padding: 0 !important;
            font-size: 1.75rem !important;
            font-weight: 700 !important;
            letter-spacing: -0.02em;
            color: #F8FAFC;
        }
        .topbar p {
            margin: 4px 0 0 0;
            color: #94A3B8;
            font-size: 0.92rem;
        }
        .rarity-tag {
            display: inline-block;
            font-size: 0.66rem;
            font-weight: 700;
            padding: 2px 7px;
            border-radius: 4px;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            margin-bottom: 4px;
        }
        .empty-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px;
            margin-top: 12px;
        }
        .empty-card {
            background: #111827;
            border: 1px solid #1E293B;
            border-radius: 8px;
            padding: 14px 16px;
        }
        .empty-card h4 {
            margin: 0 0 4px 0;
            font-size: 0.9rem;
            color: #F8FAFC;
        }
        .empty-card p {
            margin: 0;
            font-size: 0.82rem;
            color: #94A3B8;
            line-height: 1.45;
        }
        @media (max-width: 780px) {
            .empty-grid { grid-template-columns: 1fr; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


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
    st.session_state.setdefault("setting_days_per_tick", 1)
    st.session_state.setdefault("setting_steal_mode", False)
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
            "steal_mode",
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


def _step_once() -> None:
    simulation = st.session_state.simulation
    if simulation is None:
        return
    if simulation.current_day < simulation.config.duration:
        simulation.step()
    if simulation.current_day >= simulation.config.duration:
        st.session_state.running = False


def _run_to_end() -> None:
    simulation = st.session_state.simulation
    if simulation is None:
        try:
            config = SimulationConfig(**_current_settings())
        except ValueError as error:
            st.session_state.settings_error = str(error)
            return
        simulation = SimulationEngine(config)
        st.session_state.simulation = simulation
        st.session_state.settings_error = None
    simulation.run()
    st.session_state.running = False


def _render_pulse_item(column, label: str, value: str, detail: str) -> None:
    with column, st.container(border=True):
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
        st.checkbox(
            "Steal a Brainrot mode",
            help="Enables passive income per brainrot, temporary base locks, and raids on open bases.",
            key="setting_steal_mode",
        )
        st.form_submit_button(
            "Apply settings",
            key="apply-settings",
            use_container_width=True,
        )

    st.sidebar.slider(
        "Days per tick",
        min_value=1,
        max_value=30,
        step=1,
        key="setting_days_per_tick",
    )


def _render_controls() -> None:
    simulation = st.session_state.simulation
    is_running = st.session_state.running
    is_complete = (
        simulation is not None
        and simulation.current_day >= simulation.config.duration
    )

    st.sidebar.markdown("#### Playback")
    start_col, pause_col = st.sidebar.columns(2)
    start_col.button(
        "Start",
        disabled=is_running,
        key="start-simulation",
        on_click=_start_simulation,
        type="primary",
        use_container_width=True,
    )
    pause_col.button(
        "Pause",
        disabled=not is_running,
        key="pause-simulation",
        on_click=_pause_simulation,
        use_container_width=True,
    )

    resume_col, reset_col = st.sidebar.columns(2)
    resume_col.button(
        "Resume",
        disabled=simulation is None or is_running or is_complete,
        key="resume-simulation",
        on_click=_resume_simulation,
        use_container_width=True,
    )
    reset_col.button(
        "Reset",
        disabled=simulation is None,
        key="reset-simulation",
        on_click=_reset_simulation,
        use_container_width=True,
    )

    step_col, run_col = st.sidebar.columns(2)
    step_col.button(
        "Step (+1d)",
        disabled=simulation is None or is_running or is_complete,
        key="step-simulation",
        on_click=_step_once,
        use_container_width=True,
    )
    run_col.button(
        "Run to end",
        disabled=is_complete,
        key="run-to-end",
        on_click=_run_to_end,
        use_container_width=True,
    )

    if st.session_state.settings_error:
        st.sidebar.error(st.session_state.settings_error)


def _render_empty_state() -> None:
    cfg = _current_settings()
    st.info("Set the simulation options and select Start to begin.")
    cols = st.columns(4)
    cols[0].metric("Agents", f"{cfg['population']}")
    cols[1].metric("Items", f"{cfg['item_count']}")
    cols[2].metric("Duration", f"{cfg['duration']} d")
    cols[3].metric("Mode", "Steal" if cfg["steal_mode"] else "Classic")
    st.markdown(
        """
        <div class="empty-grid">
          <div class="empty-card">
            <h4>Fixed-layout map</h4>
            <p>Agents stay anchored in strategy sectors around the Shop hub so trades and raids never scramble across ticks.</p>
          </div>
          <div class="empty-card">
            <h4>Steal a Brainrot rules</h4>
            <p>Enable Steal mode in the sidebar to simulate passive income, base lock windows, and raid attempts on open bases.</p>
          </div>
          <div class="empty-card">
            <h4>Deterministic runs</h4>
            <p>Reuse any seed and settings to reproduce the exact same trades, wealth distribution, and interaction graph.</p>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_live_dashboard() -> None:
    simulation = st.session_state.simulation
    if simulation is None:
        _render_empty_state()
        return

    if st.session_state.running:
        steps = max(1, int(st.session_state.setting_days_per_tick))
        for _ in range(steps):
            if simulation.current_day >= simulation.config.duration:
                break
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
    mode_label = "Steal mode" if simulation.config.steal_mode else "Classic mode"
    st.caption(f"Status: {status}")
    st.caption(f"{mode_label} · Seed {simulation.config.seed}")

    stats = analytics.brainrot_market_stats()
    total_volume = sum(row["trade_volume"] for row in stats)
    steal_ok = sum(e.kind == "steal_success" for e in simulation.events)
    steal_blk = sum(e.kind == "steal_blocked" for e in simulation.events)

    kpi_cols = st.columns(4)
    kpi_cols[0].metric(
        "Current day", f"{simulation.current_day} / {simulation.config.duration}"
    )
    kpi_cols[1].metric("Completed sales", f"{len(simulation.trades):,}")
    kpi_cols[2].metric("Coins traded", f"{total_volume:,}")
    kpi_cols[3].metric("Steals (ok / blk)", f"{steal_ok:,} / {steal_blk:,}")

    st.subheader("Interaction graph")
    payload = build_graph_payload(simulation)
    components.html(
        render_obsidian_graph_html(payload, height=560),
        height=568,
        scrolling=False,
    )

    recent_events = list(reversed(simulation.events[-15:]))
    if recent_events:
        st.caption("Recent interactions")
        st.dataframe(
            [
                {
                    "Day": ev.day,
                    "Event": EVENT_LABELS.get(ev.kind, ev.kind),
                    "Actor": f"Agent {ev.actor_id}",
                    "Target": "Shop" if ev.target_id is None else f"Agent {ev.target_id}",
                    "Brainrot": ev.brainrot_name or "-",
                    "Value (coins)": ev.value,
                }
                for ev in recent_events
            ],
            hide_index=True,
            width="stretch",
        )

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
    top_riser = max(rising, key=lambda row: row["price_change_percent"], default=None)
    top_faller = min(falling, key=lambda row: row["price_change_percent"], default=None)

    st.subheader("Market pulse")
    pulse_cols = st.columns(4)
    _render_pulse_item(
        pulse_cols[0],
        "Most traded",
        most_traded["name"] if most_traded else "No sales yet",
        f"{most_traded['sale_count']} sales" if most_traded else "No sales yet",
    )
    _render_pulse_item(
        pulse_cols[1],
        "Scarcest",
        scarcest["name"] if scarcest else "No items",
        f"{scarcest['supply_count']} circulating" if scarcest else "No items in this run",
    )
    _render_pulse_item(
        pulse_cols[2],
        "Rising",
        top_riser["name"] if top_riser else "No signal",
        f"+{top_riser['price_change_percent']:.1f}%" if top_riser else movement_wait,
    )
    _render_pulse_item(
        pulse_cols[3],
        "Falling",
        top_faller["name"] if top_faller else "No signal",
        f"{top_faller['price_change_percent']:.1f}%" if top_faller else movement_wait,
    )

    st.subheader("Brainrot collection")
    for start in range(0, len(stats), 3):
        card_columns = st.columns(3)
        for column, row in zip(card_columns, stats[start:start + 3]):
            with column, st.container(border=True):
                bg, fg = RARITY_STYLES.get(row["rarity"], ("#1E293B", "#CBD5E1"))
                st.markdown(
                    f'<span class="rarity-tag" style="background:{bg};color:{fg};">'
                    f'{row["rarity"]}</span>',
                    unsafe_allow_html=True,
                )
                st.markdown(f"**{row['name']}**")
                st.caption(
                    f"{row['supply_count']} in collection · {row['sale_count']} sales"
                )
                if row["observed_reference_price"] is not None:
                    market_price = f"{row['observed_reference_price']:,}"
                elif row["supply_count"]:
                    market_price = "No sales"
                else:
                    market_price = "No items"
                st.metric("Market price (coins)", market_price)
                if row["price_change_percent"] is not None:
                    movement = row["price_change_percent"]
                    direction = (
                        "Rising" if movement > 0
                        else "Falling" if movement < 0
                        else "Flat"
                    )
                    st.caption(f"{direction}: {movement:+.1f}%")
                elif row["supply_count"]:
                    st.caption("Trend after 10 sales.")
                else:
                    st.caption("No items in this run.")

    with st.expander("Market history and recent sales"):
        st.subheader("Daily market activity")
        daily_sales = analytics.daily_sales()
        if daily_sales:
            sales_col, vol_col = st.columns(2)
            sales_col.line_chart(
                daily_sales, x="day", y="sale_count",
                x_label="Day", y_label="Completed sales",
            )
            vol_col.line_chart(
                daily_sales, x="day", y="volume",
                x_label="Day", y_label="Volume (coins)",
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
                price_rows, x="day", y="price", color="brainrot",
                x_label="Day", y_label="Sale price (coins)",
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
            x="agent_id", y="estimated_wealth", color="strategy",
            x_label="Agent", y_label="Estimated wealth (coins)",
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
    _inject_styles()
    _initialize_session()
    st.markdown(
        """
        <div class="topbar">
          <div>
            <h1>Brainrot market</h1>
            <p>Seeded market simulator with fixed-position interaction mapping, trades, and base raids.</p>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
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
