# Tables of the registered question

Written by `run_analysis.py`. Numbers only: the reading is yours. Definitions: `../../README.md`.

## a) Reached by directed paths from the drained wallets

| network | order | list | listed | sampled | reached | share_reached | s_in_usd | s_in_on_paths_usd | share_on_paths | share_at_reached |
|---|---|---|---|---|---|---|---|---|---|---|
| binance_eth | by direction | ethereum | 608 | 608 | 6 | 1.0% | 1,318.5 m | 1,208.4 m | 91.7% | 91.7% |
| binance_eth | by direction | ethereum, the 6 with most inbound value | 6 | 6 | 6 | 100.0% | 1,208.4 m | 1,208.4 m | 100.0% | 100.0% |
| binance_eth | by direction | ethereum, the others | 602 | 602 | 0 | 0.0% | 110.0 m | 0.0 m | 0.0% | 0.0% |
| binance_eth | in time order [beyond course] | ethereum | 608 | 608 | 6 | 1.0% | 1,318.5 m | 1,208.4 m | 91.7% | 91.7% |
| binance_joined | by direction | ethereum | 608 | 608 | 299 | 49.2% | 1,318.5 m | 1,249.1 m | 94.7% | 94.7% |
| binance_joined | by direction | ethereum, the 6 with most inbound value | 6 | 6 | 6 | 100.0% | 1,208.4 m | 1,208.4 m | 100.0% | 100.0% |
| binance_joined | by direction | ethereum, the others | 602 | 602 | 293 | 48.7% | 110.0 m | 40.7 m | 37.0% | 37.0% |
| binance_joined | by direction | bitcoin | 19 | 19 | 19 | 100.0% | 1,452.5 m | 1,452.5 m | 100.0% | 100.0% |
| binance_joined | by direction | ethereum and bitcoin | 627 | 627 | 318 | 50.7% | 2,770.9 m | 2,701.6 m | 97.5% | 97.5% |
| binance_joined | in time order [beyond course] | ethereum | 608 | 608 | 272 | 44.7% | 1,318.5 m | 1,245.0 m | 94.4% | 94.4% |
| binance_joined | in time order [beyond course] | bitcoin | 19 | 19 | 19 | 100.0% | 1,452.5 m | 1,452.5 m | 100.0% | 100.0% |
| binance_joined | in time order [beyond course] | ethereum and bitcoin | 627 | 627 | 291 | 46.4% | 2,770.9 m | 2,697.5 m | 97.3% | 97.3% |

### What the answer rests on (binance_joined, by direction, Ethereum list)

| variant | sampled | reached | share_reached | share_on_paths | share_at_reached |
|---|---|---|---|---|---|
| as built | 608 | 299 | 49.2% | 94.7% | 94.7% |
| no swap links | 608 | 6 | 1.0% | 91.7% | 91.7% |
| without the swaps into funders | 608 | 122 | 20.1% | 93.0% | 93.0% |
| only links of at least USD 1,000 | 608 | 299 | 49.2% | 94.7% | 94.7% |
| only links of at least USD 10,000 | 608 | 285 | 46.9% | 94.6% | 94.6% |
| only links of at least USD 100,000 | 608 | 155 | 25.5% | 94.7% | 94.7% |
| only links of at least USD 1,000,000 | 608 | 6 | 1.0% | 98.6% | 98.6% |
| traces cut to 1 hops | 608 | 5 | 0.8% | 89.7% | 89.7% |
| traces cut to 2 hops | 608 | 6 | 1.0% | 91.7% | 91.7% |
| traces cut to 3 hops | 608 | 171 | 28.1% | 93.3% | 93.3% |
| traces cut to 4 hops | 608 | 277 | 45.6% | 94.5% | 94.5% |
| traces cut to 5 hops | 608 | 292 | 48.0% | 94.7% | 94.7% |
| traces cut to 6 hops | 608 | 297 | 48.8% | 94.7% | 94.7% |
| traces cut to 7 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 8 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 9 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 10 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 11 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 12 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 13 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 14 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 15 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 16 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 17 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 18 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 19 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 20 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 21 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 22 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 23 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 24 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 25 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 26 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 27 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 28 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 29 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |
| traces cut to 30 hops | 608 | 299 | 49.2% | 94.7% | 94.7% |

## b) How long until an address first transfers funds onward

| network | group | hop | received | paid_on | not_paid_on | median_min | share_within_10_min | share_within_1_d | median_blocks | first_move_by_another_party | paid_out_10x_what_came_in |
|---|---|---|---|---|---|---|---|---|---|---|---|
| binance_eth | all | all | 780 | 144 | 636 | 8.9 | 52.1% | 83.3% | 44.5 | 2 | 2 |
| binance_eth | seed, FBI-listed | all | 608 | 6 | 602 | 27,244.0 | 0.0% | 16.7% | 135,790.5 | 0 | 0 |
| binance_eth | seed, other | all | 14 | 14 | 0 | 5.1 | 71.4% | 100.0% | 25.5 | 1 | 0 |
| binance_eth | traced | all | 158 | 124 | 34 | 8.6 | 52.4% | 84.7% | 43.0 | 1 | 2 |
| binance_tron | all | all | 2,907 | 2,903 | 4 | 1.6 | 88.2% | 99.3% | 32.0 | 0 | 23 |
| binance_tron | seed, other | all | 3 | 3 | 0 | 24.9 | 33.3% | 100.0% | 516.5 | 0 | 0 |
| binance_tron | traced | all | 2,904 | 2,900 | 4 | 1.6 | 88.3% | 99.3% | 32.0 | 0 | 23 |
| binance_btc | all | all | 30 | 11 | 19 | 0.0 | 100.0% | 100.0% | 0.0 | 0 | 0 |
| binance_btc | seed, FBI-listed | all | 19 | 0 | 19 |  |  |  |  | 0 | 0 |
| binance_btc | seed, other | all | 6 | 6 | 0 | 0.0 | 100.0% | 100.0% | 0.0 | 0 | 0 |
| binance_btc | traced | all | 5 | 5 | 0 | 0.0 | 100.0% | 100.0% | 0.0 | 0 | 0 |
| binance_eth_swaps | all | all | 133 | 96 | 37 | 14.2 | 41.7% | 96.9% | 71.0 | 0 | 3 |
| binance_eth_swaps | traced | all | 133 | 96 | 37 | 14.2 | 41.7% | 96.9% | 71.0 | 0 | 3 |
| binance_btc_swaps | all | all | 309 | 303 | 6 | 84.4 | 22.1% | 88.4% | 10.0 | 0 | 0 |
| binance_btc_swaps | traced | all | 309 | 303 | 6 | 84.4 | 22.1% | 88.4% | 10.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | all | 6,989 | 6,780 | 209 | 43.1 | 30.3% | 99.9% | 4.0 | 0 | 0 |
| binance_btc_swaps_from_eth | traced | all | 6,989 | 6,780 | 209 | 43.1 | 30.3% | 99.9% | 4.0 | 0 | 0 |
| bybit | all | all | 7,075 | 7,074 | 1 | 2.8 | 76.1% | 99.2% | 14.0 | 0 | 3 |
| bybit | seed, FBI-listed | all | 51 | 51 | 0 | 8,306.2 | 2.0% | 7.8% | 41,296.0 | 0 | 0 |
| bybit | traced | all | 7,024 | 7,023 | 1 | 2.8 | 76.6% | 99.8% | 14.0 | 0 | 3 |

### By hop (all followed wallets)

| network | group | hop | received | paid_on | not_paid_on | median_min | share_within_10_min | share_within_1_d | median_blocks | first_move_by_another_party | paid_out_10x_what_came_in |
|---|---|---|---|---|---|---|---|---|---|---|---|
| binance_eth | all | 0 | 623 | 21 | 602 | 11.0 | 47.6% | 76.2% | 55.0 | 1 | 0 |
| binance_eth | all | 1 | 71 | 43 | 28 | 59.2 | 34.9% | 62.8% | 296.0 | 1 | 2 |
| binance_eth | all | 2 | 51 | 51 | 0 | 4.8 | 60.8% | 98.0% | 24.0 | 0 | 0 |
| binance_eth | all | 3 | 11 | 10 | 1 | 2.1 | 80.0% | 90.0% | 10.5 | 0 | 0 |
| binance_eth | all | 4 | 4 | 3 | 1 | 10.6 | 33.3% | 66.7% | 53.0 | 0 | 0 |
| binance_eth | all | 5 | 1 | 1 | 0 | 19.6 | 0.0% | 100.0% | 97.0 | 0 | 0 |
| binance_eth | all | 6 | 5 | 3 | 2 | 61.8 | 0.0% | 100.0% | 308.0 | 0 | 0 |
| binance_eth | all | 7 | 5 | 3 | 2 | 15.4 | 33.3% | 100.0% | 77.0 | 0 | 0 |
| binance_eth | all | 8 | 2 | 2 | 0 | 4.8 | 100.0% | 100.0% | 24.0 | 0 | 0 |
| binance_eth | all | 9 | 2 | 2 | 0 | 0.9 | 100.0% | 100.0% | 4.5 | 0 | 0 |
| binance_eth | all | 10 | 2 | 2 | 0 | 3.7 | 100.0% | 100.0% | 18.5 | 0 | 0 |
| binance_eth | all | 11 | 2 | 2 | 0 | 3.7 | 100.0% | 100.0% | 18.5 | 0 | 0 |
| binance_eth | all | 12 | 1 | 1 | 0 | 0.8 | 100.0% | 100.0% | 4.0 | 0 | 0 |
| binance_tron | all | 0 | 3 | 3 | 0 | 24.9 | 33.3% | 100.0% | 516.5 | 0 | 0 |
| binance_tron | all | 1 | 2 | 2 | 0 | 466.2 | 0.0% | 100.0% | 9,319.0 | 0 | 0 |
| binance_tron | all | 2 | 222 | 222 | 0 | 5.8 | 61.3% | 98.6% | 116.5 | 0 | 0 |
| binance_tron | all | 3 | 703 | 703 | 0 | 1.8 | 87.1% | 99.3% | 36.0 | 0 | 0 |
| binance_tron | all | 4 | 1,005 | 1,005 | 0 | 1.6 | 93.2% | 99.6% | 34.0 | 0 | 1 |
| binance_tron | all | 5 | 600 | 600 | 0 | 1.4 | 92.5% | 99.7% | 27.0 | 0 | 7 |
| binance_tron | all | 6 | 372 | 368 | 4 | 1.3 | 87.0% | 98.4% | 24.0 | 0 | 15 |
| binance_btc | all | 0 | 25 | 6 | 19 | 0.0 | 100.0% | 100.0% | 0.0 | 0 | 0 |
| binance_btc | all | 2 | 2 | 2 | 0 | 0.0 | 100.0% | 100.0% | 0.0 | 0 | 0 |
| binance_btc | all | 3 | 2 | 2 | 0 | 0.0 | 100.0% | 100.0% | 0.0 | 0 | 0 |
| binance_btc | all | 4 | 1 | 1 | 0 | 0.0 | 100.0% | 100.0% | 0.0 | 0 | 0 |
| binance_eth_swaps | all | 0 | 72 | 72 | 0 | 20.3 | 34.7% | 95.8% | 101.5 | 0 | 0 |
| binance_eth_swaps | all | 1 | 48 | 20 | 28 | 6.8 | 60.0% | 100.0% | 34.0 | 0 | 1 |
| binance_eth_swaps | all | 2 | 13 | 4 | 9 | 1.1 | 75.0% | 100.0% | 5.5 | 0 | 2 |
| binance_btc_swaps | all | 0 | 46 | 46 | 0 | 86.7 | 2.2% | 78.3% | 7.0 | 0 | 0 |
| binance_btc_swaps | all | 1 | 28 | 28 | 0 | 20,769.9 | 7.1% | 28.6% | 1,984.0 | 0 | 0 |
| binance_btc_swaps | all | 2 | 42 | 36 | 6 | 121.0 | 11.1% | 86.1% | 12.0 | 0 | 0 |
| binance_btc_swaps | all | 3 | 50 | 50 | 0 | 79.0 | 30.0% | 100.0% | 11.0 | 0 | 0 |
| binance_btc_swaps | all | 4 | 41 | 41 | 0 | 39.5 | 36.6% | 100.0% | 4.0 | 0 | 0 |
| binance_btc_swaps | all | 5 | 36 | 36 | 0 | 47.1 | 41.7% | 100.0% | 3.5 | 0 | 0 |
| binance_btc_swaps | all | 6 | 28 | 28 | 0 | 48.9 | 32.1% | 100.0% | 7.0 | 0 | 0 |
| binance_btc_swaps | all | 7 | 15 | 15 | 0 | 131.0 | 6.7% | 100.0% | 14.0 | 0 | 0 |
| binance_btc_swaps | all | 8 | 6 | 6 | 0 | 96.1 | 0.0% | 100.0% | 12.0 | 0 | 0 |
| binance_btc_swaps | all | 9 | 3 | 3 | 0 | 556.2 | 0.0% | 100.0% | 49.0 | 0 | 0 |
| binance_btc_swaps | all | 10 | 3 | 3 | 0 | 132.7 | 33.3% | 100.0% | 17.0 | 0 | 0 |
| binance_btc_swaps | all | 11 | 4 | 4 | 0 | 429.2 | 0.0% | 100.0% | 48.0 | 0 | 0 |
| binance_btc_swaps | all | 12 | 2 | 2 | 0 | 99.8 | 0.0% | 100.0% | 10.0 | 0 | 0 |
| binance_btc_swaps | all | 14 | 1 | 1 | 0 | 0.0 | 100.0% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps | all | 15 | 1 | 1 | 0 | 24.9 | 0.0% | 100.0% | 1.0 | 0 | 0 |
| binance_btc_swaps | all | 16 | 1 | 1 | 0 | 0.0 | 100.0% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps | all | 17 | 1 | 1 | 0 | 0.0 | 100.0% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps | all | 18 | 1 | 1 | 0 | 0.0 | 100.0% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 0 | 46 | 46 | 0 | 8.9 | 52.2% | 100.0% | 1.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 1 | 3,553 | 3,526 | 27 | 59.6 | 3.6% | 100.0% | 6.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 2 | 900 | 891 | 9 | 45.2 | 25.4% | 100.0% | 5.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 3 | 484 | 480 | 4 | 0.0 | 66.5% | 99.6% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 4 | 489 | 485 | 4 | 0.0 | 77.9% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 5 | 478 | 437 | 41 | 0.0 | 76.7% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 6 | 350 | 297 | 53 | 0.0 | 77.4% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 7 | 223 | 189 | 34 | 0.0 | 76.2% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 8 | 142 | 126 | 16 | 0.0 | 71.4% | 99.2% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 9 | 97 | 92 | 5 | 0.0 | 66.3% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 10 | 72 | 65 | 7 | 0.0 | 53.8% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 11 | 42 | 36 | 6 | 5.4 | 55.6% | 100.0% | 1.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 12 | 21 | 21 | 0 | 0.0 | 66.7% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 13 | 18 | 18 | 0 | 13.3 | 50.0% | 100.0% | 2.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 14 | 14 | 14 | 0 | 0.0 | 78.6% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 15 | 11 | 11 | 0 | 0.0 | 81.8% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 16 | 12 | 9 | 3 | 0.0 | 77.8% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 17 | 5 | 5 | 0 | 26.5 | 40.0% | 100.0% | 1.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 18 | 4 | 4 | 0 | 127.5 | 0.0% | 100.0% | 13.5 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 19 | 3 | 3 | 0 | 103.0 | 33.3% | 100.0% | 12.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 20 | 3 | 3 | 0 | 0.0 | 66.7% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 21 | 3 | 3 | 0 | 0.0 | 66.7% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 22 | 2 | 2 | 0 | 112.6 | 0.0% | 100.0% | 13.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 23 | 2 | 2 | 0 | 106.3 | 50.0% | 100.0% | 11.5 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 24 | 3 | 3 | 0 | 0.0 | 66.7% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 25 | 3 | 3 | 0 | 12.3 | 0.0% | 100.0% | 1.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 26 | 2 | 2 | 0 | 132.8 | 0.0% | 100.0% | 16.5 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 27 | 2 | 2 | 0 | 102.9 | 50.0% | 100.0% | 11.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 28 | 2 | 2 | 0 | 0.0 | 100.0% | 100.0% | 0.0 | 0 | 0 |
| binance_btc_swaps_from_eth | all | 29 | 3 | 3 | 0 | 0.0 | 66.7% | 100.0% | 0.0 | 0 | 0 |
| bybit | all | 0 | 51 | 51 | 0 | 8,306.2 | 2.0% | 7.8% | 41,296.0 | 0 | 0 |
| bybit | all | 1 | 2,359 | 2,359 | 0 | 5.0 | 68.0% | 99.8% | 25.0 | 0 | 2 |
| bybit | all | 2 | 4,665 | 4,664 | 1 | 2.4 | 81.0% | 99.8% | 12.0 | 0 | 1 |

## b) Where activity stops by the end of the window

