# BrainrotShop

BrainrotShop is a local, in-memory market simulator. It keeps its state in the current Streamlit session and does not write simulation data to the shop's JSON files.

## Run the dashboard

Use Python 3.12 or newer:

```sh
python -m pip install -r requirements.txt
streamlit run app/dashboard.py
```

The sidebar accepts a seed, agent count, starting coins, item count, type count, preference interval, and run duration. Select **Apply settings** after changing values, then select **Start** to begin. Use **Pause** and **Resume** to control the run, and **Reset** to discard the current run and its history. Reusing the same settings and seed reproduces the same results.

The page reports completed sales and volume in coins, sale-price history by type, reference prices, estimated wealth, strategy comparisons, agent inventory, and recent sales. A type without completed sales is marked as a base-value estimate; a type with no items has no available reference price.

## Verify

```sh
python -m pytest -q
```
