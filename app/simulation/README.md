# Simulation decision rules

The simulator runs in memory and uses a private random generator initialized from its seed. It does not call the shop repositories or write to the shop's JSON data.

- Agents rotate through collector, trader, hoarder, follower, and random strategies. Their first preference changes are staggered by agent ID; later changes happen at the configured interval.
- Collectors list unwanted duplicates and buy affordable listings for their preferred brainrot. Traders list frequently and buy below the recent reference price. Hoarders favor scarce brainrots and rarely list them. Followers react to brainrots with recent sales. Random agents list and buy with fixed probabilities.
- The active brainrot collection has a small, named roster with rarity and base value. When there are more items than brainrots, each gets a small baseline supply and the remainder goes to the first brainrot; with at most one item per brainrot, the first receives all items.
- A brainrot's reference price is the median of its latest five completed sales, or its item's base value before any sales. Brainrots without items have no reference price. Sellers add a strategy markup. Active listings are repriced from that reference, reduced for age and competing listings, and cancelled after they remain unsold for the strategy's configured number of preference intervals.
- A purchase checks that the listing is active, the buyer is not its seller, and the buyer can afford it before changing cash or ownership. Buyers are processed sequentially, so an active listing can complete at most one sale per day.
- Every day records its completed trades, total coins, and active listings. A day with no trades is still recorded.