| network | hop | where | nodes | s_in_usd | kept_usd |
|---|---|---|---|---|---|
| binance_eth | all | exit: bridge | 3 | 507.1 m | 507.1 m |
| binance_eth | all | exit: burn | 1 | 38.7 m | 0.0 m |
| binance_eth | all | exit: busy | 4 | 293.3 m | 293.3 m |
| binance_eth | all | exit: contract | 10 | 92.9 m | 92.9 m |
| binance_eth | all | exit: dex | 134 | 408.0 m | 379.0 m |
| binance_eth | all | exit: exchange | 2 | 0.0 m | 0.0 m |
| binance_eth | all | exit: lending | 2 | 60.1 m | 60.1 m |
| binance_eth | all | exit: named | 2 | 0.0 m | 0.0 m |
| binance_eth | all | exit: token | 2 | 37.9 m | 37.9 m |
| binance_eth | all | followed wallet: paid nothing | 34 | 747.4 m | 747.4 m |
| binance_eth | all | followed wallet: paid nothing, FBI-listed | 602 | 151.2 m | 151.2 m |
| binance_eth | all | followed wallet: paid on | 144 | 9,000.9 m | 2,383.9 m |
| binance_eth | all | not followed: under USD 10,000 | 39 | 0.1 m | 0.1 m |
| binance_eth | all | start or funder | 267 | 0.1 m | 0.1 m |
| binance_tron | all | exit: bridge | 6 | 63.6 m | 63.6 m |
| binance_tron | all | exit: busy | 26 | 4.7 m | 4.7 m |
| binance_tron | all | exit: contract | 164 | 445.2 m | 398.8 m |
| binance_tron | all | exit: exchange | 1 | 0.0 m | 0.0 m |
| binance_tron | all | followed wallet: paid nothing | 4 | 0.3 m | 0.3 m |
| binance_tron | all | followed wallet: paid on | 2,903 | 2,382.1 m | 385.0 m |
| binance_tron | all | not followed: last hop | 630 | 142.2 m | 142.2 m |
| binance_tron | all | not followed: other | 25 | 1.0 m | 1.0 m |
| binance_tron | all | not followed: under USD 10,000 | 3,927 | 12.4 m | 12.4 m |
| binance_tron | all | start or funder | 2 | 0.0 m | 0.0 m |
| binance_btc | all | followed wallet: paid nothing, FBI-listed | 19 | 1,452.5 m | 1,452.5 m |
| binance_btc | all | followed wallet: paid on | 11 | 4,374.1 m | 0.0 m |
| binance_btc | all | start or funder | 12 | 0.0 m | 0.0 m |
| binance_eth_swaps | all | exit: bridge | 6 | 0.6 m | 0.3 m |
| binance_eth_swaps | all | exit: busy | 1 | 0.0 m | 0.0 m |
| binance_eth_swaps | all | exit: contract | 5 | 0.2 m | 0.2 m |
| binance_eth_swaps | all | exit: dex | 4 | 0.5 m | 0.5 m |
| binance_eth_swaps | all | exit: named | 1 | 0.0 m | 0.0 m |
| binance_eth_swaps | all | followed wallet: paid nothing | 37 | 7.0 m | 7.0 m |
| binance_eth_swaps | all | followed wallet: paid on | 96 | 20.8 m | 0.0 m |
| binance_eth_swaps | all | not followed: last hop | 8 | 1.3 m | 1.3 m |
| binance_eth_swaps | all | not followed: other | 79 | 13.8 m | 13.8 m |
| binance_eth_swaps | all | not followed: under USD 10,000 | 27 | 0.1 m | 0.1 m |
| binance_btc_swaps | all | exit: bridge | 6 | 0.0 m | 0.0 m |
| binance_btc_swaps | all | exit: coinjoin | 67 | 4.8 m | 4.8 m |
| binance_btc_swaps | all | followed wallet: paid nothing | 6 | 3.9 m | 3.9 m |
| binance_btc_swaps | all | followed wallet: paid on | 303 | 30.6 m | 0.1 m |
| binance_btc_swaps | all | not followed: other | 3 | 0.1 m | 0.1 m |
| binance_btc_swaps | all | not followed: under USD 10,000 | 102 | 0.5 m | 0.3 m |
| binance_btc_swaps_from_eth | all | exit: bridge | 17 | 0.5 m | 0.0 m |
| binance_btc_swaps_from_eth | all | exit: busy | 2 | 0.3 m | 0.3 m |
| binance_btc_swaps_from_eth | all | exit: coinjoin | 621 | 379.4 m | 379.4 m |
| binance_btc_swaps_from_eth | all | followed wallet: paid nothing | 209 | 21.3 m | 21.3 m |
| binance_btc_swaps_from_eth | all | followed wallet: paid on | 6,780 | 1,102.4 m | 0.3 m |
| binance_btc_swaps_from_eth | all | not followed: under USD 10,000 | 736 | 2.2 m | 0.6 m |
| bybit | all | exit: bot | 2 | 3.3 m | 3.3 m |
| bybit | all | exit: bridge | 38 | 846.8 m | 846.8 m |
| bybit | all | exit: burn | 1 | 39.4 m | 39.4 m |
| bybit | all | exit: contract | 34 | 36.7 m | 36.7 m |
| bybit | all | exit: dex | 33 | 323.4 m | 286.8 m |
| bybit | all | exit: exchange | 1 | 2.0 m | 2.0 m |
| bybit | all | exit: mixer | 1 | 0.0 m | 0.0 m |
| bybit | all | exit: named | 1 | 0.0 m | 0.0 m |
| bybit | all | exit: staking | 1 | 78.8 m | 0.0 m |
| bybit | all | exit: token | 1 | 0.2 m | 0.2 m |
| bybit | all | followed wallet: paid nothing | 1 | 0.6 m | 0.6 m |
| bybit | all | followed wallet: paid on | 7,074 | 4,385.4 m | 17.1 m |
| bybit | all | not followed: last hop | 2,323 | 352.5 m | 352.3 m |
| bybit | all | not followed: other | 14 | 3.9 m | 3.9 m |
| bybit | all | not followed: under USD 10,000 | 372 | 1.2 m | 1.2 m |
| bybit | all | start or funder | 12 | 0.0 m | 0.0 m |

## b) Do later transfers go to addresses first observed in the trace?

| network | by | value | n | to_new | share_new | new_exit | new_followed_wallet | new_wallet_not_followed |
|---|---|---|---|---|---|---|---|---|
| binance_eth | all | all | 12,776 | 338 | 2.6% | 140 | 157 | 39 |
| binance_eth | hop | 0 | 1,463 | 0 | 0.0% | 0 | 0 | 0 |
| binance_eth | hop | 1 | 840 | 166 | 19.8% | 80 | 69 | 16 |
| binance_eth | hop | 2 | 2,593 | 99 | 3.8% | 51 | 48 | 0 |
| binance_eth | hop | 3 | 7,673 | 23 | 0.3% | 3 | 13 | 7 |
| binance_eth | hop | 4 | 20 | 10 | 50.0% | 1 | 7 | 2 |
| binance_eth | hop | 5 | 3 | 2 | 66.7% | 0 | 1 | 1 |
| binance_eth | hop | 6 | 6 | 6 | 100.0% | 1 | 5 | 0 |
| binance_eth | hop | 7 | 25 | 14 | 56.0% | 0 | 5 | 9 |
| binance_eth | hop | 8 | 27 | 3 | 11.1% | 0 | 2 | 0 |
| binance_eth | hop | 9 | 14 | 2 | 14.3% | 0 | 2 | 0 |
| binance_eth | hop | 10 | 15 | 2 | 13.3% | 0 | 2 | 0 |
| binance_eth | hop | 11 | 14 | 3 | 21.4% | 0 | 2 | 1 |
| binance_eth | hop | 12 | 68 | 6 | 8.8% | 3 | 1 | 2 |
| binance_eth | hop | 13 | 15 | 2 | 13.3% | 1 | 0 | 1 |
| binance_eth | hours since the start | 0 to 6 | 1,551 | 98 | 6.3% | 80 | 16 | 1 |
| binance_eth | hours since the start | 6 to 24 | 1,287 | 39 | 3.0% | 38 | 1 | 0 |
| binance_eth | hours since the start | 24 to 72 | 600 | 39 | 6.5% | 11 | 13 | 15 |
| binance_eth | hours since the start | 72 to 168 | 23 | 4 | 17.4% | 3 | 1 | 0 |
| binance_eth | hours since the start | 168 to 336 | 11 | 4 | 36.4% | 1 | 2 | 1 |
| binance_eth | hours since the start | 336 to 720 | 9,304 | 154 | 1.7% | 7 | 124 | 22 |
| binance_tron | all | all | 27,412 | 7,681 | 28.0% | 195 | 2,904 | 4,582 |
| binance_tron | hop | 0 | 21 | 0 | 0.0% | 0 | 0 | 0 |
| binance_tron | hop | 1 | 27 | 6 | 22.2% | 4 | 2 | 0 |
| binance_tron | hop | 2 | 1,118 | 182 | 16.3% | 0 | 179 | 3 |
| binance_tron | hop | 3 | 3,433 | 1,303 | 38.0% | 39 | 643 | 621 |
| binance_tron | hop | 4 | 6,512 | 2,480 | 38.1% | 110 | 1,021 | 1,349 |
| binance_tron | hop | 5 | 4,694 | 835 | 17.8% | 10 | 629 | 196 |
| binance_tron | hop | 6 | 3,420 | 633 | 18.5% | 19 | 418 | 196 |
| binance_tron | hop | 7 | 8,187 | 2,242 | 27.4% | 13 | 12 | 2,217 |
| binance_tron | hours since the start | 0 to 6 | 48 | 6 | 12.5% | 4 | 2 | 0 |
| binance_tron | hours since the start | 6 to 24 | 5,533 | 1,339 | 24.2% | 62 | 699 | 578 |
| binance_tron | hours since the start | 24 to 72 | 12,953 | 4,105 | 31.7% | 100 | 2,083 | 1,922 |
| binance_tron | hours since the start | 72 to 168 | 357 | 87 | 24.4% | 1 | 41 | 45 |
| binance_tron | hours since the start | 168 to 336 | 1,032 | 272 | 26.4% | 14 | 13 | 245 |
| binance_tron | hours since the start | 336 to 720 | 7,489 | 1,872 | 25.0% | 14 | 66 | 1,792 |
| binance_btc | all | all | 62 | 4 | 6.5% | 0 | 4 | 0 |
| binance_btc | hop | 0 | 22 | 0 | 0.0% | 0 | 0 | 0 |
| binance_btc | hop | 1 | 11 | 0 | 0.0% | 0 | 0 | 0 |
| binance_btc | hop | 2 | 12 | 2 | 16.7% | 0 | 2 | 0 |
| binance_btc | hop | 3 | 8 | 2 | 25.0% | 0 | 2 | 0 |
| binance_btc | hop | 4 | 4 | 0 | 0.0% | 0 | 0 | 0 |
| binance_btc | hop | 5 | 2 | 0 | 0.0% | 0 | 0 | 0 |
| binance_btc | hop | 6 | 1 | 0 | 0.0% | 0 | 0 | 0 |
| binance_btc | hop | 7 | 2 | 0 | 0.0% | 0 | 0 | 0 |
| binance_btc | hours since the start | 0 to 6 | 60 | 4 | 6.7% | 0 | 4 | 0 |
| binance_btc | hours since the start | 72 to 168 | 1 | 0 | 0.0% | 0 | 0 | 0 |
| binance_btc | hours since the start | 168 to 336 | 1 | 0 | 0.0% | 0 | 0 | 0 |
| binance_eth_swaps | all | all | 1,287 | 99 | 7.7% | 16 | 61 | 22 |
| binance_eth_swaps | hop | 0 | 799 | 0 | 0.0% | 0 | 0 | 0 |
| binance_eth_swaps | hop | 1 | 338 | 64 | 18.9% | 8 | 46 | 10 |
| binance_eth_swaps | hop | 2 | 135 | 32 | 23.7% | 7 | 15 | 10 |
| binance_eth_swaps | hop | 3 | 15 | 3 | 20.0% | 1 | 0 | 2 |
| binance_eth_swaps | hours since the start | 6 to 24 | 170 | 22 | 12.9% | 2 | 18 | 2 |
| binance_eth_swaps | hours since the start | 24 to 72 | 1,028 | 54 | 5.3% | 6 | 38 | 10 |
| binance_eth_swaps | hours since the start | 72 to 168 | 65 | 14 | 21.5% | 7 | 3 | 4 |
| binance_eth_swaps | hours since the start | 168 to 336 | 12 | 2 | 16.7% | 0 | 0 | 2 |
| binance_eth_swaps | hours since the start | 336 to 720 | 12 | 7 | 58.3% | 1 | 2 | 4 |
| binance_btc_swaps | all | all | 745 | 428 | 57.4% | 67 | 260 | 101 |
| binance_btc_swaps | hop | 0 | 150 | 0 | 0.0% | 0 | 0 | 0 |
| binance_btc_swaps | hop | 1 | 87 | 36 | 41.4% | 8 | 26 | 2 |
| binance_btc_swaps | hop | 2 | 62 | 54 | 87.1% | 3 | 41 | 10 |
| binance_btc_swaps | hop | 3 | 80 | 61 | 76.2% | 2 | 49 | 10 |
| binance_btc_swaps | hop | 4 | 104 | 70 | 67.3% | 18 | 41 | 11 |
| binance_btc_swaps | hop | 5 | 81 | 58 | 71.6% | 11 | 36 | 11 |
| binance_btc_swaps | hop | 6 | 57 | 44 | 77.2% | 6 | 28 | 10 |
| binance_btc_swaps | hop | 7 | 46 | 35 | 76.1% | 8 | 16 | 11 |
| binance_btc_swaps | hop | 8 | 25 | 20 | 80.0% | 6 | 6 | 8 |
| binance_btc_swaps | hop | 9 | 6 | 6 | 100.0% | 0 | 3 | 3 |
| binance_btc_swaps | hop | 10 | 7 | 7 | 100.0% | 2 | 3 | 2 |
| binance_btc_swaps | hop | 11 | 5 | 4 | 80.0% | 0 | 3 | 1 |
| binance_btc_swaps | hop | 12 | 5 | 5 | 100.0% | 1 | 3 | 1 |
| binance_btc_swaps | hop | 13 | 6 | 5 | 83.3% | 2 | 0 | 3 |
| binance_btc_swaps | hop | 14 | 4 | 3 | 75.0% | 0 | 1 | 2 |
| binance_btc_swaps | hop | 15 | 3 | 3 | 100.0% | 0 | 1 | 2 |
| binance_btc_swaps | hop | 16 | 3 | 3 | 100.0% | 0 | 1 | 2 |
| binance_btc_swaps | hop | 17 | 3 | 3 | 100.0% | 0 | 1 | 2 |
| binance_btc_swaps | hop | 18 | 3 | 3 | 100.0% | 0 | 1 | 2 |
| binance_btc_swaps | hop | 19 | 3 | 3 | 100.0% | 0 | 0 | 3 |
| binance_btc_swaps | hop | 20 | 1 | 1 | 100.0% | 0 | 0 | 1 |
| binance_btc_swaps | hop | 21 | 1 | 1 | 100.0% | 0 | 0 | 1 |
| binance_btc_swaps | hop | 22 | 1 | 1 | 100.0% | 0 | 0 | 1 |
| binance_btc_swaps | hop | 23 | 1 | 1 | 100.0% | 0 | 0 | 1 |
| binance_btc_swaps | hop | 24 | 1 | 1 | 100.0% | 0 | 0 | 1 |
| binance_btc_swaps | hours since the start | 6 to 24 | 16 | 1 | 6.2% | 0 | 1 | 0 |
| binance_btc_swaps | hours since the start | 24 to 72 | 89 | 6 | 6.7% | 0 | 6 | 0 |
| binance_btc_swaps | hours since the start | 72 to 168 | 131 | 32 | 24.4% | 6 | 24 | 2 |
| binance_btc_swaps | hours since the start | 168 to 336 | 22 | 13 | 59.1% | 4 | 7 | 2 |
| binance_btc_swaps | hours since the start | 336 to 720 | 487 | 376 | 77.2% | 57 | 222 | 97 |
| binance_btc_swaps_from_eth | all | all | 20,572 | 7,837 | 38.1% | 623 | 6,630 | 584 |
| binance_btc_swaps_from_eth | hop | 0 | 7,026 | 0 | 0.0% | 0 | 0 | 0 |
| binance_btc_swaps_from_eth | hop | 1 | 3,576 | 3,560 | 99.6% | 0 | 3,550 | 10 |
| binance_btc_swaps_from_eth | hop | 2 | 4,769 | 1,500 | 31.5% | 562 | 899 | 39 |
| binance_btc_swaps_from_eth | hop | 3 | 1,002 | 628 | 62.7% | 26 | 470 | 132 |
| binance_btc_swaps_from_eth | hop | 4 | 1,182 | 622 | 52.6% | 9 | 460 | 153 |
| binance_btc_swaps_from_eth | hop | 5 | 1,094 | 535 | 48.9% | 13 | 409 | 113 |
| binance_btc_swaps_from_eth | hop | 6 | 692 | 345 | 49.9% | 3 | 281 | 61 |
| binance_btc_swaps_from_eth | hop | 7 | 382 | 189 | 49.5% | 2 | 169 | 18 |
| binance_btc_swaps_from_eth | hop | 8 | 255 | 141 | 55.3% | 0 | 122 | 19 |
| binance_btc_swaps_from_eth | hop | 9 | 192 | 91 | 47.4% | 1 | 76 | 14 |
| binance_btc_swaps_from_eth | hop | 10 | 134 | 67 | 50.0% | 4 | 55 | 8 |
| binance_btc_swaps_from_eth | hop | 11 | 63 | 39 | 61.9% | 0 | 34 | 5 |
| binance_btc_swaps_from_eth | hop | 12 | 26 | 19 | 73.1% | 0 | 19 | 0 |
| binance_btc_swaps_from_eth | hop | 13 | 31 | 20 | 64.5% | 1 | 17 | 2 |
| binance_btc_swaps_from_eth | hop | 14 | 41 | 17 | 41.5% | 1 | 14 | 2 |
| binance_btc_swaps_from_eth | hop | 15 | 32 | 15 | 46.9% | 1 | 11 | 3 |
| binance_btc_swaps_from_eth | hop | 16 | 19 | 9 | 47.4% | 0 | 9 | 0 |
| binance_btc_swaps_from_eth | hop | 17 | 7 | 7 | 100.0% | 0 | 5 | 2 |
| binance_btc_swaps_from_eth | hop | 18 | 7 | 4 | 57.1% | 0 | 4 | 0 |
| binance_btc_swaps_from_eth | hop | 19 | 4 | 3 | 75.0% | 0 | 3 | 0 |
| binance_btc_swaps_from_eth | hop | 20 | 3 | 3 | 100.0% | 0 | 3 | 0 |
| binance_btc_swaps_from_eth | hop | 21 | 7 | 4 | 57.1% | 0 | 3 | 1 |
| binance_btc_swaps_from_eth | hop | 22 | 4 | 2 | 50.0% | 0 | 2 | 0 |
| binance_btc_swaps_from_eth | hop | 23 | 2 | 2 | 100.0% | 0 | 2 | 0 |
| binance_btc_swaps_from_eth | hop | 24 | 3 | 3 | 100.0% | 0 | 3 | 0 |
| binance_btc_swaps_from_eth | hop | 25 | 5 | 5 | 100.0% | 0 | 3 | 2 |
| binance_btc_swaps_from_eth | hop | 26 | 5 | 2 | 40.0% | 0 | 2 | 0 |
| binance_btc_swaps_from_eth | hop | 27 | 2 | 2 | 100.0% | 0 | 2 | 0 |
| binance_btc_swaps_from_eth | hop | 28 | 2 | 2 | 100.0% | 0 | 2 | 0 |
| binance_btc_swaps_from_eth | hop | 29 | 5 | 1 | 20.0% | 0 | 1 | 0 |
| binance_btc_swaps_from_eth | hours since the start | 336 to 720 | 20,572 | 7,837 | 38.1% | 623 | 6,630 | 584 |
| bybit | all | all | 24,997 | 9,840 | 39.4% | 108 | 7,023 | 2,709 |
| bybit | hop | 0 | 120 | 0 | 0.0% | 0 | 0 | 0 |
| bybit | hop | 1 | 4,414 | 2,236 | 50.7% | 4 | 2,230 | 2 |
| bybit | hop | 2 | 8,114 | 4,790 | 59.0% | 35 | 4,653 | 102 |
| bybit | hop | 3 | 12,349 | 2,814 | 22.8% | 69 | 140 | 2,605 |
| bybit | hours since the start | 0 to 6 | 137 | 4 | 2.9% | 3 | 1 | 0 |
| bybit | hours since the start | 6 to 24 | 96 | 84 | 87.5% | 1 | 53 | 30 |
| bybit | hours since the start | 24 to 72 | 5,061 | 2,227 | 44.0% | 47 | 1,535 | 645 |
| bybit | hours since the start | 72 to 168 | 13,053 | 5,064 | 38.8% | 32 | 3,610 | 1,422 |
| bybit | hours since the start | 168 to 336 | 6,593 | 2,433 | 36.9% | 21 | 1,823 | 589 |
| bybit | hours since the start | 336 to 720 | 57 | 28 | 49.1% | 4 | 1 | 23 |

