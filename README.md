# BrainrotShop

BrainrotShop is a local, in-memory market simulator. It keeps its state in the current Streamlit session and does not write simulation data to the shop's JSON files.

![Original BrainrotShop character collection](app/assets/brainrot-collection.png)

The collection artwork is original and stored locally with the app.

## Run the dashboard

Use Python 3.12 or newer with `uv`:

```sh
uv run --with-requirements requirements.txt streamlit run app/dashboard.py
```

The sidebar accepts a seed, agent count, starting coins, item count, brainrot count, preference interval, and run duration, plus **Steal a Brainrot mode** (base locks, raids, and passive income). Select **Apply settings** after changing values, then select **Start** to begin. Use **Days per tick** to speed up playback, **Step (+1d)** to advance one day while paused, **Run to end** to finish immediately, **Pause** / **Resume** to control playback, and **Reset** to discard the current run and its history. Reusing the same settings and seed reproduces the same results.

The main view focuses on named brainrots, their rarity, collection size, completed sales, observed market price, price movement when enough trades exist, and the interactive Obsidian-style **Interaction graph**. Market history and recent sales are available in one expandable section; agent wealth, inventory, and strategy comparisons are in another.

## Legacy CLI shop

A separate JSON-backed CLI marketplace also lives under `app/` (`app/main.py`, `app/cli/`, `app/services/`, `app/repositories/`, `app/models/`). Run it from the repository root with:

```sh
uv run --with-requirements requirements.txt python app/main.py
```

## Verify

```sh
uv run --with-requirements requirements-dev.txt ruff check app tests
uv run --with-requirements requirements-dev.txt python -m compileall -q app tests
uv run --with-requirements requirements-dev.txt pytest -q
```
