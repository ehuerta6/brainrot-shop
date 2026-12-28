import csv
import io

import streamlit as st
from simulation import (
    SimulationAnalytics,
    SimulationConfig,
    SimulationEngine,
    build_arena_config,
    build_graph_payload,
    render_live_arena_html,
    render_obsidian_graph_html,
    run_strategy_experiment,
)
from simulation.catalog import BRAINROT_CATALOG
from simulation.engine import STRATEGIES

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


def _rows_to_csv(rows: list[dict]) -> str:
    if not rows:
        return ""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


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
        .pick-banner {
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 12px;
            background: #111827;
            border: 1px solid #2A3649;
            border-left: 3px solid #3B82F6;
            border-radius: 8px;
            padding: 12px 16px;
            margin: 10px 0 14px 0;
        }
        .pick-banner.won {
            border-left-color: #34D399;
        }
        .pick-banner.lost {
            border-left-color: #F87171;
        }
        .pick-title {
            font-size: 0.72rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #94A3B8;
            font-weight: 600;
        }
        .pick-main {
            font-size: 1.0rem;
            font-weight: 700;
            color: #F8FAFC;
        }
        .pick-stats {
            display: flex;
            gap: 16px;
            font-size: 0.85rem;
            color: #CBD5E1;
            font-variant-numeric: tabular-nums;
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
    st.session_state.setdefault("setting_steal_mode", True)
    st.session_state.setdefault("setting_use_custom_mix", False)
    default_per = DEFAULT_SETTINGS.population // len(STRATEGIES)
    for strat in STRATEGIES:
        st.session_state.setdefault(f"mix_{strat}", default_per)
    st.session_state.setdefault("setting_hype_target", "Random")
    st.session_state.setdefault("prediction_kind", "None")
    st.session_state.setdefault("prediction_agent", 1)
    st.session_state.setdefault("prediction_strategy", STRATEGIES[0])
    st.session_state.setdefault("prediction", None)
    st.session_state.setdefault("arena_seeds", 5)
    st.session_state.setdefault("arena_result", None)
    st.session_state.setdefault("arena_error", None)
    st.session_state.setdefault("shock_feedback", None)
    st.session_state.setdefault("simulation", None)
    st.session_state.setdefault("running", False)
    st.session_state.setdefault("settings_error", None)
    st.session_state.setdefault("arena_nonce", 0)


def _current_strategy_mix() -> dict[str, int] | None:
    if not st.session_state.get("setting_use_custom_mix", False):
        return None
    return {
        strat: int(st.session_state.get(f"mix_{strat}", 0))
        for strat in STRATEGIES
    }


def _current_settings() -> dict:
    return {
        "seed": int(st.session_state["setting_seed"]),
        "population": int(st.session_state["setting_population"]),
        "starting_coins": int(st.session_state["setting_starting_coins"]),
        "item_count": int(st.session_state["setting_item_count"]),
        "type_count": int(st.session_state["setting_type_count"]),
        "preference_interval": int(st.session_state["setting_preference_interval"]),
        "duration": int(st.session_state["setting_duration"]),
        "steal_mode": bool(st.session_state["setting_steal_mode"]),
        "strategy_mix": _current_strategy_mix(),
    }


def _capture_prediction() -> dict | None:
    kind = st.session_state.get("prediction_kind", "None")
    if kind == "Agent":
        return {"kind": "agent", "target": int(st.session_state["prediction_agent"])}
    if kind == "Strategy":
        return {"kind": "strategy", "target": str(st.session_state["prediction_strategy"])}
    return None


def _start_simulation() -> None:
    try:
        config = SimulationConfig(**_current_settings())
    except (ValueError, TypeError) as error:
        st.session_state.settings_error = str(error)
        return
    st.session_state.simulation = SimulationEngine(config)
    st.session_state.prediction = _capture_prediction()
    st.session_state.shock_feedback = None
    st.session_state.running = True
    st.session_state.settings_error = None
    st.session_state.arena_nonce = int(st.session_state.get("arena_nonce", 0)) + 1


def _pause_simulation() -> None:
    st.session_state.running = False


def _resume_simulation() -> None:
    st.session_state.running = True


def _reset_simulation() -> None:
    st.session_state.simulation = None
    st.session_state.prediction = None
    st.session_state.shock_feedback = None
    st.session_state.running = False
    st.session_state.settings_error = None
    st.session_state.arena_nonce = int(st.session_state.get("arena_nonce", 0)) + 1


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
        except (ValueError, TypeError) as error:
            st.session_state.settings_error = str(error)
            return
        simulation = SimulationEngine(config)
        st.session_state.simulation = simulation
        st.session_state.prediction = _capture_prediction()
        st.session_state.settings_error = None
    simulation.run()
    st.session_state.running = False


def _trigger_shock(action: str) -> None:
    simulation = st.session_state.simulation
    if simulation is None:
        return
    try:
        if action == "purge":
            shock = simulation.trigger_purge_day()
        elif action == "hype":
            target = st.session_state.get("setting_hype_target", "Random")
            item_type = None if target == "Random" else target
            shock = simulation.trigger_hype_wave(item_type=item_type, multiplier=2.5)
        elif action == "supply":
            shock = simulation.trigger_supply_drop(count=3, discount=0.7)
        elif action == "stimulus":
            shock = simulation.trigger_cash_shock(delta_per_agent=50)
        elif action == "crash":
            shock = simulation.trigger_cash_shock(delta_per_agent=-50)
        else:
            return
        st.session_state.shock_feedback = f"{shock.label}: {shock.detail}"
    except ValueError as error:
        st.session_state.shock_feedback = f"Shock failed: {error}"


def _run_arena_experiment() -> None:
    try:
        config = SimulationConfig(**_current_settings())
        num_seeds = int(st.session_state.get("arena_seeds", 5))
        result = run_strategy_experiment(config, num_seeds=num_seeds)
        st.session_state.arena_result = result
        st.session_state.arena_error = None
    except (ValueError, TypeError) as error:
        st.session_state.arena_error = str(error)


def _render_pulse_item(column, label: str, value: str, detail: str) -> None:
    with column, st.container(border=True):
        st.caption(label)
        st.markdown(f"**{value}**")
        st.caption(detail)


def _apply_settings() -> None:
    try:
        SimulationConfig(**_current_settings())
        st.session_state.settings_error = None
        st.session_state.arena_result = None
        st.session_state.arena_error = None
        st.session_state.arena_nonce = int(st.session_state.get("arena_nonce", 0)) + 1
    except (ValueError, TypeError) as error:
        st.session_state.settings_error = str(error)


def _render_settings() -> None:
    st.sidebar.markdown("#### Settings")
    r1a, r1b = st.sidebar.columns(2)
    r1a.number_input("Seed", step=1, key="setting_seed")
    r1b.number_input("Agents", min_value=2, step=1, key="setting_population")
    r2a, r2b = st.sidebar.columns(2)
    r2a.number_input("Items", min_value=0, step=1, key="setting_item_count")
    r2b.number_input("Days", min_value=1, step=1, key="setting_duration")
    r3a, r3b = st.sidebar.columns(2)
    r3a.number_input(
        "Coins", min_value=0, step=1, key="setting_starting_coins"
    )
    r3b.number_input(
        "Types",
        min_value=1,
        max_value=len(BRAINROT_CATALOG),
        step=1,
        key="setting_type_count",
    )
    st.sidebar.number_input(
        "Pref. shift (days)",
        min_value=1,
        step=1,
        key="setting_preference_interval",
    )
    st.sidebar.checkbox(
        "Steal mode (passive income + raids)",
        key="setting_steal_mode",
    )
    st.sidebar.checkbox(
        "Custom strategy mix",
        key="setting_use_custom_mix",
    )
    if st.session_state.get("setting_use_custom_mix", False):
        mix_cols = st.sidebar.columns(2)
        for idx, strat in enumerate(STRATEGIES):
            mix_cols[idx % 2].number_input(
                strat.title(),
                min_value=0,
                step=1,
                key=f"mix_{strat}",
            )
    st.sidebar.button(
        "Apply settings",
        key="apply-settings",
        on_click=_apply_settings,
        use_container_width=True,
    )

    st.sidebar.slider(
        "Days per tick",
        min_value=1,
        max_value=30,
        step=1,
        key="setting_days_per_tick",
    )


def _render_prediction_sidebar() -> None:
    st.sidebar.markdown("#### Spectator pick")
    has_run = st.session_state.simulation is not None
    st.sidebar.selectbox(
        "Prediction target",
        options=["None", "Agent", "Strategy"],
        disabled=has_run,
        key="prediction_kind",
    )
    kind = st.session_state.get("prediction_kind", "None")
    if kind == "Agent":
        max_agents = max(2, int(st.session_state["setting_population"]))
        st.sidebar.number_input(
            "Agent #",
            min_value=1,
            max_value=max_agents,
            step=1,
            disabled=has_run,
            key="prediction_agent",
        )
    elif kind == "Strategy":
        strategy_mix = _current_strategy_mix()
        strategy_options = [
            strategy for strategy in STRATEGIES
            if strategy_mix is None or strategy_mix.get(strategy, 0) > 0
        ]
        if st.session_state.get("prediction_strategy") not in strategy_options:
            st.session_state.prediction_strategy = strategy_options[0]
        st.sidebar.selectbox(
            "Strategy",
            options=strategy_options,
            disabled=has_run,
            key="prediction_strategy",
        )


def _render_god_mode_sidebar() -> None:
    simulation = st.session_state.simulation
    disabled = (
        simulation is None
        or simulation.current_day >= simulation.config.duration
    )
    st.sidebar.markdown("#### God Mode shocks")
    type_options = ["Random"] + [
        b.brainrot_id for b in BRAINROT_CATALOG[: int(st.session_state["setting_type_count"])]
    ]
    if st.session_state.get("setting_hype_target") not in type_options:
        st.session_state.setting_hype_target = "Random"
    name_by_id = {b.brainrot_id: b.name for b in BRAINROT_CATALOG}
    st.sidebar.selectbox(
        "Hype target",
        options=type_options,
        format_func=lambda v: "Random" if v == "Random" else name_by_id.get(v, v),
        disabled=disabled,
        key="setting_hype_target",
    )
    g1, g2 = st.sidebar.columns(2)
    g1.button(
        "Purge Day",
        disabled=disabled,
        key="shock-purge",
        on_click=_trigger_shock,
        args=("purge",),
        use_container_width=True,
    )
    g2.button(
        "Hype 2.5×",
        disabled=disabled,
        key="shock-hype",
        on_click=_trigger_shock,
        args=("hype",),
        use_container_width=True,
    )
    g3, g4 = st.sidebar.columns(2)
    g3.button(
        "Supply Drop",
        disabled=disabled,
        key="shock-supply",
        on_click=_trigger_shock,
        args=("supply",),
        use_container_width=True,
    )
    g4.button(
        "Stimulus +50",
        disabled=disabled,
        key="shock-stimulus",
        on_click=_trigger_shock,
        args=("stimulus",),
        use_container_width=True,
    )
    st.sidebar.button(
        "Crash -50",
        disabled=disabled,
        key="shock-crash",
        on_click=_trigger_shock,
        args=("crash",),
        use_container_width=True,
    )
    if st.session_state.get("shock_feedback"):
        st.sidebar.caption(st.session_state.shock_feedback)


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


def _render_prediction_banner(analytics: SimulationAnalytics) -> None:
    result = analytics.evaluate_prediction(st.session_state.get("prediction"))
    if result is None:
        return
    if result.get("no_agents"):
        outcome = (
            "Prediction lost · no agents in strategy"
            if result["is_complete"]
            else "No agents in selected strategy"
        )
        css_class = "lost" if result["is_complete"] else ""
    elif result["is_complete"]:
        outcome = "Prediction won" if result["won"] else "Prediction lost"
        css_class = "won" if result["won"] else "lost"
    else:
        outcome = "Leading" if result["is_leading"] else "Tracking pick"
        css_class = ""
    delta_str = (
        f"▲ +{result['rank_delta']}"
        if result["rank_delta"] > 0
        else f"▼ {result['rank_delta']}"
        if result["rank_delta"] < 0
        else "—"
    )
    wealth_label = "Wealth" if result["kind"] == "agent" else "Median wealth"
    wealth_delta = f"{result['wealth_delta']:+,}"
    raid_alerts = " · ".join(result.get("raid_alerts", [])) or "No raid alerts"
    st.markdown(
        f"""
        <div class="pick-banner {css_class}">
          <div>
            <div class="pick-title">{outcome}</div>
            <div class="pick-main">{result['target']} ({result['strategy']})</div>
          </div>
          <div class="pick-stats">
            <span>Rank <strong>#{result['rank']}/{result['total_ranked']}</strong> ({delta_str})</span>
            <span>{wealth_label} <strong>{result['wealth']:,}</strong></span>
            <span>Wealth Δ <strong>{wealth_delta}</strong></span>
            <span>Steals W/L <strong>{result['steals_won']}/{result['steals_lost']}</strong></span>
            <span>Raids <strong>{raid_alerts}</strong></span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_strategy_arena() -> None:
    st.subheader("Strategy arena")
    a_col1, a_col2 = st.columns([1, 3])
    with a_col1:
        st.number_input(
            "Experiment seeds",
            min_value=1,
            max_value=50,
            step=1,
            key="arena_seeds",
        )
        st.button(
            "Run Experiment",
            key="run-experiment",
            on_click=_run_arena_experiment,
            use_container_width=True,
        )
    if st.session_state.get("arena_error"):
        a_col2.error(st.session_state.arena_error)
        return

    result = st.session_state.get("arena_result")
    if result is None:
        a_col2.info(
            "Run multiple seeds with the current settings and strategy mix to compare win rates, median wealth, and raids without modifying the active run."
        )
        return

    with a_col2:
        m_cols = st.columns(3)
        m_cols[0].metric("Seeds run", f"{result['num_seeds']}")
        m_cols[1].metric("Avg Gini", f"{result['avg_gini']:.3f}")
        m_cols[2].metric("Avg turnover", f"{result['avg_turnover']:.2f}×")
        st.dataframe(
            [
                {
                    "Strategy": r["strategy"],
                    "Wins": r["win_count"],
                    "Win rate (%)": round(r["win_rate"] * 100, 1),
                    "Median wealth": r["median_wealth"],
                    "Avg steals W": r["avg_steals_won"],
                    "Avg steals L": r["avg_steals_lost"],
                }
                for r in result["summary"]
            ],
            hide_index=True,
            width="stretch",
        )
        st.download_button(
            "Export arena CSV",
            data=_rows_to_csv(result["summary"]),
            file_name="strategy_arena_summary.csv",
            mime="text/csv",
            key="export-arena-csv",
        )
        st.download_button(
            "Export per-seed metrics CSV",
            data=_rows_to_csv(result["runs"]),
            file_name="strategy_arena_runs.csv",
            mime="text/csv",
            key="export-arena-runs-csv",
        )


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
            <h4>God Mode &amp; raids</h4>
            <p>Trigger Purge Day, Hype Waves, Supply Drops, or cash shocks mid-run and watch the leaderboard react.</p>
          </div>
          <div class="empty-card">
            <h4>Strategy arena</h4>
            <p>Pick a spectator winner before Start or run multi-seed experiments to measure win rates, Gini, and turnover.</p>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    _render_strategy_arena()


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

    _render_prediction_banner(analytics)

    stats = analytics.brainrot_market_stats()
    econ = analytics.economy_metrics()
    steal_ok = sum(e.kind == "steal_success" for e in simulation.events)
    steal_blk = sum(e.kind == "steal_blocked" for e in simulation.events)

    kpi_cols = st.columns(6)
    kpi_cols[0].metric(
        "Current day", f"{simulation.current_day} / {simulation.config.duration}"
    )
    kpi_cols[1].metric("Completed sales", f"{econ['trade_count']:,}")
    kpi_cols[2].metric("Coins traded", f"{econ['total_volume']:,}")
    kpi_cols[3].metric("Steals (ok / blk)", f"{steal_ok:,} / {steal_blk:,}")
    kpi_cols[4].metric("Gini", f"{econ['gini_coefficient']:.3f}")
    kpi_cols[5].metric("Turnover", f"{econ['turnover_rate']:.2f}×")

    if simulation.hype_multipliers:
        name_by_id = {b.brainrot_id: b.name for b in BRAINROT_CATALOG}
        hype_str = ", ".join(
            f"{name_by_id.get(k, k)} ({v:.1f}×)"
            for k, v in simulation.hype_multipliers.items()
        )
        st.caption(f"Active Hype Waves: {hype_str}")

    st.subheader("Interaction graph")
    payload = build_graph_payload(simulation)
    st.iframe(
        render_obsidian_graph_html(payload, height=560),
        height=568,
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

    if simulation.shocks:
        st.caption("Market shocks triggered")
        st.dataframe(
            [
                {
                    "Day": s.day,
                    "Shock": s.label,
                    "Detail": s.detail,
                }
                for s in reversed(simulation.shocks[-10:])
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

    st.subheader("Leaderboard & story")
    titles = analytics.dynamic_titles()
    if titles:
        t_cols = st.columns(len(titles))
        for col, item in zip(t_cols, titles):
            with col, st.container(border=True):
                st.caption(item["title"])
                st.markdown(f"**Agent {item['agent_id']}**")
                st.caption(
                    f"{item['strategy']} · {item['metric_label']}: {item['metric_value']:,}"
                )

    lb = analytics.leaderboard(top_n=5, bottom_n=3)
    lb_left, lb_right = st.columns(2)
    with lb_left:
        st.caption("Top 5 by wealth")
        st.dataframe(
            [
                {
                    "Rank": f"#{r['rank']}",
                    "Δ": (
                        f"▲ +{r['rank_delta']}"
                        if r["rank_delta"] > 0
                        else f"▼ {r['rank_delta']}"
                        if r["rank_delta"] < 0
                        else "—"
                    ),
                    "Agent": f"Agent {r['agent_id']}",
                    "Strategy": r["strategy"],
                    "Wealth": r["estimated_wealth"],
                    "Steals W/L": f"{r['steals_won']}/{r['steals_lost']}",
                }
                for r in lb["top"]
            ],
            hide_index=True,
            width="stretch",
        )
    with lb_right:
        st.caption("Bottom 3 by wealth")
        st.dataframe(
            [
                {
                    "Rank": f"#{r['rank']}",
                    "Δ": (
                        f"▲ +{r['rank_delta']}"
                        if r["rank_delta"] > 0
                        else f"▼ {r['rank_delta']}"
                        if r["rank_delta"] < 0
                        else "—"
                    ),
                    "Agent": f"Agent {r['agent_id']}",
                    "Strategy": r["strategy"],
                    "Wealth": r["estimated_wealth"],
                    "Steals W/L": f"{r['steals_won']}/{r['steals_lost']}",
                }
                for r in lb["bottom"]
            ],
            hide_index=True,
            width="stretch",
        )

    rv_col, hl_col = st.columns(2)
    with rv_col:
        st.caption("Top rivalries")
        rivalries = analytics.rivalries(limit=5)
        if rivalries:
            st.dataframe(
                [
                    {
                        "Pair": f"Agent {r['agent_a']} ↔ Agent {r['agent_b']}",
                        "Steals": r["steals"],
                        "Blocked": r["blocked"],
                        "Trades": r["trades"],
                        "Intensity": r["intensity_score"],
                    }
                    for r in rivalries
                ],
                hide_index=True,
                width="stretch",
            )
        else:
            st.info("No agent-to-agent rivalries recorded yet.")
    with hl_col:
        st.caption("Highlights feed")
        highlights = analytics.highlights(limit=6)
        if highlights:
            st.dataframe(
                [
                    {
                        "Day": h["day"],
                        "Type": h["label"],
                        "Event": h["summary"],
                    }
                    for h in highlights
                ],
                hide_index=True,
                width="stretch",
            )
        else:
            st.info("No high-value trades or heists yet.")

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

    _render_strategy_arena()

    with st.expander("Market history and recent sales"):
        st.subheader("Daily market activity")
        daily_sales = analytics.daily_sales()
        if daily_sales:
            sales_col, vol_col, shock_col = st.columns(3)
            sales_col.line_chart(
                daily_sales, x="day", y="sale_count",
                x_label="Day", y_label="Completed sales",
            )
            vol_col.line_chart(
                daily_sales, x="day", y="volume",
                x_label="Day", y_label="Volume (coins)",
            )
            shock_col.line_chart(
                daily_sales, x="day", y="shock_count",
                x_label="Day", y_label="Market shocks",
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
                        "Seller": (
                            "Shop" if trade.seller_id == 0 else trade.seller_id
                        ),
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
        strategy_rows = [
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
        ]
        st.dataframe(
            strategy_rows,
            hide_index=True,
            width="stretch",
        )
        econ_rows = [
            {
                "Seed": simulation.config.seed,
                "Day": simulation.current_day,
                "Gini": econ["gini_coefficient"],
                "Turnover": econ["turnover_rate"],
                "Total wealth": econ["total_wealth"],
                "Total volume": econ["total_volume"],
                "Trades": econ["trade_count"],
                "Shocks": econ["shock_count"],
            }
        ]
        st.download_button(
            "Export economy metrics CSV",
            data=_rows_to_csv(econ_rows),
            file_name="economy_metrics.csv",
            mime="text/csv",
            key="export-economy-csv",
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


def _render_live_arena_tab() -> None:
    try:
        cfg = SimulationConfig(**_current_settings())
    except (ValueError, TypeError) as error:
        st.warning(f"Invalid sidebar settings ({error}) — showing last valid defaults.")
        cfg = DEFAULT_SETTINGS
    days_per_tick = int(st.session_state.get("setting_days_per_tick", 1))
    auto_start = st.session_state.simulation is None or bool(st.session_state.running)
    arena_cfg = build_arena_config(
        cfg,
        days_per_tick=days_per_tick,
        auto_start=auto_start,
        spectator_pick=_capture_prediction(),
        arena_nonce=int(st.session_state.get("arena_nonce", 0)),
    )
    mode_text = "Steal mode" if arena_cfg["stealMode"] else "Classic mode"
    st.caption(
        f"Synced with sidebar: Seed {arena_cfg['seed']} · "
        f"{arena_cfg['population']} agents · {arena_cfg['itemCount']} items · "
        f"{arena_cfg['startingCoins']} coins · {arena_cfg['duration']}s · "
        f"{mode_text} · {arena_cfg['speedMultiplier']}×"
    )
    st.iframe(
        render_live_arena_html(arena_cfg, height=740),
        height=748,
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
            <p>Real-time 60fps arena with House Mode, vendettas, bounties, and deterministic market lab.</p>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    _render_controls()
    if st.session_state.simulation is not None:
        _render_god_mode_sidebar()
    _render_settings()
    _render_prediction_sidebar()

    tab_arena, tab_lab = st.tabs(["Live Arena (60fps)", "Market Lab"])
    with tab_arena:
        _render_live_arena_tab()

    run_every = 1 if st.session_state.running else None

    @st.fragment(run_every=run_every, key="simulation-dashboard")
    def live_dashboard() -> None:
        _render_live_dashboard()

    with tab_lab:
        live_dashboard()


if __name__ == "__main__":
    main()