## c) binance_joined and bybit against G_rnd, at the same depth k

| k | nodes | measure | N_binance | L_binance | observed_binance | G_rnd_binance | verdict_binance | N_bybit | L_bybit | observed_bybit | G_rnd_bybit | verdict_bybit | same_side |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | whole | R | 6,320 | 5,937 | 0.004 | 0.000 | above all | 2,434 | 3,060 | 0.001 | 0.002 | inside | no |
| 1 | whole | r | 6,320 | 5,937 | -0.218 | -0.050 | below all | 2,434 | 3,060 | -0.091 | -0.019 | below all | yes |
| 1 | whole | pairs | 6,320 | 5,937 | 34.000 | 8.420 | above all | 2,434 | 3,060 | 220.0 | 198.6 | inside | no |
| 1 | whole | pair_share | 6,320 | 5,937 | 0.007 | 0.002 | above all | 2,434 | 3,060 | 0.036 | 0.031 | inside | no |
| 1 | followed | R | 814 | 196 | 0.041 | 0.034 | inside | 51 | 55 | 0.000 | 0.019 | inside | both inside |
| 1 | followed | r | 814 | 196 | -0.305 | -0.160 | below all | 51 | 55 | 0.069 | -0.057 | inside | no |
| 1 | followed | pairs | 814 | 196 | 3.000 | 8.740 | inside | 51 | 55 | 0.000 | 0.270 | inside | both inside |
| 1 | followed | pair_share | 814 | 196 | 0.005 | 0.014 | inside | 51 | 55 | 0.000 | 0.005 | inside | both inside |
| 2 | whole | R | 7,860 | 10,274 | 0.004 | 0.000 | above all | 7,288 | 9,268 | 0.003 | 0.001 | above all | yes |
| 2 | whole | r | 7,860 | 10,274 | -0.387 | -0.057 | below all | 7,288 | 9,268 | -0.126 | -0.048 | below all | yes |
| 2 | whole | pairs | 7,860 | 10,274 | 886.0 | 90.650 | above all | 7,288 | 9,268 | 1,245.0 | 308.2 | above all | yes |
| 2 | whole | pair_share | 7,860 | 10,274 | 0.100 | 0.009 | above all | 7,288 | 9,268 | 0.049 | 0.011 | above all | yes |
| 2 | followed | R | 4,507 | 4,008 | 0.006 | 0.000 | above all | 2,410 | 3,315 | 0.007 | 0.001 | above all | yes |
| 2 | followed | r | 4,507 | 4,008 | -0.225 | -0.059 | below all | 2,410 | 3,315 | -0.144 | -0.040 | below all | yes |
| 2 | followed | pairs | 4,507 | 4,008 | 11.000 | 3.600 | inside | 2,410 | 3,315 | 492.0 | 233.2 | above all | no |
| 2 | followed | pair_share | 4,507 | 4,008 | 0.009 | 0.003 | inside | 2,410 | 3,315 | 0.079 | 0.034 | above all | no |
| 3 | whole | R | 9,847 | 13,457 | 0.004 | 0.000 | above all | 9,909 | 19,024 | 0.014 | 0.000 | above all | yes |
| 3 | whole | r | 9,847 | 13,457 | -0.347 | -0.051 | below all | 9,909 | 19,024 | -0.249 | -0.215 | below all | yes |
| 3 | whole | pairs | 9,847 | 13,457 | 1,087.0 | 241.1 | above all | 9,909 | 19,024 | 2,506.0 | 1,211.2 | above all | yes |
| 3 | whole | pair_share | 9,847 | 13,457 | 0.059 | 0.012 | above all | 9,909 | 19,024 | 0.068 | 0.030 | above all | yes |
| 3 | followed | R | 5,737 | 5,551 | 0.006 | 0.000 | above all | 7,075 | 8,958 | 0.030 | 0.001 | above all | yes |
| 3 | followed | r | 5,737 | 5,551 | -0.241 | -0.048 | below all | 7,075 | 8,958 | -0.022 | -0.019 | inside | no |
| 3 | followed | pairs | 5,737 | 5,551 | 99.000 | 54.370 | above all | 7,075 | 8,958 | 858.0 | 179.7 | above all | yes |
| 3 | followed | pair_share | 5,737 | 5,551 | 0.012 | 0.006 | above all | 7,075 | 8,958 | 0.036 | 0.007 | above all | yes |

## c) binance_tron and bybit against G_rnd, at the same depth k

| k | nodes | measure | N_binance | L_binance | observed_binance | G_rnd_binance | verdict_binance | N_bybit | L_bybit | observed_bybit | G_rnd_bybit | verdict_bybit | same_side |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | whole | R | 13 | 13 | 0.000 | 0.171 | inside | 2,434 | 3,060 | 0.001 | 0.002 | inside | both inside |
| 1 | whole | r | 13 | 13 | -0.646 | -0.668 | inside | 2,434 | 3,060 | -0.091 | -0.019 | below all | no |
| 1 | whole | pairs | 13 | 13 | 0.000 | 0.030 | inside | 2,434 | 3,060 | 220.0 | 198.6 | inside | both inside |
| 1 | whole | pair_share | 13 | 13 | 0.000 | 0.001 | inside | 2,434 | 3,060 | 0.036 | 0.031 | inside | both inside |
| 2 | whole | R | 238 | 238 | 0.000 | 0.011 | inside | 7,288 | 9,268 | 0.003 | 0.001 | above all | no |
| 2 | whole | r | 238 | 238 | -0.526 | -0.362 | below all | 7,288 | 9,268 | -0.126 | -0.048 | below all | yes |
| 2 | whole | pairs | 238 | 238 | 0.000 | 0.590 | inside | 7,288 | 9,268 | 1,245.0 | 308.2 | above all | no |
| 2 | whole | pair_share | 238 | 238 | 0.000 | 0.002 | inside | 7,288 | 9,268 | 0.049 | 0.011 | above all | no |
| 2 | followed | R | 5 | 5 | 0.000 | 0.068 | inside | 2,410 | 3,315 | 0.007 | 0.001 | above all | no |
| 2 | followed | r | 5 | 5 | -0.612 | -0.133 | inside | 2,410 | 3,315 | -0.144 | -0.040 | below all | no |
| 2 | followed | pairs | 5 | 5 | 0.000 | 0.190 | inside | 2,410 | 3,315 | 492.0 | 233.2 | above all | no |
| 2 | followed | pair_share | 5 | 5 | 0.000 | 0.095 | inside | 2,410 | 3,315 | 0.079 | 0.034 | above all | no |
| 3 | whole | R | 1,620 | 1,919 | 0.002 | 0.002 | inside | 9,909 | 19,024 | 0.014 | 0.000 | above all | no |
| 3 | whole | r | 1,620 | 1,919 | -0.332 | -0.234 | below all | 9,909 | 19,024 | -0.249 | -0.215 | below all | yes |
| 3 | whole | pairs | 1,620 | 1,919 | 60.000 | 79.050 | inside | 9,909 | 19,024 | 2,506.0 | 1,211.2 | above all | no |
| 3 | whole | pair_share | 1,620 | 1,919 | 0.017 | 0.021 | inside | 9,909 | 19,024 | 0.068 | 0.030 | above all | no |
| 3 | followed | R | 227 | 284 | 0.014 | 0.041 | below all | 7,075 | 8,958 | 0.030 | 0.001 | above all | no |
| 3 | followed | r | 227 | 284 | -0.598 | -0.595 | inside | 7,075 | 8,958 | -0.022 | -0.019 | inside | both inside |
| 3 | followed | pairs | 227 | 284 | 8.000 | 9.280 | inside | 7,075 | 8,958 | 858.0 | 179.7 | above all | no |
| 3 | followed | pair_share | 227 | 284 | 0.006 | 0.007 | inside | 7,075 | 8,958 | 0.036 | 0.007 | above all | no |

## c) binance_eth and bybit against G_rnd, at the same depth k

| k | nodes | measure | N_binance | L_binance | observed_binance | G_rnd_binance | verdict_binance | N_bybit | L_bybit | observed_bybit | G_rnd_bybit | verdict_bybit | same_side |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | whole | R | 1,082 | 917 | 0.022 | 0.004 | above all | 2,434 | 3,060 | 0.001 | 0.002 | inside | no |
| 1 | whole | r | 1,082 | 917 | -0.143 | -0.090 | below all | 2,434 | 3,060 | -0.091 | -0.019 | below all | yes |
| 1 | whole | pairs | 1,082 | 917 | 27.000 | 6.580 | above all | 2,434 | 3,060 | 220.0 | 198.6 | inside | no |
| 1 | whole | pair_share | 1,082 | 917 | 0.008 | 0.002 | above all | 2,434 | 3,060 | 0.036 | 0.031 | inside | no |
| 1 | followed | R | 623 | 25 | 0.240 | 0.121 | inside | 51 | 55 | 0.000 | 0.019 | inside | both inside |
| 1 | followed | r | 623 | 25 | 0.004 | -0.150 | inside | 51 | 55 | 0.069 | -0.057 | inside | both inside |
| 1 | followed | pairs | 623 | 25 | 0.000 | 0.780 | inside | 51 | 55 | 0.000 | 0.270 | inside | both inside |
| 1 | followed | pair_share | 623 | 25 | 0.000 | 0.021 | inside | 51 | 55 | 0.000 | 0.005 | inside | both inside |
| 2 | whole | R | 1,178 | 1,167 | 0.027 | 0.005 | above all | 7,288 | 9,268 | 0.003 | 0.001 | above all | yes |
| 2 | whole | r | 1,178 | 1,167 | -0.153 | -0.082 | below all | 7,288 | 9,268 | -0.126 | -0.048 | below all | yes |
| 2 | whole | pairs | 1,178 | 1,167 | 91.000 | 25.030 | above all | 7,288 | 9,268 | 1,245.0 | 308.2 | above all | yes |
| 2 | whole | pair_share | 1,178 | 1,167 | 0.020 | 0.005 | above all | 7,288 | 9,268 | 0.049 | 0.011 | above all | yes |
| 2 | followed | R | 694 | 142 | 0.127 | 0.054 | above all | 2,410 | 3,315 | 0.007 | 0.001 | above all | yes |
| 2 | followed | r | 694 | 142 | -0.471 | -0.224 | below all | 2,410 | 3,315 | -0.144 | -0.040 | below all | yes |
| 2 | followed | pairs | 694 | 142 | 6.000 | 16.910 | below all | 2,410 | 3,315 | 492.0 | 233.2 | above all | no |
| 2 | followed | pair_share | 694 | 142 | 0.015 | 0.042 | below all | 2,410 | 3,315 | 0.079 | 0.034 | above all | no |
| 3 | whole | R | 1,199 | 1,244 | 0.027 | 0.006 | above all | 9,909 | 19,024 | 0.014 | 0.000 | above all | yes |
| 3 | whole | r | 1,199 | 1,244 | -0.180 | -0.094 | below all | 9,909 | 19,024 | -0.249 | -0.215 | below all | yes |
| 3 | whole | pairs | 1,199 | 1,244 | 111.0 | 39.610 | above all | 9,909 | 19,024 | 2,506.0 | 1,211.2 | above all | yes |
| 3 | whole | pair_share | 1,199 | 1,244 | 0.024 | 0.008 | above all | 9,909 | 19,024 | 0.068 | 0.030 | above all | yes |
| 3 | followed | R | 745 | 297 | 0.067 | 0.018 | above all | 7,075 | 8,958 | 0.030 | 0.001 | above all | yes |
| 3 | followed | r | 745 | 297 | -0.278 | -0.110 | below all | 7,075 | 8,958 | -0.022 | -0.019 | inside | no |
| 3 | followed | pairs | 745 | 297 | 60.000 | 47.360 | inside | 7,075 | 8,958 | 858.0 | 179.7 | above all | no |
| 3 | followed | pair_share | 745 | 297 | 0.109 | 0.078 | inside | 7,075 | 8,958 | 0.036 | 0.007 | above all | no |

## c) Every network by depth k (G_rnd)

