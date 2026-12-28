# BrainrotShop

BrainrotShop is a local, in-memory market simulator. It keeps its state in the current Streamlit session and does not write simulation data to the shop's JSON files.

![Original BrainrotShop character collection](app/assets/brainrot-collection.png)

The collection artwork is original and stored locally with the app.

## Run the dashboard

Use Python 3.12 or newer:

```sh
python -m pip install -r requirements.txt
streamlit run app/dashboard.py
```

The sidebar accepts a seed, agent count, starting coins, item count, brainrot count, preference interval, and run duration. Select **Apply settings** after changing values, then select **Start** to begin. Use **Pause** and **Resume** to control the run, and **Reset** to discard the current run and its history. Reusing the same settings and seed reproduces the same results.

The main view focuses on named brainrots, their rarity, collection size, completed sales, observed market price, and price movement when enough trades exist. Market history and recent sales are available in one expandable section; agent wealth, inventory, and strategy comparisons are in another. Brainrots without sales or circulating items are labeled clearly instead of being shown as zero-price results.

## Verify

```sh
python -m pytest -q
```
