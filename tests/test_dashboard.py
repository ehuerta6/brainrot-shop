from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).parents[1] / "app" / "dashboard.py"


def _app_test() -> AppTest:
    return AppTest.from_file(str(APP_PATH)).run()


def _configure(app: AppTest, **settings: int) -> AppTest:
    for name, value in settings.items():
        app.number_input(key=f"setting_{name}").set_value(value)
    app.button(key="apply-settings").click().run()
    return app


def test_dashboard_starts_with_a_clear_empty_state():
    app = _app_test()

    assert not app.exception
    assert any(
        "Set the simulation options" in info.value
        for info in app.info
    )
    assert app.button(key="pause-simulation").disabled
    assert not app.button(key="start-simulation").disabled


def test_dashboard_keeps_controls_and_seeded_run_results():
    app = _configure(
        _app_test(),
        seed=123,
        population=5,
        item_count=8,
        type_count=3,
        duration=3,
    )
    app.button(key="start-simulation").click().run()
    assert app.session_state["simulation"].current_day == 1

    app.button(key="pause-simulation").click().run()
    paused_day = app.session_state["simulation"].current_day
    assert any(caption.value == "Status: Paused" for caption in app.caption)
    app.run()
    assert app.session_state["simulation"].current_day == paused_day

    app.button(key="resume-simulation").click().run()
    while app.session_state["simulation"].current_day < 3:
        app.run()

    first_trades = list(app.session_state["simulation"].trades)
    assert app.session_state["running"] is False
    assert any(caption.value == "Status: Complete" for caption in app.caption)
    assert app.button(key="shock-purge").disabled
    assert any(header.value == "Market pulse" for header in app.subheader)
    assert any(header.value == "Brainrot collection" for header in app.subheader)
    assert {expander.label for expander in app.expander} == {
        "Market history and recent sales",
        "Agents and strategies",
    }
    assert any(
        "Tiki Toki Tamborín" in markdown.value
        for markdown in app.markdown
    )
    assert len(app.image) == 0
    assert not app.exception

    app.button(key="reset-simulation").click().run()
    assert app.session_state["simulation"] is None
    app.button(key="start-simulation").click().run()
    while app.session_state["simulation"].current_day < 3:
        app.run()
    assert app.session_state["simulation"].trades == first_trades
    assert not app.exception


def test_dashboard_explains_a_completed_run_with_no_items():
    app = _configure(
        _app_test(),
        population=3,
        item_count=0,
        type_count=2,
        duration=1,
    )
    app.button(key="start-simulation").click().run()

    assert app.session_state["simulation"].current_day == 1
    assert any(caption.value == "Status: Complete" for caption in app.caption)
    assert any(metric.value == "No items" for metric in app.metric)
    assert any("No signal" in markdown.value for markdown in app.markdown)
    assert any(caption.value == "No items in this run" for caption in app.caption)
    assert not app.exception


def test_dashboard_marks_a_populated_brainrot_with_no_sales():
    app = _configure(
        _app_test(),
        population=3,
        starting_coins=0,
        item_count=1,
        type_count=2,
        duration=1,
    )
    app.button(key="start-simulation").click().run()

    market_prices = [
        metric.value
        for metric in app.metric
        if metric.label == "Market price (coins)"
    ]
    assert app.session_state["simulation"].current_day == 1
    assert app.session_state["simulation"].trades == []
    assert "No sales" in market_prices
    assert "0" not in market_prices
    assert not any(
        metric.label in {"Rising", "Falling"}
        for metric in app.metric
    )
    assert sum(
        caption.value == "Needs 10 sales" for caption in app.caption
    ) == 2
    assert not app.exception


def test_dashboard_tracks_a_spectator_pick_through_completion():
    app = _configure(
        _app_test(),
        population=5,
        item_count=8,
        type_count=3,
        duration=2,
    )
    app.selectbox(key="prediction_kind").set_value("Agent").run()
    app.number_input(key="prediction_agent").set_value(2).run()
    app.button(key="start-simulation").click().run()

    assert app.session_state["prediction"] == {"kind": "agent", "target": 2}
    assert any("Tracking pick" in markdown.value for markdown in app.markdown)
    while app.session_state["simulation"].current_day < 2:
        app.run()

    assert app.session_state["simulation"].current_day == 2
    assert any(
        "Prediction won" in markdown.value or "Prediction lost" in markdown.value
        for markdown in app.markdown
    )
    app.button(key="reset-simulation").click().run()
    assert app.session_state["prediction"] is None
    assert not app.exception


def test_dashboard_triggers_market_shock_and_runs_isolated_experiment():
    app = _configure(
        _app_test(),
        population=5,
        item_count=8,
        type_count=3,
        duration=2,
    )
    app.button(key="start-simulation").click().run()
    simulation = app.session_state["simulation"]
    app.button(key="shock-purge").click().run()

    assert any(shock.kind == "purge_day" for shock in simulation.shocks)
    assert any("Market shocks triggered" in caption.value for caption in app.caption)

    app.number_input(key="arena_seeds").set_value(2)
    app.button(key="run-experiment").click().run()
    assert app.session_state["simulation"] is simulation
    assert app.session_state["arena_result"]["num_seeds"] == 2
    assert not app.exception