| network | k | nodes | N | L | measure | observed | mean | verdict | deviation |
|---|---|---|---|---|---|---|---|---|---|
| binance_joined | 1 | whole | 6,320 | 5,937 | R | 0.004 | 0.000 | above all | 0.004 |
| binance_joined | 1 | whole | 6,320 | 5,937 | r | -0.218 | -0.050 | below all | -0.168 |
| binance_joined | 1 | whole | 6,320 | 5,937 | pairs | 34.000 | 8.420 | above all | 25.580 |
| binance_joined | 1 | followed | 814 | 196 | R | 0.041 | 0.034 | inside | 0.007 |
| binance_joined | 1 | followed | 814 | 196 | r | -0.305 | -0.160 | below all | -0.145 |
| binance_joined | 1 | followed | 814 | 196 | pairs | 3.000 | 8.740 | inside | -5.740 |
| binance_joined | 2 | whole | 7,860 | 10,274 | R | 0.004 | 0.000 | above all | 0.004 |
| binance_joined | 2 | whole | 7,860 | 10,274 | r | -0.387 | -0.057 | below all | -0.329 |
| binance_joined | 2 | whole | 7,860 | 10,274 | pairs | 886.0 | 90.650 | above all | 795.4 |
| binance_joined | 2 | followed | 4,507 | 4,008 | R | 0.006 | 0.000 | above all | 0.006 |
| binance_joined | 2 | followed | 4,507 | 4,008 | r | -0.225 | -0.059 | below all | -0.166 |
| binance_joined | 2 | followed | 4,507 | 4,008 | pairs | 11.000 | 3.600 | inside | 7.400 |
| binance_joined | 3 | whole | 9,847 | 13,457 | R | 0.004 | 0.000 | above all | 0.003 |
| binance_joined | 3 | whole | 9,847 | 13,457 | r | -0.347 | -0.051 | below all | -0.296 |
| binance_joined | 3 | whole | 9,847 | 13,457 | pairs | 1,087.0 | 241.1 | above all | 845.9 |
| binance_joined | 3 | followed | 5,737 | 5,551 | R | 0.006 | 0.000 | above all | 0.006 |
| binance_joined | 3 | followed | 5,737 | 5,551 | r | -0.241 | -0.048 | below all | -0.193 |
| binance_joined | 3 | followed | 5,737 | 5,551 | pairs | 99.000 | 54.370 | above all | 44.630 |
| binance_joined | 4 | whole | 12,885 | 18,275 | R | 0.018 | 0.000 | above all | 0.018 |
| binance_joined | 4 | whole | 12,885 | 18,275 | r | -0.187 | -0.076 | below all | -0.111 |
| binance_joined | 4 | whole | 12,885 | 18,275 | pairs | 1,482.0 | 599.4 | above all | 882.6 |
| binance_joined | 4 | followed | 6,988 | 7,359 | R | 0.043 | 0.001 | above all | 0.042 |
| binance_joined | 4 | followed | 6,988 | 7,359 | r | -0.176 | -0.064 | below all | -0.112 |
| binance_joined | 4 | followed | 6,988 | 7,359 | pairs | 189.0 | 131.4 | inside | 57.590 |
| binance_joined | 5 | whole | 14,180 | 22,615 | R | 0.023 | 0.000 | above all | 0.023 |
| binance_joined | 5 | whole | 14,180 | 22,615 | r | -0.173 | -0.096 | below all | -0.076 |
| binance_joined | 5 | whole | 14,180 | 22,615 | pairs | 3,636.0 | 915.6 | above all | 2,720.4 |
| binance_joined | 5 | followed | 8,528 | 10,308 | R | 0.049 | 0.001 | above all | 0.048 |
| binance_joined | 5 | followed | 8,528 | 10,308 | r | -0.188 | -0.064 | below all | -0.124 |
| binance_joined | 5 | followed | 8,528 | 10,308 | pairs | 1,497.0 | 340.4 | above all | 1,156.6 |
| binance_joined | 6 | whole | 15,141 | 25,320 | R | 0.025 | 0.000 | above all | 0.024 |
| binance_joined | 6 | whole | 15,141 | 25,320 | r | -0.169 | -0.106 | below all | -0.062 |
| binance_joined | 6 | whole | 15,141 | 25,320 | pairs | 5,803.0 | 1,151.0 | above all | 4,651.9 |
| binance_joined | 6 | followed | 9,643 | 12,489 | R | 0.049 | 0.001 | above all | 0.048 |
| binance_joined | 6 | followed | 9,643 | 12,489 | r | -0.185 | -0.060 | below all | -0.125 |
| binance_joined | 6 | followed | 9,643 | 12,489 | pairs | 3,962.0 | 584.6 | above all | 3,377.4 |
| binance_joined | 7 | whole | 17,540 | 28,701 | R | 0.023 | 0.000 | above all | 0.023 |
| binance_joined | 7 | whole | 17,540 | 28,701 | r | -0.153 | -0.103 | below all | -0.050 |
| binance_joined | 7 | whole | 17,540 | 28,701 | pairs | 6,422.0 | 1,282.2 | above all | 5,139.8 |
| binance_joined | 7 | followed | 10,398 | 13,490 | R | 0.048 | 0.001 | above all | 0.047 |
| binance_joined | 7 | followed | 10,398 | 13,490 | r | -0.167 | -0.054 | below all | -0.113 |
| binance_joined | 7 | followed | 10,398 | 13,490 | pairs | 4,091.0 | 516.8 | above all | 3,574.2 |
| binance_joined | 8 | whole | 17,672 | 29,022 | R | 0.023 | 0.000 | above all | 0.022 |
| binance_joined | 8 | whole | 17,672 | 29,022 | r | -0.151 | -0.102 | below all | -0.049 |
| binance_joined | 8 | whole | 17,672 | 29,022 | pairs | 6,502.0 | 1,276.2 | above all | 5,225.8 |
| binance_joined | 8 | followed | 10,641 | 13,828 | R | 0.047 | 0.001 | above all | 0.046 |
| binance_joined | 8 | followed | 10,641 | 13,828 | r | -0.162 | -0.052 | below all | -0.110 |
| binance_joined | 8 | followed | 10,641 | 13,828 | pairs | 4,133.0 | 494.7 | above all | 3,638.3 |
| binance_joined | 9 | whole | 17,745 | 29,222 | R | 0.023 | 0.000 | above all | 0.022 |
| binance_joined | 9 | whole | 17,745 | 29,222 | r | -0.150 | -0.101 | below all | -0.049 |
| binance_joined | 9 | whole | 17,745 | 29,222 | pairs | 6,557.0 | 1,264.9 | above all | 5,292.1 |
| binance_joined | 9 | followed | 10,791 | 14,042 | R | 0.046 | 0.001 | above all | 0.045 |
| binance_joined | 9 | followed | 10,791 | 14,042 | r | -0.159 | -0.051 | below all | -0.109 |
| binance_joined | 9 | followed | 10,791 | 14,042 | pairs | 4,168.0 | 480.9 | above all | 3,687.1 |
| binance_joined | 10 | whole | 17,799 | 29,363 | R | 0.023 | 0.000 | above all | 0.022 |
| binance_joined | 10 | whole | 17,799 | 29,363 | r | -0.149 | -0.100 | below all | -0.049 |
| binance_joined | 10 | whole | 17,799 | 29,363 | pairs | 6,585.0 | 1,271.7 | above all | 5,313.4 |
| binance_joined | 10 | followed | 10,893 | 14,191 | R | 0.046 | 0.001 | above all | 0.045 |
| binance_joined | 10 | followed | 10,893 | 14,191 | r | -0.158 | -0.051 | below all | -0.107 |
| binance_joined | 10 | followed | 10,893 | 14,191 | pairs | 4,192.0 | 464.6 | above all | 3,727.4 |
| binance_joined | 11 | whole | 17,855 | 29,475 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 11 | whole | 17,855 | 29,475 | r | -0.149 | -0.100 | below all | -0.049 |
| binance_joined | 11 | whole | 17,855 | 29,475 | pairs | 6,614.0 | 1,249.1 | above all | 5,364.9 |
| binance_joined | 11 | followed | 10,970 | 14,299 | R | 0.045 | 0.001 | above all | 0.045 |
| binance_joined | 11 | followed | 10,970 | 14,299 | r | -0.156 | -0.049 | below all | -0.107 |
| binance_joined | 11 | followed | 10,970 | 14,299 | pairs | 4,208.0 | 464.2 | above all | 3,743.8 |
| binance_joined | 12 | whole | 17,881 | 29,543 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 12 | whole | 17,881 | 29,543 | r | -0.149 | -0.100 | below all | -0.049 |
| binance_joined | 12 | whole | 17,881 | 29,543 | pairs | 6,623.0 | 1,242.2 | above all | 5,380.8 |
| binance_joined | 12 | followed | 11,018 | 14,369 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 12 | followed | 11,018 | 14,369 | r | -0.156 | -0.048 | below all | -0.107 |
| binance_joined | 12 | followed | 11,018 | 14,369 | pairs | 4,216.0 | 467.8 | above all | 3,748.2 |
| binance_joined | 13 | whole | 17,905 | 29,585 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 13 | whole | 17,905 | 29,585 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 13 | whole | 17,905 | 29,585 | pairs | 6,628.0 | 1,243.9 | above all | 5,384.1 |
| binance_joined | 13 | followed | 11,042 | 14,399 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 13 | followed | 11,042 | 14,399 | r | -0.155 | -0.049 | below all | -0.106 |
| binance_joined | 13 | followed | 11,042 | 14,399 | pairs | 4,217.0 | 466.7 | above all | 3,750.3 |
| binance_joined | 14 | whole | 17,914 | 29,611 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 14 | whole | 17,914 | 29,611 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 14 | whole | 17,914 | 29,611 | pairs | 6,630.0 | 1,257.1 | above all | 5,372.9 |
| binance_joined | 14 | followed | 11,060 | 14,426 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 14 | followed | 11,060 | 14,426 | r | -0.155 | -0.049 | below all | -0.106 |
| binance_joined | 14 | followed | 11,060 | 14,426 | pairs | 4,218.0 | 455.1 | above all | 3,762.9 |
| binance_joined | 15 | whole | 17,925 | 29,639 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 15 | whole | 17,925 | 29,639 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 15 | whole | 17,925 | 29,639 | pairs | 6,640.0 | 1,246.5 | above all | 5,393.5 |
| binance_joined | 15 | followed | 11,075 | 14,445 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 15 | followed | 11,075 | 14,445 | r | -0.155 | -0.049 | below all | -0.106 |
| binance_joined | 15 | followed | 11,075 | 14,445 | pairs | 4,220.0 | 463.4 | above all | 3,756.6 |
| binance_joined | 16 | whole | 17,934 | 29,657 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 16 | whole | 17,934 | 29,657 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 16 | whole | 17,934 | 29,657 | pairs | 6,643.0 | 1,229.8 | above all | 5,413.2 |
| binance_joined | 16 | followed | 11,087 | 14,463 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 16 | followed | 11,087 | 14,463 | r | -0.155 | -0.049 | below all | -0.106 |
| binance_joined | 16 | followed | 11,087 | 14,463 | pairs | 4,222.0 | 457.2 | above all | 3,764.8 |
| binance_joined | 17 | whole | 17,939 | 29,674 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 17 | whole | 17,939 | 29,674 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 17 | whole | 17,939 | 29,674 | pairs | 6,651.0 | 1,244.5 | above all | 5,406.4 |
| binance_joined | 17 | followed | 11,100 | 14,485 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 17 | followed | 11,100 | 14,485 | r | -0.155 | -0.048 | below all | -0.106 |
| binance_joined | 17 | followed | 11,100 | 14,485 | pairs | 4,225.0 | 457.0 | above all | 3,768.0 |
| binance_joined | 18 | whole | 17,942 | 29,681 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 18 | whole | 17,942 | 29,681 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 18 | whole | 17,942 | 29,681 | pairs | 6,653.0 | 1,229.8 | above all | 5,423.2 |
| binance_joined | 18 | followed | 11,106 | 14,492 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 18 | followed | 11,106 | 14,492 | r | -0.154 | -0.048 | below all | -0.106 |
| binance_joined | 18 | followed | 11,106 | 14,492 | pairs | 4,225.0 | 456.1 | above all | 3,768.9 |
| binance_joined | 19 | whole | 17,945 | 29,687 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 19 | whole | 17,945 | 29,687 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 19 | whole | 17,945 | 29,687 | pairs | 6,653.0 | 1,248.9 | above all | 5,404.1 |
| binance_joined | 19 | followed | 11,111 | 14,499 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 19 | followed | 11,111 | 14,499 | r | -0.154 | -0.049 | below all | -0.106 |
| binance_joined | 19 | followed | 11,111 | 14,499 | pairs | 4,225.0 | 456.8 | above all | 3,768.2 |
| binance_joined | 20 | whole | 17,947 | 29,691 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 20 | whole | 17,947 | 29,691 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 20 | whole | 17,947 | 29,691 | pairs | 6,653.0 | 1,245.5 | above all | 5,407.4 |
| binance_joined | 20 | followed | 11,114 | 14,503 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 20 | followed | 11,114 | 14,503 | r | -0.155 | -0.049 | below all | -0.106 |
| binance_joined | 20 | followed | 11,114 | 14,503 | pairs | 4,225.0 | 457.2 | above all | 3,767.8 |
| binance_joined | 21 | whole | 17,948 | 29,696 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 21 | whole | 17,948 | 29,696 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 21 | whole | 17,948 | 29,696 | pairs | 6,653.0 | 1,254.2 | above all | 5,398.8 |
| binance_joined | 21 | followed | 11,117 | 14,507 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 21 | followed | 11,117 | 14,507 | r | -0.155 | -0.049 | below all | -0.106 |
| binance_joined | 21 | followed | 11,117 | 14,507 | pairs | 4,225.0 | 460.6 | above all | 3,764.3 |
| binance_joined | 22 | whole | 17,948 | 29,699 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 22 | whole | 17,948 | 29,699 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 22 | whole | 17,948 | 29,699 | pairs | 6,655.0 | 1,240.2 | above all | 5,414.8 |
| binance_joined | 22 | followed | 11,120 | 14,511 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 22 | followed | 11,120 | 14,511 | r | -0.155 | -0.049 | below all | -0.105 |
| binance_joined | 22 | followed | 11,120 | 14,511 | pairs | 4,225.0 | 453.8 | above all | 3,771.2 |
| binance_joined | 23 | whole | 17,949 | 29,701 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 23 | whole | 17,949 | 29,701 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 23 | whole | 17,949 | 29,701 | pairs | 6,655.0 | 1,229.3 | above all | 5,425.7 |
| binance_joined | 23 | followed | 11,122 | 14,515 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 23 | followed | 11,122 | 14,515 | r | -0.155 | -0.049 | below all | -0.106 |
| binance_joined | 23 | followed | 11,122 | 14,515 | pairs | 4,225.0 | 456.8 | above all | 3,768.2 |
| binance_joined | 24 | whole | 17,951 | 29,704 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 24 | whole | 17,951 | 29,704 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 24 | whole | 17,951 | 29,704 | pairs | 6,655.0 | 1,239.1 | above all | 5,415.9 |
| binance_joined | 24 | followed | 11,124 | 14,518 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 24 | followed | 11,124 | 14,518 | r | -0.155 | -0.049 | below all | -0.106 |
| binance_joined | 24 | followed | 11,124 | 14,518 | pairs | 4,225.0 | 462.3 | above all | 3,762.7 |
| binance_joined | 25 | whole | 17,953 | 29,709 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 25 | whole | 17,953 | 29,709 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 25 | whole | 17,953 | 29,709 | pairs | 6,655.0 | 1,250.1 | above all | 5,404.9 |
| binance_joined | 25 | followed | 11,127 | 14,522 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 25 | followed | 11,127 | 14,522 | r | -0.155 | -0.049 | below all | -0.106 |
| binance_joined | 25 | followed | 11,127 | 14,522 | pairs | 4,225.0 | 455.4 | above all | 3,769.6 |
| binance_joined | 26 | whole | 17,953 | 29,712 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 26 | whole | 17,953 | 29,712 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 26 | whole | 17,953 | 29,712 | pairs | 6,657.0 | 1,245.5 | above all | 5,411.5 |
| binance_joined | 26 | followed | 11,130 | 14,526 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 26 | followed | 11,130 | 14,526 | r | -0.155 | -0.049 | below all | -0.106 |
| binance_joined | 26 | followed | 11,130 | 14,526 | pairs | 4,225.0 | 456.8 | above all | 3,768.2 |
| binance_joined | 27 | whole | 17,954 | 29,714 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 27 | whole | 17,954 | 29,714 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 27 | whole | 17,954 | 29,714 | pairs | 6,657.0 | 1,233.4 | above all | 5,423.6 |
| binance_joined | 27 | followed | 11,132 | 14,530 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 27 | followed | 11,132 | 14,530 | r | -0.155 | -0.049 | below all | -0.106 |
| binance_joined | 27 | followed | 11,132 | 14,530 | pairs | 4,225.0 | 454.7 | above all | 3,770.3 |
| binance_joined | 28 | whole | 17,956 | 29,717 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 28 | whole | 17,956 | 29,717 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 28 | whole | 17,956 | 29,717 | pairs | 6,657.0 | 1,242.0 | above all | 5,415.0 |
| binance_joined | 28 | followed | 11,134 | 14,533 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 28 | followed | 11,134 | 14,533 | r | -0.155 | -0.049 | below all | -0.105 |
| binance_joined | 28 | followed | 11,134 | 14,533 | pairs | 4,225.0 | 453.0 | above all | 3,772.0 |
| binance_joined | 29 | whole | 17,959 | 29,720 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 29 | whole | 17,959 | 29,720 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 29 | whole | 17,959 | 29,720 | pairs | 6,657.0 | 1,233.6 | above all | 5,423.4 |
| binance_joined | 29 | followed | 11,136 | 14,535 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 29 | followed | 11,136 | 14,535 | r | -0.155 | -0.049 | below all | -0.106 |
| binance_joined | 29 | followed | 11,136 | 14,535 | pairs | 4,225.0 | 458.3 | above all | 3,766.7 |
| binance_joined | 30 | whole | 17,959 | 29,723 | R | 0.022 | 0.000 | above all | 0.022 |
| binance_joined | 30 | whole | 17,959 | 29,723 | r | -0.148 | -0.099 | below all | -0.049 |
| binance_joined | 30 | whole | 17,959 | 29,723 | pairs | 6,658.0 | 1,243.6 | above all | 5,414.4 |
| binance_joined | 30 | followed | 11,139 | 14,540 | R | 0.045 | 0.001 | above all | 0.044 |
| binance_joined | 30 | followed | 11,139 | 14,540 | r | -0.155 | -0.048 | below all | -0.107 |
| binance_joined | 30 | followed | 11,139 | 14,540 | pairs | 4,226.0 | 452.3 | above all | 3,773.7 |
| binance_tron | 1 | whole | 13 | 13 | R | 0.000 | 0.171 | inside | -0.171 |
| binance_tron | 1 | whole | 13 | 13 | r | -0.646 | -0.668 | inside | 0.022 |
| binance_tron | 1 | whole | 13 | 13 | pairs | 0.000 | 0.030 | inside | -0.030 |
| binance_tron | 2 | whole | 238 | 238 | R | 0.000 | 0.011 | inside | -0.011 |
| binance_tron | 2 | whole | 238 | 238 | r | -0.526 | -0.362 | below all | -0.164 |
| binance_tron | 2 | whole | 238 | 238 | pairs | 0.000 | 0.590 | inside | -0.590 |
| binance_tron | 2 | followed | 5 | 5 | R | 0.000 | 0.068 | inside | -0.068 |
| binance_tron | 2 | followed | 5 | 5 | r | -0.612 | -0.133 | inside | -0.480 |
| binance_tron | 2 | followed | 5 | 5 | pairs | 0.000 | 0.190 | inside | -0.190 |
| binance_tron | 3 | whole | 1,620 | 1,919 | R | 0.002 | 0.002 | inside | -0.000 |
| binance_tron | 3 | whole | 1,620 | 1,919 | r | -0.332 | -0.234 | below all | -0.098 |
| binance_tron | 3 | whole | 1,620 | 1,919 | pairs | 60.000 | 79.050 | inside | -19.050 |
| binance_tron | 3 | followed | 227 | 284 | R | 0.014 | 0.041 | below all | -0.027 |
| binance_tron | 3 | followed | 227 | 284 | r | -0.598 | -0.595 | inside | -0.002 |
| binance_tron | 3 | followed | 227 | 284 | pairs | 8.000 | 9.280 | inside | -1.280 |
| binance_tron | 4 | whole | 4,080 | 5,565 | R | 0.050 | 0.004 | above all | 0.046 |
| binance_tron | 4 | whole | 4,080 | 5,565 | r | -0.303 | -0.234 | below all | -0.068 |
| binance_tron | 4 | whole | 4,080 | 5,565 | pairs | 279.0 | 516.4 | below all | -237.4 |
| binance_tron | 4 | followed | 930 | 1,305 | R | 0.215 | 0.021 | above all | 0.194 |
| binance_tron | 4 | followed | 930 | 1,305 | r | -0.212 | -0.180 | below all | -0.032 |
| binance_tron | 4 | followed | 930 | 1,305 | pairs | 79.000 | 171.9 | below all | -92.930 |
| binance_tron | 5 | whole | 4,913 | 8,985 | R | 0.052 | 0.003 | above all | 0.049 |
| binance_tron | 5 | whole | 4,913 | 8,985 | r | -0.269 | -0.203 | below all | -0.065 |
| binance_tron | 5 | whole | 4,913 | 8,985 | pairs | 2,269.0 | 1,410.3 | above all | 858.7 |
| binance_tron | 5 | followed | 1,935 | 3,578 | R | 0.131 | 0.008 | above all | 0.123 |
| binance_tron | 5 | followed | 1,935 | 3,578 | r | -0.172 | -0.098 | below all | -0.074 |
| binance_tron | 5 | followed | 1,935 | 3,578 | pairs | 1,286.0 | 542.5 | above all | 743.5 |
| binance_tron | 6 | whole | 5,523 | 10,936 | R | 0.053 | 0.003 | above all | 0.050 |
| binance_tron | 6 | whole | 5,523 | 10,936 | r | -0.256 | -0.198 | below all | -0.058 |
| binance_tron | 6 | whole | 5,523 | 10,936 | pairs | 4,281.0 | 2,025.1 | above all | 2,255.9 |
| binance_tron | 6 | followed | 2,535 | 5,107 | R | 0.113 | 0.007 | above all | 0.106 |
| binance_tron | 6 | followed | 2,535 | 5,107 | r | -0.157 | -0.078 | below all | -0.079 |
| binance_tron | 6 | followed | 2,535 | 5,107 | pairs | 3,670.0 | 1,039.9 | above all | 2,630.1 |
| binance_tron | 7 | whole | 7,688 | 13,796 | R | 0.044 | 0.002 | above all | 0.043 |
| binance_tron | 7 | whole | 7,688 | 13,796 | r | -0.229 | -0.186 | below all | -0.042 |
| binance_tron | 7 | whole | 7,688 | 13,796 | pairs | 4,778.0 | 2,061.6 | above all | 2,716.4 |
| binance_tron | 7 | followed | 2,907 | 5,587 | R | 0.110 | 0.006 | above all | 0.104 |
| binance_tron | 7 | followed | 2,907 | 5,587 | r | -0.137 | -0.070 | below all | -0.068 |
| binance_tron | 7 | followed | 2,907 | 5,587 | pairs | 3,735.0 | 866.2 | above all | 2,868.8 |
| binance_eth | 1 | whole | 1,082 | 917 | R | 0.022 | 0.004 | above all | 0.018 |
| binance_eth | 1 | whole | 1,082 | 917 | r | -0.143 | -0.090 | below all | -0.052 |
| binance_eth | 1 | whole | 1,082 | 917 | pairs | 27.000 | 6.580 | above all | 20.420 |
| binance_eth | 1 | followed | 623 | 25 | R | 0.240 | 0.121 | inside | 0.119 |
| binance_eth | 1 | followed | 623 | 25 | r | 0.004 | -0.150 | inside | 0.154 |
| binance_eth | 1 | followed | 623 | 25 | pairs | 0.000 | 0.780 | inside | -0.780 |
| binance_eth | 2 | whole | 1,178 | 1,167 | R | 0.027 | 0.005 | above all | 0.022 |
| binance_eth | 2 | whole | 1,178 | 1,167 | r | -0.153 | -0.082 | below all | -0.071 |
| binance_eth | 2 | whole | 1,178 | 1,167 | pairs | 91.000 | 25.030 | above all | 65.970 |
| binance_eth | 2 | followed | 694 | 142 | R | 0.127 | 0.054 | above all | 0.073 |
| binance_eth | 2 | followed | 694 | 142 | r | -0.471 | -0.224 | below all | -0.247 |
| binance_eth | 2 | followed | 694 | 142 | pairs | 6.000 | 16.910 | below all | -10.910 |
| binance_eth | 3 | whole | 1,199 | 1,244 | R | 0.027 | 0.006 | above all | 0.021 |
| binance_eth | 3 | whole | 1,199 | 1,244 | r | -0.180 | -0.094 | below all | -0.086 |
| binance_eth | 3 | whole | 1,199 | 1,244 | pairs | 111.0 | 39.610 | above all | 71.390 |
| binance_eth | 3 | followed | 745 | 297 | R | 0.067 | 0.018 | above all | 0.049 |
| binance_eth | 3 | followed | 745 | 297 | r | -0.278 | -0.110 | below all | -0.168 |
| binance_eth | 3 | followed | 745 | 297 | pairs | 60.000 | 47.360 | inside | 12.640 |
| binance_eth | 4 | whole | 1,206 | 1,259 | R | 0.030 | 0.006 | above all | 0.024 |
| binance_eth | 4 | whole | 1,206 | 1,259 | r | -0.179 | -0.092 | below all | -0.087 |
| binance_eth | 4 | whole | 1,206 | 1,259 | pairs | 112.0 | 39.180 | above all | 72.820 |
| binance_eth | 4 | followed | 756 | 315 | R | 0.076 | 0.016 | above all | 0.060 |
| binance_eth | 4 | followed | 756 | 315 | r | -0.227 | -0.111 | below all | -0.116 |
| binance_eth | 4 | followed | 756 | 315 | pairs | 61.000 | 44.450 | inside | 16.550 |
| binance_eth | 5 | whole | 1,213 | 1,267 | R | 0.030 | 0.005 | above all | 0.025 |
| binance_eth | 5 | whole | 1,213 | 1,267 | r | -0.178 | -0.092 | below all | -0.086 |
| binance_eth | 5 | whole | 1,213 | 1,267 | pairs | 112.0 | 39.380 | above all | 72.620 |
| binance_eth | 5 | followed | 760 | 320 | R | 0.075 | 0.014 | above all | 0.061 |
| binance_eth | 5 | followed | 760 | 320 | r | -0.210 | -0.114 | inside | -0.096 |
| binance_eth | 5 | followed | 760 | 320 | pairs | 61.000 | 41.590 | above all | 19.410 |
| binance_eth | 6 | whole | 1,214 | 1,268 | R | 0.030 | 0.005 | above all | 0.025 |
| binance_eth | 6 | whole | 1,214 | 1,268 | r | -0.177 | -0.092 | below all | -0.086 |
| binance_eth | 6 | whole | 1,214 | 1,268 | pairs | 112.0 | 40.460 | above all | 71.540 |
| binance_eth | 6 | followed | 761 | 321 | R | 0.075 | 0.016 | above all | 0.059 |
| binance_eth | 6 | followed | 761 | 321 | r | -0.206 | -0.105 | below all | -0.101 |
| binance_eth | 6 | followed | 761 | 321 | pairs | 61.000 | 43.170 | above all | 17.830 |
| binance_eth | 7 | whole | 1,228 | 1,284 | R | 0.030 | 0.005 | above all | 0.024 |
| binance_eth | 7 | whole | 1,228 | 1,284 | r | -0.177 | -0.091 | below all | -0.085 |
| binance_eth | 7 | whole | 1,228 | 1,284 | pairs | 113.0 | 40.880 | above all | 72.120 |
| binance_eth | 7 | followed | 766 | 328 | R | 0.073 | 0.017 | above all | 0.057 |
| binance_eth | 7 | followed | 766 | 328 | r | -0.193 | -0.098 | inside | -0.096 |
| binance_eth | 7 | followed | 766 | 328 | pairs | 62.000 | 43.340 | inside | 18.660 |
| binance_eth | 8 | whole | 1,232 | 1,288 | R | 0.030 | 0.005 | above all | 0.024 |
| binance_eth | 8 | whole | 1,232 | 1,288 | r | -0.176 | -0.092 | below all | -0.084 |
| binance_eth | 8 | whole | 1,232 | 1,288 | pairs | 113.0 | 40.950 | above all | 72.050 |
| binance_eth | 8 | followed | 771 | 333 | R | 0.072 | 0.015 | above all | 0.057 |
| binance_eth | 8 | followed | 771 | 333 | r | -0.183 | -0.108 | inside | -0.075 |
| binance_eth | 8 | followed | 771 | 333 | pairs | 62.000 | 41.480 | inside | 20.520 |
| binance_eth | 9 | whole | 1,234 | 1,290 | R | 0.029 | 0.006 | above all | 0.024 |
| binance_eth | 9 | whole | 1,234 | 1,290 | r | -0.176 | -0.090 | below all | -0.085 |
| binance_eth | 9 | whole | 1,234 | 1,290 | pairs | 113.0 | 41.940 | above all | 71.060 |
| binance_eth | 9 | followed | 773 | 335 | R | 0.072 | 0.014 | above all | 0.058 |
| binance_eth | 9 | followed | 773 | 335 | r | -0.176 | -0.102 | inside | -0.074 |
| binance_eth | 9 | followed | 773 | 335 | pairs | 62.000 | 40.600 | inside | 21.400 |
| binance_eth | 10 | whole | 1,236 | 1,292 | R | 0.029 | 0.005 | above all | 0.024 |
| binance_eth | 10 | whole | 1,236 | 1,292 | r | -0.175 | -0.089 | below all | -0.086 |
| binance_eth | 10 | whole | 1,236 | 1,292 | pairs | 113.0 | 40.580 | above all | 72.420 |
| binance_eth | 10 | followed | 775 | 337 | R | 0.071 | 0.015 | above all | 0.056 |
| binance_eth | 10 | followed | 775 | 337 | r | -0.169 | -0.092 | inside | -0.078 |
| binance_eth | 10 | followed | 775 | 337 | pairs | 62.000 | 41.200 | above all | 20.800 |
| binance_eth | 11 | whole | 1,238 | 1,295 | R | 0.029 | 0.005 | above all | 0.024 |
| binance_eth | 11 | whole | 1,238 | 1,295 | r | -0.175 | -0.091 | below all | -0.084 |
| binance_eth | 11 | whole | 1,238 | 1,295 | pairs | 113.0 | 38.510 | above all | 74.490 |
| binance_eth | 11 | followed | 777 | 339 | R | 0.071 | 0.014 | above all | 0.057 |
| binance_eth | 11 | followed | 777 | 339 | r | -0.162 | -0.096 | inside | -0.067 |
| binance_eth | 11 | followed | 777 | 339 | pairs | 62.000 | 37.110 | above all | 24.890 |
| binance_eth | 12 | whole | 1,245 | 1,310 | R | 0.029 | 0.005 | above all | 0.024 |
| binance_eth | 12 | whole | 1,245 | 1,310 | r | -0.173 | -0.087 | below all | -0.086 |
| binance_eth | 12 | whole | 1,245 | 1,310 | pairs | 113.0 | 40.320 | above all | 72.680 |
| binance_eth | 12 | followed | 779 | 342 | R | 0.070 | 0.015 | above all | 0.056 |
| binance_eth | 12 | followed | 779 | 342 | r | -0.154 | -0.096 | inside | -0.059 |
| binance_eth | 12 | followed | 779 | 342 | pairs | 62.000 | 38.860 | inside | 23.140 |
| binance_eth | 13 | whole | 1,246 | 1,315 | R | 0.029 | 0.005 | above all | 0.024 |
| binance_eth | 13 | whole | 1,246 | 1,315 | r | -0.173 | -0.087 | below all | -0.086 |
| binance_eth | 13 | whole | 1,246 | 1,315 | pairs | 113.0 | 41.230 | above all | 71.770 |
| binance_eth | 13 | followed | 780 | 343 | R | 0.070 | 0.014 | above all | 0.056 |
| binance_eth | 13 | followed | 780 | 343 | r | -0.151 | -0.096 | inside | -0.055 |
| binance_eth | 13 | followed | 780 | 343 | pairs | 62.000 | 38.770 | above all | 23.230 |
| bybit | 1 | whole | 2,434 | 3,060 | R | 0.001 | 0.002 | inside | -0.000 |
| bybit | 1 | whole | 2,434 | 3,060 | r | -0.091 | -0.019 | below all | -0.073 |
| bybit | 1 | whole | 2,434 | 3,060 | pairs | 220.0 | 198.6 | inside | 21.420 |
| bybit | 1 | followed | 51 | 55 | R | 0.000 | 0.019 | inside | -0.019 |
| bybit | 1 | followed | 51 | 55 | r | 0.069 | -0.057 | inside | 0.126 |
| bybit | 1 | followed | 51 | 55 | pairs | 0.000 | 0.270 | inside | -0.270 |
| bybit | 2 | whole | 7,288 | 9,268 | R | 0.003 | 0.001 | above all | 0.002 |
| bybit | 2 | whole | 7,288 | 9,268 | r | -0.126 | -0.048 | below all | -0.078 |
| bybit | 2 | whole | 7,288 | 9,268 | pairs | 1,245.0 | 308.2 | above all | 936.8 |
| bybit | 2 | followed | 2,410 | 3,315 | R | 0.007 | 0.001 | above all | 0.005 |
| bybit | 2 | followed | 2,410 | 3,315 | r | -0.144 | -0.040 | below all | -0.104 |
| bybit | 2 | followed | 2,410 | 3,315 | pairs | 492.0 | 233.2 | above all | 258.8 |
| bybit | 3 | whole | 9,909 | 19,024 | R | 0.014 | 0.000 | above all | 0.014 |
| bybit | 3 | whole | 9,909 | 19,024 | r | -0.249 | -0.215 | below all | -0.034 |
| bybit | 3 | whole | 9,909 | 19,024 | pairs | 2,506.0 | 1,211.2 | above all | 1,294.8 |
| bybit | 3 | followed | 7,075 | 8,958 | R | 0.030 | 0.001 | above all | 0.029 |
| bybit | 3 | followed | 7,075 | 8,958 | r | -0.022 | -0.019 | inside | -0.003 |
| bybit | 3 | followed | 7,075 | 8,958 | pairs | 858.0 | 179.7 | above all | 678.3 |

## c) binance_joined by depth k, only links of at least min_link_usd (G_rnd)

| min_link_usd | k | nodes | measure | N | L | observed | mean | verdict | deviation |
|---|---|---|---|---|---|---|---|---|---|
| 100 | 1 | whole | R | 6,141 | 5,679 | 0.004 | 0.000 | above all | 0.004 |
| 100 | 1 | whole | r | 6,141 | 5,679 | -0.207 | -0.042 | below all | -0.166 |
| 100 | 1 | whole | pairs | 6,141 | 5,679 | 29.000 | 3.490 | above all | 25.510 |
| 100 | 1 | followed | R | 814 | 195 | 0.041 | 0.033 | inside | 0.008 |
| 100 | 1 | followed | r | 814 | 195 | -0.305 | -0.162 | below all | -0.143 |
| 100 | 1 | followed | pairs | 814 | 195 | 3.000 | 8.300 | inside | -5.300 |
| 100 | 2 | whole | R | 7,677 | 10,005 | 0.004 | 0.000 | above all | 0.004 |
| 100 | 2 | whole | r | 7,677 | 10,005 | -0.399 | -0.058 | below all | -0.341 |
| 100 | 2 | whole | pairs | 7,677 | 10,005 | 880.0 | 72.610 | above all | 807.4 |
| 100 | 2 | followed | R | 4,507 | 4,007 | 0.006 | 0.000 | above all | 0.006 |
| 100 | 2 | followed | r | 4,507 | 4,007 | -0.225 | -0.058 | below all | -0.167 |
| 100 | 2 | followed | pairs | 4,507 | 4,007 | 11.000 | 3.980 | inside | 7.020 |
| 100 | 3 | whole | R | 9,594 | 13,071 | 0.004 | 0.000 | above all | 0.004 |
| 100 | 3 | whole | r | 9,594 | 13,071 | -0.354 | -0.052 | below all | -0.302 |
| 100 | 3 | whole | pairs | 9,594 | 13,071 | 1,068.0 | 213.5 | above all | 854.5 |
| 100 | 3 | followed | R | 5,737 | 5,548 | 0.006 | 0.000 | above all | 0.006 |
| 100 | 3 | followed | r | 5,737 | 5,548 | -0.241 | -0.047 | below all | -0.194 |
| 100 | 3 | followed | pairs | 5,737 | 5,548 | 99.000 | 55.170 | above all | 43.830 |
| 100 | 4 | whole | R | 12,414 | 17,412 | 0.010 | 0.000 | above all | 0.010 |
| 100 | 4 | whole | r | 12,414 | 17,412 | -0.185 | -0.078 | below all | -0.107 |
| 100 | 4 | whole | pairs | 12,414 | 17,412 | 1,400.0 | 391.7 | above all | 1,008.3 |
| 100 | 4 | followed | R | 6,988 | 7,265 | 0.023 | 0.000 | above all | 0.022 |
| 100 | 4 | followed | r | 6,988 | 7,265 | -0.222 | -0.041 | below all | -0.181 |
| 100 | 4 | followed | pairs | 6,988 | 7,265 | 171.0 | 90.320 | above all | 80.680 |
| 100 | 5 | whole | R | 13,692 | 21,174 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 5 | whole | r | 13,692 | 21,174 | -0.164 | -0.094 | below all | -0.071 |
| 100 | 5 | whole | pairs | 13,692 | 21,174 | 3,398.0 | 630.5 | above all | 2,767.5 |
| 100 | 5 | followed | R | 8,528 | 10,004 | 0.033 | 0.001 | above all | 0.032 |
| 100 | 5 | followed | r | 8,528 | 10,004 | -0.225 | -0.039 | below all | -0.186 |
| 100 | 5 | followed | pairs | 8,528 | 10,004 | 1,435.0 | 233.8 | above all | 1,201.2 |
| 100 | 6 | whole | R | 14,631 | 23,491 | 0.018 | 0.000 | above all | 0.018 |
| 100 | 6 | whole | r | 14,631 | 23,491 | -0.160 | -0.103 | below all | -0.057 |
| 100 | 6 | whole | pairs | 14,631 | 23,491 | 5,461.0 | 805.5 | above all | 4,655.5 |
| 100 | 6 | followed | R | 9,643 | 12,013 | 0.034 | 0.001 | above all | 0.034 |
| 100 | 6 | followed | r | 9,643 | 12,013 | -0.226 | -0.040 | below all | -0.186 |
| 100 | 6 | followed | pairs | 9,643 | 12,013 | 3,870.0 | 426.1 | above all | 3,443.9 |
| 100 | 7 | whole | R | 16,906 | 26,652 | 0.017 | 0.000 | above all | 0.017 |
| 100 | 7 | whole | r | 16,906 | 26,652 | -0.151 | -0.103 | below all | -0.048 |
| 100 | 7 | whole | pairs | 16,906 | 26,652 | 6,039.0 | 899.9 | above all | 5,139.1 |
| 100 | 7 | followed | R | 10,398 | 12,983 | 0.034 | 0.001 | above all | 0.033 |
| 100 | 7 | followed | r | 10,398 | 12,983 | -0.206 | -0.035 | below all | -0.171 |
| 100 | 7 | followed | pairs | 10,398 | 12,983 | 3,994.0 | 372.2 | above all | 3,621.8 |
| 100 | 8 | whole | R | 17,037 | 26,964 | 0.017 | 0.000 | above all | 0.017 |
| 100 | 8 | whole | r | 17,037 | 26,964 | -0.149 | -0.101 | below all | -0.048 |
| 100 | 8 | whole | pairs | 17,037 | 26,964 | 6,110.0 | 880.6 | above all | 5,229.4 |
| 100 | 8 | followed | R | 10,641 | 13,320 | 0.033 | 0.001 | above all | 0.032 |
| 100 | 8 | followed | r | 10,641 | 13,320 | -0.200 | -0.033 | below all | -0.167 |
| 100 | 8 | followed | pairs | 10,641 | 13,320 | 4,036.0 | 351.0 | above all | 3,685.0 |
| 100 | 9 | whole | R | 17,111 | 27,163 | 0.017 | 0.000 | above all | 0.017 |
| 100 | 9 | whole | r | 17,111 | 27,163 | -0.148 | -0.100 | below all | -0.048 |
| 100 | 9 | whole | pairs | 17,111 | 27,163 | 6,163.0 | 876.5 | above all | 5,286.5 |
| 100 | 9 | followed | R | 10,791 | 13,533 | 0.033 | 0.001 | above all | 0.032 |
| 100 | 9 | followed | r | 10,791 | 13,533 | -0.197 | -0.033 | below all | -0.164 |
| 100 | 9 | followed | pairs | 10,791 | 13,533 | 4,070.0 | 339.4 | above all | 3,730.6 |
| 100 | 10 | whole | R | 17,165 | 27,303 | 0.017 | 0.000 | above all | 0.016 |
| 100 | 10 | whole | r | 17,165 | 27,303 | -0.147 | -0.100 | below all | -0.048 |
| 100 | 10 | whole | pairs | 17,165 | 27,303 | 6,190.0 | 874.0 | above all | 5,316.0 |
| 100 | 10 | followed | R | 10,893 | 13,682 | 0.032 | 0.001 | above all | 0.032 |
| 100 | 10 | followed | r | 10,893 | 13,682 | -0.194 | -0.033 | below all | -0.161 |
| 100 | 10 | followed | pairs | 10,893 | 13,682 | 4,094.0 | 331.0 | above all | 3,763.0 |
| 100 | 11 | whole | R | 17,221 | 27,413 | 0.017 | 0.000 | above all | 0.016 |
| 100 | 11 | whole | r | 17,221 | 27,413 | -0.147 | -0.099 | below all | -0.048 |
| 100 | 11 | whole | pairs | 17,221 | 27,413 | 6,216.0 | 871.2 | above all | 5,344.8 |
| 100 | 11 | followed | R | 10,970 | 13,790 | 0.032 | 0.001 | above all | 0.031 |
| 100 | 11 | followed | r | 10,970 | 13,790 | -0.193 | -0.032 | below all | -0.161 |
| 100 | 11 | followed | pairs | 10,970 | 13,790 | 4,110.0 | 325.6 | above all | 3,784.4 |
| 100 | 12 | whole | R | 17,245 | 27,475 | 0.017 | 0.000 | above all | 0.016 |
| 100 | 12 | whole | r | 17,245 | 27,475 | -0.146 | -0.099 | below all | -0.048 |
| 100 | 12 | whole | pairs | 17,245 | 27,475 | 6,225.0 | 871.2 | above all | 5,353.8 |
| 100 | 12 | followed | R | 11,018 | 13,859 | 0.032 | 0.001 | above all | 0.031 |
| 100 | 12 | followed | r | 11,018 | 13,859 | -0.192 | -0.031 | below all | -0.161 |
| 100 | 12 | followed | pairs | 11,018 | 13,859 | 4,118.0 | 330.1 | above all | 3,787.9 |
| 100 | 13 | whole | R | 17,268 | 27,515 | 0.017 | 0.000 | above all | 0.016 |
| 100 | 13 | whole | r | 17,268 | 27,515 | -0.146 | -0.099 | below all | -0.047 |
| 100 | 13 | whole | pairs | 17,268 | 27,515 | 6,230.0 | 865.8 | above all | 5,364.2 |
| 100 | 13 | followed | R | 11,042 | 13,889 | 0.032 | 0.001 | above all | 0.031 |
| 100 | 13 | followed | r | 11,042 | 13,889 | -0.192 | -0.032 | below all | -0.160 |
| 100 | 13 | followed | pairs | 11,042 | 13,889 | 4,119.0 | 324.5 | above all | 3,794.5 |
| 100 | 14 | whole | R | 17,278 | 27,541 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 14 | whole | r | 17,278 | 27,541 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 14 | whole | pairs | 17,278 | 27,541 | 6,232.0 | 865.0 | above all | 5,367.0 |
| 100 | 14 | followed | R | 11,060 | 13,916 | 0.032 | 0.001 | above all | 0.031 |
| 100 | 14 | followed | r | 11,060 | 13,916 | -0.192 | -0.031 | below all | -0.160 |
| 100 | 14 | followed | pairs | 11,060 | 13,916 | 4,120.0 | 322.4 | above all | 3,797.6 |
| 100 | 15 | whole | R | 17,290 | 27,569 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 15 | whole | r | 17,290 | 27,569 | -0.146 | -0.098 | below all | -0.047 |
| 100 | 15 | whole | pairs | 17,290 | 27,569 | 6,239.0 | 864.2 | above all | 5,374.8 |
| 100 | 15 | followed | R | 11,075 | 13,935 | 0.032 | 0.001 | above all | 0.031 |
| 100 | 15 | followed | r | 11,075 | 13,935 | -0.191 | -0.032 | below all | -0.159 |
| 100 | 15 | followed | pairs | 11,075 | 13,935 | 4,122.0 | 324.7 | above all | 3,797.3 |
| 100 | 16 | whole | R | 17,299 | 27,586 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 16 | whole | r | 17,299 | 27,586 | -0.146 | -0.098 | below all | -0.047 |
| 100 | 16 | whole | pairs | 17,299 | 27,586 | 6,242.0 | 859.5 | above all | 5,382.5 |
| 100 | 16 | followed | R | 11,087 | 13,953 | 0.032 | 0.001 | above all | 0.031 |
| 100 | 16 | followed | r | 11,087 | 13,953 | -0.191 | -0.032 | below all | -0.160 |
| 100 | 16 | followed | pairs | 11,087 | 13,953 | 4,124.0 | 325.1 | above all | 3,798.9 |
| 100 | 17 | whole | R | 17,304 | 27,603 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 17 | whole | r | 17,304 | 27,603 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 17 | whole | pairs | 17,304 | 27,603 | 6,250.0 | 859.9 | above all | 5,390.1 |
| 100 | 17 | followed | R | 11,100 | 13,975 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 17 | followed | r | 11,100 | 13,975 | -0.191 | -0.029 | below all | -0.162 |
| 100 | 17 | followed | pairs | 11,100 | 13,975 | 4,127.0 | 318.9 | above all | 3,808.1 |
| 100 | 18 | whole | R | 17,307 | 27,610 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 18 | whole | r | 17,307 | 27,610 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 18 | whole | pairs | 17,307 | 27,610 | 6,252.0 | 873.4 | above all | 5,378.6 |
| 100 | 18 | followed | R | 11,106 | 13,982 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 18 | followed | r | 11,106 | 13,982 | -0.191 | -0.031 | below all | -0.160 |
| 100 | 18 | followed | pairs | 11,106 | 13,982 | 4,127.0 | 322.7 | above all | 3,804.3 |
| 100 | 19 | whole | R | 17,310 | 27,616 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 19 | whole | r | 17,310 | 27,616 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 19 | whole | pairs | 17,310 | 27,616 | 6,252.0 | 864.8 | above all | 5,387.2 |
| 100 | 19 | followed | R | 11,111 | 13,989 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 19 | followed | r | 11,111 | 13,989 | -0.191 | -0.031 | below all | -0.160 |
| 100 | 19 | followed | pairs | 11,111 | 13,989 | 4,127.0 | 319.7 | above all | 3,807.3 |
| 100 | 20 | whole | R | 17,312 | 27,620 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 20 | whole | r | 17,312 | 27,620 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 20 | whole | pairs | 17,312 | 27,620 | 6,252.0 | 872.2 | above all | 5,379.8 |
| 100 | 20 | followed | R | 11,114 | 13,993 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 20 | followed | r | 11,114 | 13,993 | -0.191 | -0.031 | below all | -0.160 |
| 100 | 20 | followed | pairs | 11,114 | 13,993 | 4,127.0 | 319.0 | above all | 3,808.0 |
| 100 | 21 | whole | R | 17,313 | 27,625 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 21 | whole | r | 17,313 | 27,625 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 21 | whole | pairs | 17,313 | 27,625 | 6,252.0 | 855.9 | above all | 5,396.1 |
| 100 | 21 | followed | R | 11,117 | 13,997 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 21 | followed | r | 11,117 | 13,997 | -0.191 | -0.032 | below all | -0.159 |
| 100 | 21 | followed | pairs | 11,117 | 13,997 | 4,127.0 | 327.9 | above all | 3,799.1 |
| 100 | 22 | whole | R | 17,313 | 27,628 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 22 | whole | r | 17,313 | 27,628 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 22 | whole | pairs | 17,313 | 27,628 | 6,254.0 | 861.2 | above all | 5,392.8 |
| 100 | 22 | followed | R | 11,120 | 14,001 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 22 | followed | r | 11,120 | 14,001 | -0.191 | -0.032 | below all | -0.159 |
| 100 | 22 | followed | pairs | 11,120 | 14,001 | 4,127.0 | 321.9 | above all | 3,805.1 |
| 100 | 23 | whole | R | 17,314 | 27,630 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 23 | whole | r | 17,314 | 27,630 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 23 | whole | pairs | 17,314 | 27,630 | 6,254.0 | 861.6 | above all | 5,392.4 |
| 100 | 23 | followed | R | 11,122 | 14,005 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 23 | followed | r | 11,122 | 14,005 | -0.191 | -0.031 | below all | -0.160 |
| 100 | 23 | followed | pairs | 11,122 | 14,005 | 4,127.0 | 322.3 | above all | 3,804.7 |
| 100 | 24 | whole | R | 17,316 | 27,633 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 24 | whole | r | 17,316 | 27,633 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 24 | whole | pairs | 17,316 | 27,633 | 6,254.0 | 864.1 | above all | 5,389.9 |
| 100 | 24 | followed | R | 11,124 | 14,008 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 24 | followed | r | 11,124 | 14,008 | -0.191 | -0.030 | below all | -0.161 |
| 100 | 24 | followed | pairs | 11,124 | 14,008 | 4,127.0 | 327.6 | above all | 3,799.4 |
| 100 | 25 | whole | R | 17,318 | 27,638 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 25 | whole | r | 17,318 | 27,638 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 25 | whole | pairs | 17,318 | 27,638 | 6,254.0 | 858.5 | above all | 5,395.5 |
| 100 | 25 | followed | R | 11,127 | 14,012 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 25 | followed | r | 11,127 | 14,012 | -0.191 | -0.032 | below all | -0.160 |
| 100 | 25 | followed | pairs | 11,127 | 14,012 | 4,127.0 | 320.4 | above all | 3,806.6 |
| 100 | 26 | whole | R | 17,318 | 27,641 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 26 | whole | r | 17,318 | 27,641 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 26 | whole | pairs | 17,318 | 27,641 | 6,256.0 | 861.7 | above all | 5,394.3 |
| 100 | 26 | followed | R | 11,130 | 14,016 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 26 | followed | r | 11,130 | 14,016 | -0.191 | -0.032 | below all | -0.159 |
| 100 | 26 | followed | pairs | 11,130 | 14,016 | 4,127.0 | 320.7 | above all | 3,806.3 |
| 100 | 27 | whole | R | 17,319 | 27,643 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 27 | whole | r | 17,319 | 27,643 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 27 | whole | pairs | 17,319 | 27,643 | 6,256.0 | 855.0 | above all | 5,400.9 |
| 100 | 27 | followed | R | 11,132 | 14,020 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 27 | followed | r | 11,132 | 14,020 | -0.191 | -0.031 | below all | -0.161 |
| 100 | 27 | followed | pairs | 11,132 | 14,020 | 4,127.0 | 326.8 | above all | 3,800.2 |
| 100 | 28 | whole | R | 17,321 | 27,646 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 28 | whole | r | 17,321 | 27,646 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 28 | whole | pairs | 17,321 | 27,646 | 6,256.0 | 862.2 | above all | 5,393.8 |
| 100 | 28 | followed | R | 11,134 | 14,023 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 28 | followed | r | 11,134 | 14,023 | -0.191 | -0.033 | below all | -0.159 |
| 100 | 28 | followed | pairs | 11,134 | 14,023 | 4,127.0 | 324.8 | above all | 3,802.2 |
| 100 | 29 | whole | R | 17,324 | 27,649 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 29 | whole | r | 17,324 | 27,649 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 29 | whole | pairs | 17,324 | 27,649 | 6,256.0 | 872.6 | above all | 5,383.4 |
| 100 | 29 | followed | R | 11,136 | 14,025 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 29 | followed | r | 11,136 | 14,025 | -0.191 | -0.031 | below all | -0.160 |
| 100 | 29 | followed | pairs | 11,136 | 14,025 | 4,127.0 | 326.0 | above all | 3,801.0 |
| 100 | 30 | whole | R | 17,324 | 27,652 | 0.016 | 0.000 | above all | 0.016 |
| 100 | 30 | whole | r | 17,324 | 27,652 | -0.146 | -0.098 | below all | -0.048 |
| 100 | 30 | whole | pairs | 17,324 | 27,652 | 6,257.0 | 861.4 | above all | 5,395.6 |
| 100 | 30 | followed | R | 11,139 | 14,030 | 0.031 | 0.001 | above all | 0.031 |
| 100 | 30 | followed | r | 11,139 | 14,030 | -0.191 | -0.032 | below all | -0.159 |
| 100 | 30 | followed | pairs | 11,139 | 14,030 | 4,128.0 | 321.5 | above all | 3,806.5 |
| 1,000 | 1 | whole | R | 5,902 | 5,428 | 0.004 | 0.000 | above all | 0.004 |
| 1,000 | 1 | whole | r | 5,902 | 5,428 | -0.191 | -0.046 | below all | -0.145 |
| 1,000 | 1 | whole | pairs | 5,902 | 5,428 | 26.000 | 2.960 | above all | 23.040 |
| 1,000 | 1 | followed | R | 814 | 190 | 0.032 | 0.032 | inside | -0.000 |
| 1,000 | 1 | followed | r | 814 | 190 | -0.311 | -0.169 | below all | -0.142 |
| 1,000 | 1 | followed | pairs | 814 | 190 | 3.000 | 7.760 | inside | -4.760 |
| 1,000 | 2 | whole | R | 7,431 | 9,737 | 0.003 | 0.000 | above all | 0.003 |
| 1,000 | 2 | whole | r | 7,431 | 9,737 | -0.408 | -0.059 | below all | -0.349 |
| 1,000 | 2 | whole | pairs | 7,431 | 9,737 | 876.0 | 74.280 | above all | 801.7 |
| 1,000 | 2 | followed | R | 4,507 | 3,999 | 0.005 | 0.000 | above all | 0.005 |
| 1,000 | 2 | followed | r | 4,507 | 3,999 | -0.221 | -0.059 | below all | -0.162 |
| 1,000 | 2 | followed | pairs | 4,507 | 3,999 | 11.000 | 3.280 | inside | 7.720 |
| 1,000 | 3 | whole | R | 9,309 | 12,685 | 0.003 | 0.000 | above all | 0.003 |
| 1,000 | 3 | whole | r | 9,309 | 12,685 | -0.362 | -0.053 | below all | -0.309 |
| 1,000 | 3 | whole | pairs | 9,309 | 12,685 | 1,047.0 | 210.1 | above all | 836.9 |
| 1,000 | 3 | followed | R | 5,737 | 5,536 | 0.005 | 0.000 | above all | 0.005 |
| 1,000 | 3 | followed | r | 5,737 | 5,536 | -0.238 | -0.048 | below all | -0.190 |
| 1,000 | 3 | followed | pairs | 5,737 | 5,536 | 95.000 | 50.480 | above all | 44.520 |
| 1,000 | 4 | whole | R | 12,094 | 16,861 | 0.009 | 0.000 | above all | 0.009 |
| 1,000 | 4 | whole | r | 12,094 | 16,861 | -0.189 | -0.079 | below all | -0.110 |
| 1,000 | 4 | whole | pairs | 12,094 | 16,861 | 1,348.0 | 382.7 | above all | 965.3 |
| 1,000 | 4 | followed | R | 6,988 | 7,232 | 0.019 | 0.001 | above all | 0.018 |
| 1,000 | 4 | followed | r | 6,988 | 7,232 | -0.230 | -0.035 | below all | -0.196 |
| 1,000 | 4 | followed | pairs | 6,988 | 7,232 | 164.0 | 77.750 | above all | 86.250 |
| 1,000 | 5 | whole | R | 13,344 | 20,453 | 0.014 | 0.000 | above all | 0.014 |
| 1,000 | 5 | whole | r | 13,344 | 20,453 | -0.169 | -0.097 | below all | -0.071 |
| 1,000 | 5 | whole | pairs | 13,344 | 20,453 | 3,225.0 | 597.5 | above all | 2,627.5 |
| 1,000 | 5 | followed | R | 8,528 | 9,926 | 0.027 | 0.000 | above all | 0.027 |
| 1,000 | 5 | followed | r | 8,528 | 9,926 | -0.222 | -0.037 | below all | -0.185 |
| 1,000 | 5 | followed | pairs | 8,528 | 9,926 | 1,378.0 | 206.2 | above all | 1,171.8 |
| 1,000 | 6 | whole | R | 14,258 | 22,653 | 0.016 | 0.000 | above all | 0.015 |
| 1,000 | 6 | whole | r | 14,258 | 22,653 | -0.164 | -0.107 | below all | -0.057 |
| 1,000 | 6 | whole | pairs | 14,258 | 22,653 | 5,119.0 | 752.7 | above all | 4,366.3 |
| 1,000 | 6 | followed | R | 9,643 | 11,898 | 0.029 | 0.001 | above all | 0.028 |
| 1,000 | 6 | followed | r | 9,643 | 11,898 | -0.223 | -0.037 | below all | -0.185 |
| 1,000 | 6 | followed | pairs | 9,643 | 11,898 | 3,629.0 | 378.8 | above all | 3,250.2 |
| 1,000 | 7 | whole | R | 16,004 | 25,231 | 0.015 | 0.000 | above all | 0.015 |
| 1,000 | 7 | whole | r | 16,004 | 25,231 | -0.165 | -0.109 | below all | -0.056 |
| 1,000 | 7 | whole | pairs | 16,004 | 25,231 | 5,671.0 | 808.7 | above all | 4,862.3 |
| 1,000 | 7 | followed | R | 10,398 | 12,861 | 0.028 | 0.001 | above all | 0.028 |
| 1,000 | 7 | followed | r | 10,398 | 12,861 | -0.203 | -0.033 | below all | -0.170 |
| 1,000 | 7 | followed | pairs | 10,398 | 12,861 | 3,753.0 | 331.2 | above all | 3,421.8 |
| 1,000 | 8 | whole | R | 16,135 | 25,518 | 0.015 | 0.000 | above all | 0.015 |
| 1,000 | 8 | whole | r | 16,135 | 25,518 | -0.163 | -0.107 | below all | -0.056 |
| 1,000 | 8 | whole | pairs | 16,135 | 25,518 | 5,728.0 | 791.2 | above all | 4,936.8 |
| 1,000 | 8 | followed | R | 10,641 | 13,198 | 0.028 | 0.001 | above all | 0.027 |
| 1,000 | 8 | followed | r | 10,641 | 13,198 | -0.198 | -0.034 | below all | -0.164 |
| 1,000 | 8 | followed | pairs | 10,641 | 13,198 | 3,795.0 | 310.0 | above all | 3,485.0 |
| 1,000 | 9 | whole | R | 16,210 | 25,702 | 0.015 | 0.000 | above all | 0.015 |
| 1,000 | 9 | whole | r | 16,210 | 25,702 | -0.162 | -0.106 | below all | -0.056 |
| 1,000 | 9 | whole | pairs | 16,210 | 25,702 | 5,769.0 | 780.3 | above all | 4,988.7 |
| 1,000 | 9 | followed | R | 10,791 | 13,410 | 0.027 | 0.001 | above all | 0.027 |
| 1,000 | 9 | followed | r | 10,791 | 13,410 | -0.194 | -0.032 | below all | -0.163 |
| 1,000 | 9 | followed | pairs | 10,791 | 13,410 | 3,828.0 | 302.3 | above all | 3,525.7 |
| 1,000 | 10 | whole | R | 16,264 | 25,832 | 0.015 | 0.000 | above all | 0.015 |
| 1,000 | 10 | whole | r | 16,264 | 25,832 | -0.161 | -0.105 | below all | -0.056 |
| 1,000 | 10 | whole | pairs | 16,264 | 25,832 | 5,789.0 | 783.5 | above all | 5,005.5 |
| 1,000 | 10 | followed | R | 10,893 | 13,559 | 0.027 | 0.000 | above all | 0.027 |
| 1,000 | 10 | followed | r | 10,893 | 13,559 | -0.192 | -0.030 | below all | -0.163 |
| 1,000 | 10 | followed | pairs | 10,893 | 13,559 | 3,852.0 | 296.1 | above all | 3,555.9 |
| 1,000 | 11 | whole | R | 16,319 | 25,940 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 11 | whole | r | 16,319 | 25,940 | -0.160 | -0.105 | below all | -0.055 |
| 1,000 | 11 | whole | pairs | 16,319 | 25,940 | 5,809.0 | 780.0 | above all | 5,029.0 |
| 1,000 | 11 | followed | R | 10,970 | 13,667 | 0.027 | 0.001 | above all | 0.026 |
| 1,000 | 11 | followed | r | 10,970 | 13,667 | -0.191 | -0.030 | below all | -0.161 |
| 1,000 | 11 | followed | pairs | 10,970 | 13,667 | 3,868.0 | 294.8 | above all | 3,573.2 |
| 1,000 | 12 | whole | R | 16,343 | 26,001 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 12 | whole | r | 16,343 | 26,001 | -0.160 | -0.104 | below all | -0.056 |
| 1,000 | 12 | whole | pairs | 16,343 | 26,001 | 5,817.0 | 776.2 | above all | 5,040.8 |
| 1,000 | 12 | followed | R | 11,018 | 13,736 | 0.027 | 0.001 | above all | 0.026 |
| 1,000 | 12 | followed | r | 11,018 | 13,736 | -0.190 | -0.029 | below all | -0.161 |
| 1,000 | 12 | followed | pairs | 11,018 | 13,736 | 3,876.0 | 287.5 | above all | 3,588.5 |
| 1,000 | 13 | whole | R | 16,366 | 26,040 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 13 | whole | r | 16,366 | 26,040 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 13 | whole | pairs | 16,366 | 26,040 | 5,821.0 | 777.4 | above all | 5,043.6 |
| 1,000 | 13 | followed | R | 11,042 | 13,766 | 0.027 | 0.001 | above all | 0.026 |
| 1,000 | 13 | followed | r | 11,042 | 13,766 | -0.190 | -0.031 | below all | -0.159 |
| 1,000 | 13 | followed | pairs | 11,042 | 13,766 | 3,877.0 | 286.4 | above all | 3,590.6 |
| 1,000 | 14 | whole | R | 16,375 | 26,065 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 14 | whole | r | 16,375 | 26,065 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 14 | whole | pairs | 16,375 | 26,065 | 5,823.0 | 777.3 | above all | 5,045.7 |
| 1,000 | 14 | followed | R | 11,060 | 13,793 | 0.027 | 0.001 | above all | 0.026 |
| 1,000 | 14 | followed | r | 11,060 | 13,793 | -0.190 | -0.030 | below all | -0.160 |
| 1,000 | 14 | followed | pairs | 11,060 | 13,793 | 3,878.0 | 290.3 | above all | 3,587.7 |
| 1,000 | 15 | whole | R | 16,392 | 26,089 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 15 | whole | r | 16,392 | 26,089 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 15 | whole | pairs | 16,392 | 26,089 | 5,825.0 | 777.1 | above all | 5,047.9 |
| 1,000 | 15 | followed | R | 11,075 | 13,812 | 0.026 | 0.001 | above all | 0.026 |
| 1,000 | 15 | followed | r | 11,075 | 13,812 | -0.189 | -0.031 | below all | -0.159 |
| 1,000 | 15 | followed | pairs | 11,075 | 13,812 | 3,880.0 | 288.7 | above all | 3,591.3 |
| 1,000 | 16 | whole | R | 16,401 | 26,106 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 16 | whole | r | 16,401 | 26,106 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 16 | whole | pairs | 16,401 | 26,106 | 5,827.0 | 779.2 | above all | 5,047.8 |
| 1,000 | 16 | followed | R | 11,087 | 13,830 | 0.026 | 0.000 | above all | 0.026 |
| 1,000 | 16 | followed | r | 11,087 | 13,830 | -0.189 | -0.029 | below all | -0.160 |
| 1,000 | 16 | followed | pairs | 11,087 | 13,830 | 3,882.0 | 285.4 | above all | 3,596.6 |
| 1,000 | 17 | whole | R | 16,406 | 26,122 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 17 | whole | r | 16,406 | 26,122 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 17 | whole | pairs | 16,406 | 26,122 | 5,830.0 | 772.1 | above all | 5,057.9 |
| 1,000 | 17 | followed | R | 11,100 | 13,852 | 0.026 | 0.001 | above all | 0.026 |
| 1,000 | 17 | followed | r | 11,100 | 13,852 | -0.189 | -0.031 | below all | -0.158 |
| 1,000 | 17 | followed | pairs | 11,100 | 13,852 | 3,885.0 | 284.8 | above all | 3,600.2 |
| 1,000 | 18 | whole | R | 16,409 | 26,129 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 18 | whole | r | 16,409 | 26,129 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 18 | whole | pairs | 16,409 | 26,129 | 5,831.0 | 764.1 | above all | 5,066.9 |
| 1,000 | 18 | followed | R | 11,106 | 13,859 | 0.026 | 0.001 | above all | 0.026 |
| 1,000 | 18 | followed | r | 11,106 | 13,859 | -0.189 | -0.029 | below all | -0.160 |
| 1,000 | 18 | followed | pairs | 11,106 | 13,859 | 3,885.0 | 287.0 | above all | 3,598.0 |
| 1,000 | 19 | whole | R | 16,412 | 26,135 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 19 | whole | r | 16,412 | 26,135 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 19 | whole | pairs | 16,412 | 26,135 | 5,831.0 | 782.5 | above all | 5,048.5 |
| 1,000 | 19 | followed | R | 11,111 | 13,866 | 0.026 | 0.001 | above all | 0.026 |
| 1,000 | 19 | followed | r | 11,111 | 13,866 | -0.189 | -0.029 | below all | -0.160 |
| 1,000 | 19 | followed | pairs | 11,111 | 13,866 | 3,885.0 | 280.6 | above all | 3,604.4 |
| 1,000 | 20 | whole | R | 16,414 | 26,139 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 20 | whole | r | 16,414 | 26,139 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 20 | whole | pairs | 16,414 | 26,139 | 5,831.0 | 774.7 | above all | 5,056.3 |
| 1,000 | 20 | followed | R | 11,114 | 13,870 | 0.026 | 0.000 | above all | 0.026 |
| 1,000 | 20 | followed | r | 11,114 | 13,870 | -0.189 | -0.030 | below all | -0.159 |
| 1,000 | 20 | followed | pairs | 11,114 | 13,870 | 3,885.0 | 283.0 | above all | 3,602.0 |
| 1,000 | 21 | whole | R | 16,415 | 26,144 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 21 | whole | r | 16,415 | 26,144 | -0.159 | -0.103 | below all | -0.055 |
| 1,000 | 21 | whole | pairs | 16,415 | 26,144 | 5,831.0 | 770.5 | above all | 5,060.5 |
| 1,000 | 21 | followed | R | 11,117 | 13,874 | 0.026 | 0.001 | above all | 0.026 |
| 1,000 | 21 | followed | r | 11,117 | 13,874 | -0.189 | -0.030 | below all | -0.159 |
| 1,000 | 21 | followed | pairs | 11,117 | 13,874 | 3,885.0 | 284.9 | above all | 3,600.1 |
| 1,000 | 22 | whole | R | 16,415 | 26,147 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 22 | whole | r | 16,415 | 26,147 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 22 | whole | pairs | 16,415 | 26,147 | 5,832.0 | 773.3 | above all | 5,058.7 |
| 1,000 | 22 | followed | R | 11,120 | 13,878 | 0.026 | 0.001 | above all | 0.026 |
| 1,000 | 22 | followed | r | 11,120 | 13,878 | -0.189 | -0.031 | below all | -0.158 |
| 1,000 | 22 | followed | pairs | 11,120 | 13,878 | 3,885.0 | 287.4 | above all | 3,597.6 |
| 1,000 | 23 | whole | R | 16,416 | 26,149 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 23 | whole | r | 16,416 | 26,149 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 23 | whole | pairs | 16,416 | 26,149 | 5,832.0 | 777.6 | above all | 5,054.4 |
| 1,000 | 23 | followed | R | 11,122 | 13,882 | 0.026 | 0.001 | above all | 0.026 |
| 1,000 | 23 | followed | r | 11,122 | 13,882 | -0.189 | -0.031 | below all | -0.158 |
| 1,000 | 23 | followed | pairs | 11,122 | 13,882 | 3,885.0 | 282.6 | above all | 3,602.4 |
| 1,000 | 24 | whole | R | 16,418 | 26,152 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 24 | whole | r | 16,418 | 26,152 | -0.159 | -0.103 | below all | -0.055 |
| 1,000 | 24 | whole | pairs | 16,418 | 26,152 | 5,832.0 | 779.0 | above all | 5,053.0 |
| 1,000 | 24 | followed | R | 11,124 | 13,885 | 0.026 | 0.001 | above all | 0.026 |
| 1,000 | 24 | followed | r | 11,124 | 13,885 | -0.189 | -0.029 | below all | -0.160 |
| 1,000 | 24 | followed | pairs | 11,124 | 13,885 | 3,885.0 | 294.3 | above all | 3,590.7 |
| 1,000 | 25 | whole | R | 16,420 | 26,157 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 25 | whole | r | 16,420 | 26,157 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 25 | whole | pairs | 16,420 | 26,157 | 5,832.0 | 771.2 | above all | 5,060.8 |
| 1,000 | 25 | followed | R | 11,127 | 13,889 | 0.026 | 0.000 | above all | 0.026 |
| 1,000 | 25 | followed | r | 11,127 | 13,889 | -0.189 | -0.030 | below all | -0.159 |
| 1,000 | 25 | followed | pairs | 11,127 | 13,889 | 3,885.0 | 279.6 | above all | 3,605.4 |
| 1,000 | 26 | whole | R | 16,420 | 26,160 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 26 | whole | r | 16,420 | 26,160 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 26 | whole | pairs | 16,420 | 26,160 | 5,834.0 | 777.1 | above all | 5,056.9 |
| 1,000 | 26 | followed | R | 11,130 | 13,893 | 0.026 | 0.001 | above all | 0.026 |
| 1,000 | 26 | followed | r | 11,130 | 13,893 | -0.189 | -0.030 | below all | -0.159 |
| 1,000 | 26 | followed | pairs | 11,130 | 13,893 | 3,885.0 | 282.2 | above all | 3,602.8 |
| 1,000 | 27 | whole | R | 16,421 | 26,162 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 27 | whole | r | 16,421 | 26,162 | -0.159 | -0.104 | below all | -0.055 |
| 1,000 | 27 | whole | pairs | 16,421 | 26,162 | 5,834.0 | 778.4 | above all | 5,055.6 |
| 1,000 | 27 | followed | R | 11,132 | 13,897 | 0.026 | 0.000 | above all | 0.026 |
| 1,000 | 27 | followed | r | 11,132 | 13,897 | -0.189 | -0.030 | below all | -0.159 |
| 1,000 | 27 | followed | pairs | 11,132 | 13,897 | 3,885.0 | 289.8 | above all | 3,595.2 |
| 1,000 | 28 | whole | R | 16,423 | 26,165 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 28 | whole | r | 16,423 | 26,165 | -0.159 | -0.103 | below all | -0.055 |
| 1,000 | 28 | whole | pairs | 16,423 | 26,165 | 5,834.0 | 775.4 | above all | 5,058.6 |
| 1,000 | 28 | followed | R | 11,134 | 13,900 | 0.026 | 0.001 | above all | 0.026 |
| 1,000 | 28 | followed | r | 11,134 | 13,900 | -0.189 | -0.030 | below all | -0.159 |
| 1,000 | 28 | followed | pairs | 11,134 | 13,900 | 3,885.0 | 286.7 | above all | 3,598.3 |
| 1,000 | 29 | whole | R | 16,426 | 26,168 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 29 | whole | r | 16,426 | 26,168 | -0.159 | -0.103 | below all | -0.055 |
| 1,000 | 29 | whole | pairs | 16,426 | 26,168 | 5,834.0 | 768.7 | above all | 5,065.3 |
| 1,000 | 29 | followed | R | 11,136 | 13,902 | 0.026 | 0.001 | above all | 0.026 |
| 1,000 | 29 | followed | r | 11,136 | 13,902 | -0.189 | -0.030 | below all | -0.160 |
| 1,000 | 29 | followed | pairs | 11,136 | 13,902 | 3,885.0 | 283.2 | above all | 3,601.8 |
| 1,000 | 30 | whole | R | 16,426 | 26,171 | 0.015 | 0.000 | above all | 0.014 |
| 1,000 | 30 | whole | r | 16,426 | 26,171 | -0.158 | -0.103 | below all | -0.055 |
| 1,000 | 30 | whole | pairs | 16,426 | 26,171 | 5,835.0 | 768.0 | above all | 5,067.0 |
| 1,000 | 30 | followed | R | 11,139 | 13,907 | 0.026 | 0.001 | above all | 0.026 |
| 1,000 | 30 | followed | r | 11,139 | 13,907 | -0.189 | -0.030 | below all | -0.159 |
| 1,000 | 30 | followed | pairs | 11,139 | 13,907 | 3,886.0 | 288.0 | above all | 3,598.0 |

## Extension: later activity a review queue fixed at T_0 could cover

| network | T_0_hours | candidates | later_transfers | n | rule | share_transfers | share_usd | share_transfers_payer_or_receiver |
|---|---|---|---|---|---|---|---|---|
| binance_eth | 6 | 37 | 11,225 | 37 | every candidate | 6.0% | 52.0% | 10.5% |
| binance_eth | 6 | 37 | 11,225 | 10 | k_out | 4.4% | 3.8% | 8.6% |
| binance_eth | 6 | 37 | 11,225 | 10 | k_in | 4.6% | 39.0% | 9.0% |
| binance_eth | 6 | 37 | 11,225 | 10 | s_out | 4.3% | 4.4% | 8.5% |
| binance_eth | 6 | 37 | 11,225 | 10 | s_in | 4.6% | 42.5% | 9.0% |
| binance_eth | 6 | 37 | 11,225 | 10 | c_i^B | 4.4% | 3.9% | 8.6% |
| binance_eth | 6 | 37 | 11,225 | 10 | pr_i | 4.6% | 46.2% | 9.1% |
| binance_eth | 6 | 37 | 11,225 | 10 | random choice (mean of 100) | 1.9% | 14.2% | 3.3% |
| binance_eth | 24 | 283 | 9,938 | 283 | every candidate | 1.0% | 51.0% | 1.5% |
| binance_eth | 24 | 283 | 9,938 | 10 | k_out | 0.4% | 1.1% | 0.5% |
| binance_eth | 24 | 283 | 9,938 | 10 | k_in | 0.6% | 41.9% | 0.9% |
| binance_eth | 24 | 283 | 9,938 | 10 | s_out | 0.3% | 2.1% | 0.3% |
| binance_eth | 24 | 283 | 9,938 | 10 | s_in | 0.6% | 43.2% | 0.9% |
| binance_eth | 24 | 283 | 9,938 | 10 | c_i^B | 0.3% | 2.1% | 0.3% |
| binance_eth | 24 | 283 | 9,938 | 10 | pr_i | 0.6% | 43.2% | 0.9% |
| binance_eth | 24 | 283 | 9,938 | 10 | random choice (mean of 100) | 0.0% | 1.2% | 0.0% |
| binance_eth | 24 | 283 | 9,938 | 50 | k_out | 0.5% | 2.2% | 0.6% |
| binance_eth | 24 | 283 | 9,938 | 50 | k_in | 0.7% | 50.7% | 1.2% |
| binance_eth | 24 | 283 | 9,938 | 50 | s_out | 0.5% | 2.2% | 0.6% |
| binance_eth | 24 | 283 | 9,938 | 50 | s_in | 1.0% | 51.0% | 1.5% |
| binance_eth | 24 | 283 | 9,938 | 50 | c_i^B | 0.5% | 2.2% | 0.6% |
| binance_eth | 24 | 283 | 9,938 | 50 | pr_i | 0.7% | 50.7% | 1.1% |
| binance_eth | 24 | 283 | 9,938 | 50 | random choice (mean of 100) | 0.2% | 8.5% | 0.3% |
| binance_eth | 24 | 283 | 9,938 | 100 | k_out | 0.5% | 2.2% | 0.6% |
| binance_eth | 24 | 283 | 9,938 | 100 | k_in | 0.7% | 50.7% | 1.2% |
| binance_eth | 24 | 283 | 9,938 | 100 | s_out | 0.5% | 2.2% | 0.6% |
| binance_eth | 24 | 283 | 9,938 | 100 | s_in | 1.0% | 51.0% | 1.5% |
| binance_eth | 24 | 283 | 9,938 | 100 | c_i^B | 0.5% | 2.2% | 0.6% |
| binance_eth | 24 | 283 | 9,938 | 100 | pr_i | 0.7% | 50.7% | 1.1% |
| binance_eth | 24 | 283 | 9,938 | 100 | random choice (mean of 100) | 0.3% | 15.9% | 0.5% |
| binance_eth | 72 | 669 | 9,338 | 669 | every candidate | 0.7% | 54.6% | 0.9% |
| binance_eth | 72 | 669 | 9,338 | 10 | k_out | 0.0% | 0.3% | 0.0% |
| binance_eth | 72 | 669 | 9,338 | 10 | k_in | 0.4% | 43.1% | 0.6% |
| binance_eth | 72 | 669 | 9,338 | 10 | s_out | 0.0% | 1.4% | 0.0% |
| binance_eth | 72 | 669 | 9,338 | 10 | s_in | 0.4% | 44.6% | 0.6% |
| binance_eth | 72 | 669 | 9,338 | 10 | c_i^B | 0.0% | 1.4% | 0.0% |
| binance_eth | 72 | 669 | 9,338 | 10 | pr_i | 0.4% | 44.6% | 0.6% |
| binance_eth | 72 | 669 | 9,338 | 10 | random choice (mean of 100) | 0.0% | 0.9% | 0.0% |
| binance_eth | 72 | 669 | 9,338 | 50 | k_out | 0.0% | 1.4% | 0.0% |
| binance_eth | 72 | 669 | 9,338 | 50 | k_in | 0.6% | 54.4% | 0.8% |
| binance_eth | 72 | 669 | 9,338 | 50 | s_out | 0.0% | 1.4% | 0.0% |
| binance_eth | 72 | 669 | 9,338 | 50 | s_in | 0.6% | 52.6% | 0.8% |
| binance_eth | 72 | 669 | 9,338 | 50 | c_i^B | 0.0% | 1.4% | 0.0% |
| binance_eth | 72 | 669 | 9,338 | 50 | pr_i | 0.5% | 52.4% | 0.7% |
| binance_eth | 72 | 669 | 9,338 | 50 | random choice (mean of 100) | 0.0% | 4.4% | 0.1% |
| binance_eth | 72 | 669 | 9,338 | 100 | k_out | 0.2% | 17.8% | 0.3% |
| binance_eth | 72 | 669 | 9,338 | 100 | k_in | 0.6% | 54.4% | 0.8% |
| binance_eth | 72 | 669 | 9,338 | 100 | s_out | 0.2% | 17.8% | 0.3% |
| binance_eth | 72 | 669 | 9,338 | 100 | s_in | 0.7% | 54.6% | 0.9% |
| binance_eth | 72 | 669 | 9,338 | 100 | c_i^B | 0.2% | 17.8% | 0.3% |
| binance_eth | 72 | 669 | 9,338 | 100 | pr_i | 0.5% | 52.4% | 0.7% |
| binance_eth | 72 | 669 | 9,338 | 100 | random choice (mean of 100) | 0.1% | 8.1% | 0.1% |
| binance_eth | 72 | 669 | 9,338 | 500 | k_out | 0.6% | 50.4% | 0.8% |
| binance_eth | 72 | 669 | 9,338 | 500 | k_in | 0.7% | 54.6% | 0.9% |
| binance_eth | 72 | 669 | 9,338 | 500 | s_out | 0.6% | 50.4% | 0.8% |
| binance_eth | 72 | 669 | 9,338 | 500 | s_in | 0.7% | 54.6% | 0.9% |
| binance_eth | 72 | 669 | 9,338 | 500 | c_i^B | 0.6% | 50.4% | 0.8% |
| binance_eth | 72 | 669 | 9,338 | 500 | pr_i | 0.7% | 54.6% | 0.9% |
| binance_eth | 72 | 669 | 9,338 | 500 | random choice (mean of 100) | 0.5% | 41.4% | 0.7% |
| binance_tron | 6 | 5 | 27,364 | 5 | every candidate | 4.1% | 30.2% | 4.1% |
| binance_tron | 24 | 1,282 | 21,831 | 1,282 | every candidate | 13.8% | 42.2% | 18.9% |
| binance_tron | 24 | 1,282 | 21,831 | 10 | k_out | 9.2% | 21.4% | 9.6% |
| binance_tron | 24 | 1,282 | 21,831 | 10 | k_in | 0.0% | 0.0% | 3.6% |
| binance_tron | 24 | 1,282 | 21,831 | 10 | s_out | 5.2% | 19.6% | 5.6% |
| binance_tron | 24 | 1,282 | 21,831 | 10 | s_in | 3.6% | 35.6% | 3.6% |
| binance_tron | 24 | 1,282 | 21,831 | 10 | c_i^B | 7.5% | 21.2% | 7.9% |
| binance_tron | 24 | 1,282 | 21,831 | 10 | pr_i | 0.0% | 0.0% | 3.6% |
| binance_tron | 24 | 1,282 | 21,831 | 10 | random choice (mean of 100) | 0.1% | 0.3% | 0.2% |
| binance_tron | 24 | 1,282 | 21,831 | 50 | k_out | 9.6% | 22.8% | 10.0% |
| binance_tron | 24 | 1,282 | 21,831 | 50 | k_in | 1.5% | 0.6% | 5.5% |
| binance_tron | 24 | 1,282 | 21,831 | 50 | s_out | 6.1% | 22.4% | 6.5% |
| binance_tron | 24 | 1,282 | 21,831 | 50 | s_in | 6.1% | 39.3% | 6.4% |
| binance_tron | 24 | 1,282 | 21,831 | 50 | c_i^B | 9.7% | 22.9% | 10.1% |
| binance_tron | 24 | 1,282 | 21,831 | 50 | pr_i | 5.1% | 19.2% | 9.1% |
| binance_tron | 24 | 1,282 | 21,831 | 50 | random choice (mean of 100) | 0.5% | 1.4% | 0.8% |
| binance_tron | 24 | 1,282 | 21,831 | 100 | k_out | 9.9% | 23.0% | 10.4% |
| binance_tron | 24 | 1,282 | 21,831 | 100 | k_in | 1.8% | 0.7% | 6.4% |
| binance_tron | 24 | 1,282 | 21,831 | 100 | s_out | 7.7% | 22.9% | 8.1% |
| binance_tron | 24 | 1,282 | 21,831 | 100 | s_in | 7.7% | 39.9% | 8.1% |
| binance_tron | 24 | 1,282 | 21,831 | 100 | c_i^B | 9.7% | 23.0% | 10.1% |
| binance_tron | 24 | 1,282 | 21,831 | 100 | pr_i | 5.7% | 19.7% | 10.3% |
| binance_tron | 24 | 1,282 | 21,831 | 100 | random choice (mean of 100) | 1.0% | 2.8% | 1.6% |
| binance_tron | 24 | 1,282 | 21,831 | 500 | k_out | 11.4% | 23.8% | 11.9% |
| binance_tron | 24 | 1,282 | 21,831 | 500 | k_in | 11.0% | 23.9% | 16.2% |
| binance_tron | 24 | 1,282 | 21,831 | 500 | s_out | 12.2% | 24.1% | 12.7% |
| binance_tron | 24 | 1,282 | 21,831 | 500 | s_in | 12.8% | 41.9% | 13.3% |
| binance_tron | 24 | 1,282 | 21,831 | 500 | c_i^B | 11.2% | 23.7% | 11.7% |
| binance_tron | 24 | 1,282 | 21,831 | 500 | pr_i | 8.0% | 38.0% | 13.3% |
| binance_tron | 24 | 1,282 | 21,831 | 500 | random choice (mean of 100) | 5.7% | 18.0% | 8.3% |
| binance_tron | 72 | 5,287 | 8,878 | 5,287 | every candidate | 3.7% | 3.2% | 4.3% |
| binance_tron | 72 | 5,287 | 8,878 | 10 | k_out | 0.4% | 0.2% | 0.4% |
| binance_tron | 72 | 5,287 | 8,878 | 10 | k_in | 0.3% | 0.2% | 0.5% |
| binance_tron | 72 | 5,287 | 8,878 | 10 | s_out | 0.0% | 0.4% | 0.0% |
| binance_tron | 72 | 5,287 | 8,878 | 10 | s_in | 0.0% | 0.4% | 0.0% |
| binance_tron | 72 | 5,287 | 8,878 | 10 | c_i^B | 0.4% | 0.2% | 0.4% |
| binance_tron | 72 | 5,287 | 8,878 | 10 | pr_i | 0.4% | 0.2% | 0.6% |
| binance_tron | 72 | 5,287 | 8,878 | 10 | random choice (mean of 100) | 0.0% | 0.0% | 0.0% |
| binance_tron | 72 | 5,287 | 8,878 | 50 | k_out | 0.7% | 1.6% | 0.7% |
| binance_tron | 72 | 5,287 | 8,878 | 50 | k_in | 0.3% | 0.2% | 0.6% |
| binance_tron | 72 | 5,287 | 8,878 | 50 | s_out | 1.0% | 2.0% | 1.1% |
| binance_tron | 72 | 5,287 | 8,878 | 50 | s_in | 1.0% | 2.0% | 1.1% |
| binance_tron | 72 | 5,287 | 8,878 | 50 | c_i^B | 0.7% | 1.2% | 0.7% |
| binance_tron | 72 | 5,287 | 8,878 | 50 | pr_i | 0.4% | 0.2% | 0.7% |
| binance_tron | 72 | 5,287 | 8,878 | 50 | random choice (mean of 100) | 0.0% | 0.0% | 0.1% |
| binance_tron | 72 | 5,287 | 8,878 | 100 | k_out | 0.7% | 1.6% | 0.7% |
| binance_tron | 72 | 5,287 | 8,878 | 100 | k_in | 0.6% | 1.1% | 0.9% |
| binance_tron | 72 | 5,287 | 8,878 | 100 | s_out | 1.1% | 2.0% | 1.1% |
| binance_tron | 72 | 5,287 | 8,878 | 100 | s_in | 1.1% | 2.0% | 1.1% |
| binance_tron | 72 | 5,287 | 8,878 | 100 | c_i^B | 0.8% | 1.3% | 0.8% |
| binance_tron | 72 | 5,287 | 8,878 | 100 | pr_i | 0.6% | 1.1% | 0.9% |
| binance_tron | 72 | 5,287 | 8,878 | 100 | random choice (mean of 100) | 0.1% | 0.1% | 0.1% |
| binance_tron | 72 | 5,287 | 8,878 | 500 | k_out | 1.5% | 2.2% | 1.5% |
| binance_tron | 72 | 5,287 | 8,878 | 500 | k_in | 1.3% | 2.1% | 1.9% |
| binance_tron | 72 | 5,287 | 8,878 | 500 | s_out | 1.7% | 2.4% | 1.7% |
| binance_tron | 72 | 5,287 | 8,878 | 500 | s_in | 1.7% | 2.4% | 1.7% |
| binance_tron | 72 | 5,287 | 8,878 | 500 | c_i^B | 1.2% | 1.9% | 1.2% |
| binance_tron | 72 | 5,287 | 8,878 | 500 | pr_i | 0.9% | 1.3% | 1.4% |
| binance_tron | 72 | 5,287 | 8,878 | 500 | random choice (mean of 100) | 0.4% | 0.4% | 0.5% |
| bybit | 6 | 53 | 24,860 | 53 | every candidate | 17.7% | 32.7% | 17.8% |
| bybit | 6 | 53 | 24,860 | 10 | k_out | 2.1% | 5.5% | 2.1% |
| bybit | 6 | 53 | 24,860 | 10 | k_in | 2.7% | 6.1% | 2.7% |
| bybit | 6 | 53 | 24,860 | 10 | s_out | 2.1% | 5.5% | 2.1% |
| bybit | 6 | 53 | 24,860 | 10 | s_in | 2.8% | 6.0% | 2.8% |
| bybit | 6 | 53 | 24,860 | 10 | c_i^B | 2.6% | 6.1% | 2.6% |
| bybit | 6 | 53 | 24,860 | 10 | pr_i | 2.2% | 6.0% | 2.2% |
| bybit | 6 | 53 | 24,860 | 10 | random choice (mean of 100) | 3.3% | 6.2% | 3.4% |
| bybit | 6 | 53 | 24,860 | 50 | k_out | 16.6% | 30.8% | 16.6% |
| bybit | 6 | 53 | 24,860 | 50 | k_in | 17.3% | 31.4% | 17.4% |
| bybit | 6 | 53 | 24,860 | 50 | s_out | 16.6% | 30.8% | 16.6% |
| bybit | 6 | 53 | 24,860 | 50 | s_in | 17.3% | 31.4% | 17.4% |
| bybit | 6 | 53 | 24,860 | 50 | c_i^B | 16.6% | 30.8% | 16.6% |
| bybit | 6 | 53 | 24,860 | 50 | pr_i | 17.3% | 31.4% | 17.4% |
| bybit | 6 | 53 | 24,860 | 50 | random choice (mean of 100) | 16.7% | 30.9% | 16.8% |
| bybit | 24 | 136 | 24,764 | 136 | every candidate | 19.1% | 32.7% | 19.2% |
| bybit | 24 | 136 | 24,764 | 10 | k_out | 0.6% | 1.2% | 0.7% |
| bybit | 24 | 136 | 24,764 | 10 | k_in | 3.1% | 5.6% | 3.1% |
| bybit | 24 | 136 | 24,764 | 10 | s_out | 0.7% | 1.3% | 0.7% |
| bybit | 24 | 136 | 24,764 | 10 | s_in | 2.8% | 4.9% | 2.9% |
| bybit | 24 | 136 | 24,764 | 10 | c_i^B | 0.6% | 1.2% | 0.6% |
| bybit | 24 | 136 | 24,764 | 10 | pr_i | 0.4% | 1.0% | 0.5% |
| bybit | 24 | 136 | 24,764 | 10 | random choice (mean of 100) | 1.5% | 2.5% | 1.6% |
| bybit | 24 | 136 | 24,764 | 50 | k_out | 4.1% | 5.8% | 5.0% |
| bybit | 24 | 136 | 24,764 | 50 | k_in | 15.9% | 27.9% | 15.9% |
| bybit | 24 | 136 | 24,764 | 50 | s_out | 4.1% | 5.8% | 5.0% |
| bybit | 24 | 136 | 24,764 | 50 | s_in | 17.1% | 30.5% | 17.1% |
| bybit | 24 | 136 | 24,764 | 50 | c_i^B | 4.3% | 6.3% | 5.2% |
| bybit | 24 | 136 | 24,764 | 50 | pr_i | 6.6% | 13.6% | 6.7% |
| bybit | 24 | 136 | 24,764 | 50 | random choice (mean of 100) | 7.1% | 12.1% | 7.4% |
| bybit | 24 | 136 | 24,764 | 100 | k_out | 14.5% | 24.2% | 14.8% |
| bybit | 24 | 136 | 24,764 | 100 | k_in | 18.3% | 31.2% | 18.3% |
| bybit | 24 | 136 | 24,764 | 100 | s_out | 14.5% | 24.2% | 14.8% |
| bybit | 24 | 136 | 24,764 | 100 | s_in | 18.1% | 32.2% | 18.2% |
| bybit | 24 | 136 | 24,764 | 100 | c_i^B | 14.5% | 24.2% | 14.8% |
| bybit | 24 | 136 | 24,764 | 100 | pr_i | 7.8% | 14.3% | 8.6% |
| bybit | 24 | 136 | 24,764 | 100 | random choice (mean of 100) | 14.1% | 24.1% | 14.3% |
| bybit | 72 | 2,316 | 19,703 | 2,316 | every candidate | 22.4% | 34.2% | 22.9% |
| bybit | 72 | 2,316 | 19,703 | 10 | k_out | 0.2% | 0.2% | 0.2% |
| bybit | 72 | 2,316 | 19,703 | 10 | k_in | 0.1% | 0.1% | 0.2% |
| bybit | 72 | 2,316 | 19,703 | 10 | s_out | 0.3% | 0.7% | 0.3% |
| bybit | 72 | 2,316 | 19,703 | 10 | s_in | 1.1% | 2.1% | 1.1% |
| bybit | 72 | 2,316 | 19,703 | 10 | c_i^B | 0.1% | 0.1% | 0.2% |
| bybit | 72 | 2,316 | 19,703 | 10 | pr_i | 0.0% | 0.0% | 0.1% |
| bybit | 72 | 2,316 | 19,703 | 10 | random choice (mean of 100) | 0.1% | 0.2% | 0.2% |
| bybit | 72 | 2,316 | 19,703 | 50 | k_out | 2.5% | 2.1% | 3.6% |
| bybit | 72 | 2,316 | 19,703 | 50 | k_in | 2.0% | 1.6% | 3.5% |
| bybit | 72 | 2,316 | 19,703 | 50 | s_out | 2.6% | 2.3% | 3.9% |
| bybit | 72 | 2,316 | 19,703 | 50 | s_in | 17.4% | 30.0% | 17.4% |
| bybit | 72 | 2,316 | 19,703 | 50 | c_i^B | 2.9% | 2.2% | 4.3% |
| bybit | 72 | 2,316 | 19,703 | 50 | pr_i | 0.5% | 0.8% | 0.7% |
| bybit | 72 | 2,316 | 19,703 | 50 | random choice (mean of 100) | 0.4% | 0.7% | 0.5% |
| bybit | 72 | 2,316 | 19,703 | 100 | k_out | 3.1% | 2.4% | 4.5% |
| bybit | 72 | 2,316 | 19,703 | 100 | k_in | 3.7% | 4.1% | 5.2% |
| bybit | 72 | 2,316 | 19,703 | 100 | s_out | 2.8% | 2.5% | 4.3% |
| bybit | 72 | 2,316 | 19,703 | 100 | s_in | 20.9% | 33.6% | 21.3% |
| bybit | 72 | 2,316 | 19,703 | 100 | c_i^B | 2.9% | 2.3% | 4.4% |
| bybit | 72 | 2,316 | 19,703 | 100 | pr_i | 0.8% | 1.0% | 1.1% |
| bybit | 72 | 2,316 | 19,703 | 100 | random choice (mean of 100) | 0.9% | 1.3% | 1.0% |
| bybit | 72 | 2,316 | 19,703 | 500 | k_out | 3.8% | 2.9% | 5.5% |
| bybit | 72 | 2,316 | 19,703 | 500 | k_in | 19.3% | 29.7% | 19.9% |
| bybit | 72 | 2,316 | 19,703 | 500 | s_out | 4.1% | 2.9% | 5.9% |
| bybit | 72 | 2,316 | 19,703 | 500 | s_in | 21.8% | 34.0% | 22.3% |
| bybit | 72 | 2,316 | 19,703 | 500 | c_i^B | 3.7% | 2.7% | 5.4% |
| bybit | 72 | 2,316 | 19,703 | 500 | pr_i | 5.9% | 11.0% | 6.5% |
| bybit | 72 | 2,316 | 19,703 | 500 | random choice (mean of 100) | 4.7% | 7.2% | 5.1% |
