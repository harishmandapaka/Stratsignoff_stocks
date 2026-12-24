# Candlestick pattern book

This page is the reference for the pattern book of stratsignoff. The book is a knowledge graph of 108 candlestick and price-action patterns in 16 families. The command `stratsignoff candles scan` finds all of them in daily prices.

The command `stratsignoff candles export --out docs` makes this page from the file `src/stratsignoff/data/candle_patterns.json`. Do not edit this page. Edit the JSON file and export again.

> **Note:** A pattern is context, not a forecast. Measure each pattern on your own prices with `stratsignoff candles stats` before you use it.

## Contents

- [How to read a pattern card](#how-to-read-a-pattern-card)
- [Terms in the rules](#terms-in-the-rules)
- [Parts of a candle and features](#parts-of-a-candle-and-features)
- [Links between patterns](#links-between-patterns)
- [All patterns on one sheet](#all-patterns-on-one-sheet)
- [Basic candles](#basic-candles) (4)
- [Marubozu and belt hold](#marubozu-and-belt-hold) (8)
- [Spinning tops](#spinning-tops) (4)
- [Doji](#doji) (9)
- [Hammer and shooting star](#hammer-and-shooting-star) (5)
- [Engulfing](#engulfing) (6)
- [Harami](#harami) (7)
- [Piercing and neck lines](#piercing-and-neck-lines) (7)
- [Kickers and line pairs](#kickers-and-line-pairs) (6)
- [Tweezers and matching prices](#tweezers-and-matching-prices) (6)
- [Stars](#stars) (10)
- [Three-candle runs](#three-candle-runs) (11)
- [Three methods and holds](#three-methods-and-holds) (3)
- [Windows and gaps](#windows-and-gaps) (10)
- [Long reversals](#long-reversals) (4)
- [Price-action setups](#price-action-setups) (8)
- [References](#references)

## How to read a pattern card

- The grey candles before the pattern show the prior trend.
- A green candle closes higher than it opens. A red candle closes lower than it opens.
- The arrow shows the direction of the signal. A two-way arrow shows a neutral pattern.
- **Signal** is the direction and the kind of the pattern.
- **Role** is `signal` or `shape`. A shape describes one candle without a trend. The scan shows shapes for the last candle only.
- **Prior trend** is the trend at the bar before the first candle of the pattern.

## Terms in the rules

| Term | Description (default value) |
| --- | --- |
| Average body | The average body of the 10 bars before the candle. |
| Average range | The average high-low range of the 10 bars before the candle. |
| Long body | The body is at least 1.2 times the average body. |
| Short body | The body is at most 0.6 times the average body. |
| Doji | The body is at most 10% of the range of the candle. |
| No shadow | The shadow is at most 5% of the range of the candle. |
| Same price | The two prices differ by at most 5% of the average range before the last candle. |
| Gap | The two price ranges in the rule do not overlap. |
| Prior trend up | The close is higher than its 10-bar average and higher than the close 5 bars before. |
| Prior trend down | The close is lower than its 10-bar average and lower than the close 5 bars before. |

To change a value, give a `CandleRules` object to the Python API.

## Parts of a candle and features

| Concept | Group | Description | Patterns |
| --- | --- | --- | --- |
| Open | anatomy | The first price of the period. | 106 |
| High | anatomy | The highest price of the period. | 78 |
| Low | anatomy | The lowest price of the period. | 77 |
| Close | anatomy | The last price of the period. | 108 |
| Real body | anatomy | The part between the open and the close. Green when the close is higher than the open, red when it is lower. | 102 |
| Upper shadow | anatomy | The line from the top of the body to the high. | 20 |
| Lower shadow | anatomy | The line from the bottom of the body to the low. | 19 |
| Range | anatomy | The distance from the low to the high. | 44 |
| Long body | feature | A body that is long compared with the recent bodies. | 45 |
| Short body | feature | A body that is short compared with the recent bodies or with the range. | 12 |
| Doji body | feature | The open and the close are at the same price, or almost. | 19 |
| No upper shadow | feature | The body ends at the high. | 8 |
| No lower shadow | feature | The body ends at the low. | 7 |
| Long upper shadow | feature | Buyers lifted the price, but it fell back. | 12 |
| Long lower shadow | feature | Sellers pushed the price down, but it came back. | 12 |
| Gap | feature | No overlap between two candles or between two bodies. | 20 |
| Engulf | feature | A body or a range covers the body or the range of the candle before it. | 13 |
| Inside | feature | A body or a range sits inside the body or the range of the candle before it. | 13 |
| Same price | feature | Two candles share a price: the same low, high, open or close. | 15 |
| Midpoint | feature | An open or a close that passes the middle of the body before it. | 9 |
| Three in a row | feature | Three candles of the same color that move in one direction. | 9 |
| Star | feature | A small body that gaps away from a long body. | 10 |
| Confirmation candle | feature | A last candle that closes in the direction of the signal. | 4 |
| False break | feature | The price breaks one side of a small range and then closes past the other side. | 2 |
| Breakout | feature | A close that passes a recent high or low. | 4 |

## Links between patterns

| Link | Description | Links |
| --- | --- | --- |
| opposite | The mirror pattern. Its signal is the opposite signal, if the pattern has one. | 42 |
| same shape | The same candles. The prior trend sets the signal. | 4 |
| variant of | A stricter form of the linked pattern. | 28 |
| contains | The pattern ends with the linked pattern. The scan shows only the larger pattern. | 8 |
| confirms | The linked pattern plus one candle that confirms it. | 4 |
| builds on | The pattern starts from the linked pattern. | 12 |
| similar to | A related shape or signal. | 44 |

When two matches end on the same bar, the scanner keeps the more specific match. A `variant of` link or a `contains` link sets which match is more specific.

## All patterns on one sheet

![All patterns of the pattern book](patterns/cheat-sheet.svg)

## Basic candles

Long and short candles. They show the force of one session.

```mermaid
flowchart LR
  long_green_candle["Long Green Candle"]
  long_red_candle["Long Red Candle"]
  short_green_candle["Short Green Candle"]
  short_red_candle["Short Red Candle"]
  green_marubozu["Green Marubozu"]
  red_marubozu["Red Marubozu"]
  bullish_closing_marubozu["Bullish Closing Marubozu"]
  bearish_closing_marubozu["Bearish Closing Marubozu"]
  bullish_opening_marubozu["Bullish Opening Marubozu"]
  bearish_opening_marubozu["Bearish Opening Marubozu"]
  long_green_candle <-->|opposite| long_red_candle
  green_marubozu -->|variant of| long_green_candle
  red_marubozu -->|variant of| long_red_candle
  bullish_closing_marubozu -->|variant of| long_green_candle
  bearish_closing_marubozu -->|variant of| long_red_candle
  bullish_opening_marubozu -->|variant of| long_green_candle
  bearish_opening_marubozu -->|variant of| long_red_candle
  short_green_candle -. similar .- short_red_candle
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class long_green_candle bull
  class long_red_candle bear
  class short_green_candle,short_red_candle flat
  class green_marubozu,red_marubozu,bullish_closing_marubozu,bearish_closing_marubozu,bullish_opening_marubozu,bearish_opening_marubozu other
```

### Long Green Candle

![Long Green Candle](patterns/long_green_candle.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish momentum | 1 | any | shape | `CDLLONGLINE` |

A green candle with a long body. Buyers kept control for most of the session.

**Rules**

1. The candle is green with a long body.
2. The body is at least 60% of the range.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Long White Candle, Long Line (bullish)

**Links**

- opposite: [Long Red Candle](#long-red-candle)
- stricter form: [Bullish Closing Marubozu](#bullish-closing-marubozu)
- stricter form: [Bullish Opening Marubozu](#bullish-opening-marubozu)
- stricter form: [Green Marubozu](#green-marubozu)

### Long Red Candle

![Long Red Candle](patterns/long_red_candle.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish momentum | 1 | any | shape | `CDLLONGLINE` |

A red candle with a long body. Sellers kept control for most of the session.

**Rules**

1. The candle is red with a long body.
2. The body is at least 60% of the range.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Long Black Candle, Long Line (bearish)

**Links**

- opposite: [Long Green Candle](#long-green-candle)
- stricter form: [Bearish Closing Marubozu](#bearish-closing-marubozu)
- stricter form: [Bearish Opening Marubozu](#bearish-opening-marubozu)
- stricter form: [Red Marubozu](#red-marubozu)

### Short Green Candle

![Short Green Candle](patterns/short_green_candle.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 1 | any | shape | `CDLSHORTLINE` |

A green candle with a short body. The price moved little, so the market is quiet.

**Rules**

1. The candle is green with a short body.
2. The body is at least 50% of the range.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Other names:** Short White Candle, Short Line (bullish)

**Links**

- similar to: [Short Red Candle](#short-red-candle)

### Short Red Candle

![Short Red Candle](patterns/short_red_candle.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 1 | any | shape | `CDLSHORTLINE` |

A red candle with a short body. The price moved little, so the market is quiet.

**Rules**

1. The candle is red with a short body.
2. The body is at least 50% of the range.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Other names:** Short Black Candle, Short Line (bearish)

**Links**

- similar to: [Short Green Candle](#short-green-candle)

## Marubozu and belt hold

Long candles with no shadow at one end or at both ends.

```mermaid
flowchart LR
  long_green_candle["Long Green Candle"]
  long_red_candle["Long Red Candle"]
  green_marubozu["Green Marubozu"]
  red_marubozu["Red Marubozu"]
  bullish_closing_marubozu["Bullish Closing Marubozu"]
  bearish_closing_marubozu["Bearish Closing Marubozu"]
  bullish_opening_marubozu["Bullish Opening Marubozu"]
  bearish_opening_marubozu["Bearish Opening Marubozu"]
  bullish_belt_hold["Bullish Belt Hold"]
  bearish_belt_hold["Bearish Belt Hold"]
  green_marubozu <-->|opposite| red_marubozu
  bullish_closing_marubozu <-->|opposite| bearish_closing_marubozu
  bullish_opening_marubozu <-->|opposite| bearish_opening_marubozu
  bullish_belt_hold <-->|opposite| bearish_belt_hold
  green_marubozu -->|variant of| long_green_candle
  red_marubozu -->|variant of| long_red_candle
  bullish_closing_marubozu -->|variant of| long_green_candle
  bearish_closing_marubozu -->|variant of| long_red_candle
  bullish_opening_marubozu -->|variant of| long_green_candle
  bearish_opening_marubozu -->|variant of| long_red_candle
  bullish_belt_hold -->|variant of| bullish_opening_marubozu
  bearish_belt_hold -->|variant of| bearish_opening_marubozu
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class green_marubozu,bullish_closing_marubozu,bullish_opening_marubozu,bullish_belt_hold bull
  class red_marubozu,bearish_closing_marubozu,bearish_opening_marubozu,bearish_belt_hold bear
  class long_green_candle,long_red_candle other
```

### Green Marubozu

![Green Marubozu](patterns/green_marubozu.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish momentum | 1 | any | shape | `CDLMARUBOZU` |

A long green candle with no shadows. The session opened at the low and closed at the high, so buyers had full control.

**Rules**

1. The candle is green with a long body.
2. It has no upper shadow and no lower shadow.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** White Marubozu, Bullish Marubozu

**Links**

- opposite: [Red Marubozu](#red-marubozu)
- variant of: [Long Green Candle](#long-green-candle)

### Red Marubozu

![Red Marubozu](patterns/red_marubozu.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish momentum | 1 | any | shape | `CDLMARUBOZU` |

A long red candle with no shadows. The session opened at the high and closed at the low, so sellers had full control.

**Rules**

1. The candle is red with a long body.
2. It has no upper shadow and no lower shadow.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Black Marubozu, Bearish Marubozu

**Links**

- opposite: [Green Marubozu](#green-marubozu)
- variant of: [Long Red Candle](#long-red-candle)

### Bullish Closing Marubozu

![Bullish Closing Marubozu](patterns/bullish_closing_marubozu.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish momentum | 1 | any | shape | `CDLCLOSINGMARUBOZU` |

A long green candle that closes at the high. Buyers stayed strong until the close.

**Rules**

1. The candle is green with a long body.
2. It has no upper shadow.
3. It has a lower shadow.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** White Closing Marubozu

**Links**

- opposite: [Bearish Closing Marubozu](#bearish-closing-marubozu)
- variant of: [Long Green Candle](#long-green-candle)

### Bearish Closing Marubozu

![Bearish Closing Marubozu](patterns/bearish_closing_marubozu.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish momentum | 1 | any | shape | `CDLCLOSINGMARUBOZU` |

A long red candle that closes at the low. Sellers stayed strong until the close.

**Rules**

1. The candle is red with a long body.
2. It has no lower shadow.
3. It has an upper shadow.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Black Closing Marubozu

**Links**

- opposite: [Bullish Closing Marubozu](#bullish-closing-marubozu)
- variant of: [Long Red Candle](#long-red-candle)

### Bullish Opening Marubozu

![Bullish Opening Marubozu](patterns/bullish_opening_marubozu.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish momentum | 1 | any | shape | - |

A long green candle that opens at the low. Buyers took control at the open.

**Rules**

1. The candle is green with a long body.
2. It has no lower shadow.
3. It has an upper shadow.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** White Opening Marubozu

**Links**

- opposite: [Bearish Opening Marubozu](#bearish-opening-marubozu)
- variant of: [Long Green Candle](#long-green-candle)
- stricter form: [Bullish Belt Hold](#bullish-belt-hold)

### Bearish Opening Marubozu

![Bearish Opening Marubozu](patterns/bearish_opening_marubozu.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish momentum | 1 | any | shape | - |

A long red candle that opens at the high. Sellers took control at the open.

**Rules**

1. The candle is red with a long body.
2. It has no upper shadow.
3. It has a lower shadow.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Black Opening Marubozu

**Links**

- opposite: [Bullish Opening Marubozu](#bullish-opening-marubozu)
- variant of: [Long Red Candle](#long-red-candle)
- stricter form: [Bearish Belt Hold](#bearish-belt-hold)

### Bullish Belt Hold

![Bullish Belt Hold](patterns/bullish_belt_hold.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 1 | down | signal | `CDLBELTHOLD` |

After a decline, a long green candle opens at the low of the session. Buyers took control from the first trade.

**Rules**

1. The prior trend is down.
2. The candle is green with a long body.
3. It has no lower shadow, so it opens at the low.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Bullish Belt-Hold Line

**Links**

- opposite: [Bearish Belt Hold](#bearish-belt-hold)
- variant of: [Bullish Opening Marubozu](#bullish-opening-marubozu)

### Bearish Belt Hold

![Bearish Belt Hold](patterns/bearish_belt_hold.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 1 | up | signal | `CDLBELTHOLD` |

After a rise, a long red candle opens at the high of the session. Sellers took control from the first trade.

**Rules**

1. The prior trend is up.
2. The candle is red with a long body.
3. It has no upper shadow, so it opens at the high.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Bearish Belt-Hold Line

**Links**

- opposite: [Bullish Belt Hold](#bullish-belt-hold)
- variant of: [Bearish Opening Marubozu](#bearish-opening-marubozu)

## Spinning tops

Small bodies with shadows on both sides. They show indecision.

```mermaid
flowchart LR
  spinning_top["Spinning Top"]
  bullish_spinning_top["Bullish Spinning Top"]
  bearish_spinning_top["Bearish Spinning Top"]
  high_wave["High Wave"]
  long_legged_doji["Long-Legged Doji"]
  northern_doji["Northern Doji"]
  southern_doji["Southern Doji"]
  bullish_spinning_top <-->|opposite| bearish_spinning_top
  bullish_spinning_top -->|variant of| spinning_top
  bearish_spinning_top -->|variant of| spinning_top
  high_wave -->|variant of| spinning_top
  high_wave -. similar .- long_legged_doji
  bullish_spinning_top -. similar .- southern_doji
  bearish_spinning_top -. similar .- northern_doji
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class bullish_spinning_top bull
  class bearish_spinning_top bear
  class spinning_top,high_wave flat
  class long_legged_doji,northern_doji,southern_doji other
```

### Spinning Top

![Spinning Top](patterns/spinning_top.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 1 | any | shape | `CDLSPINNINGTOP` |

A small body with shadows on both sides. Buyers and sellers both moved the price, but neither side won.

**Rules**

1. The body is larger than a doji body and at most 33% of the range.
2. The upper shadow and the lower shadow are both longer than the body.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Links**

- stricter form: [Bearish Spinning Top](#bearish-spinning-top)
- stricter form: [Bullish Spinning Top](#bullish-spinning-top)
- stricter form: [High Wave](#high-wave)

### Bullish Spinning Top

![Bullish Spinning Top](patterns/bullish_spinning_top.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 1 | down | signal | `CDLSPINNINGTOP` |

A green spinning top after a decline. The decline lost force, and buyers started to push back.

**Rules**

1. The prior trend is down.
2. The candle is a spinning top.
3. The body is green.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** White Spinning Top

**Links**

- opposite: [Bearish Spinning Top](#bearish-spinning-top)
- variant of: [Spinning Top](#spinning-top)
- similar to: [Southern Doji](#southern-doji)

### Bearish Spinning Top

![Bearish Spinning Top](patterns/bearish_spinning_top.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 1 | up | signal | `CDLSPINNINGTOP` |

A red spinning top after a rise. The rise lost force, and sellers started to push back.

**Rules**

1. The prior trend is up.
2. The candle is a spinning top.
3. The body is red.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Black Spinning Top

**Links**

- opposite: [Bullish Spinning Top](#bullish-spinning-top)
- variant of: [Spinning Top](#spinning-top)
- similar to: [Northern Doji](#northern-doji)

### High Wave

![High Wave](patterns/high_wave.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 1 | any | shape | `CDLHIGHWAVE` |

A spinning top with long shadows on both sides. The market moved far in both directions and closed near the open.

**Rules**

1. The candle is a spinning top.
2. Each shadow is at least 3 times the body.
3. The range is at least the average range.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Other names:** High-Wave Candle

**Links**

- variant of: [Spinning Top](#spinning-top)
- similar to: [Long-Legged Doji](#long-legged-doji)

## Doji

Candles that close at the open price. They show balance between buyers and sellers.

```mermaid
flowchart LR
  bullish_spinning_top["Bullish Spinning Top"]
  bearish_spinning_top["Bearish Spinning Top"]
  high_wave["High Wave"]
  doji["Doji"]
  long_legged_doji["Long-Legged Doji"]
  rickshaw_man["Rickshaw Man"]
  cross_doji["Cross Doji"]
  inverted_cross_doji["Inverted Cross Doji"]
  dragonfly_doji["Dragonfly Doji"]
  gravestone_doji["Gravestone Doji"]
  northern_doji["Northern Doji"]
  southern_doji["Southern Doji"]
  hammer["Hammer"]
  shooting_star["Shooting Star"]
  takuri_line["Takuri Line"]
  bullish_harami_cross["Bullish Harami Cross"]
  bearish_harami_cross["Bearish Harami Cross"]
  bullish_doji_star["Bullish Doji Star"]
  bearish_doji_star["Bearish Doji Star"]
  bullish_tri_star["Bullish Tri-Star"]
  bearish_tri_star["Bearish Tri-Star"]
  cross_doji <-->|opposite| inverted_cross_doji
  dragonfly_doji <-->|opposite| gravestone_doji
  southern_doji <-->|opposite| northern_doji
  long_legged_doji -->|variant of| doji
  rickshaw_man -->|variant of| long_legged_doji
  cross_doji -->|variant of| doji
  inverted_cross_doji -->|variant of| doji
  dragonfly_doji -->|variant of| doji
  gravestone_doji -->|variant of| doji
  northern_doji -->|variant of| doji
  southern_doji -->|variant of| doji
  bullish_harami_cross -->|contains| doji
  bearish_harami_cross -->|contains| doji
  bullish_doji_star -->|contains| doji
  bearish_doji_star -->|contains| doji
  bullish_tri_star -->|contains| doji
  bearish_tri_star -->|contains| doji
  high_wave -. similar .- long_legged_doji
  takuri_line -. similar .- dragonfly_doji
  hammer -. similar .- dragonfly_doji
  shooting_star -. similar .- gravestone_doji
  bullish_spinning_top -. similar .- southern_doji
  bearish_spinning_top -. similar .- northern_doji
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class southern_doji bull
  class northern_doji bear
  class doji,long_legged_doji,rickshaw_man,cross_doji,inverted_cross_doji,dragonfly_doji,gravestone_doji flat
  class bullish_spinning_top,bearish_spinning_top,high_wave,hammer,shooting_star,takuri_line,bullish_harami_cross,bearish_harami_cross,bullish_doji_star,bearish_doji_star,bullish_tri_star,bearish_tri_star other
```

### Doji

![Doji](patterns/doji.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 1 | any | shape | `CDLDOJI` |

The open and the close are at the same price, or almost. The market is in balance between buyers and sellers.

**Rules**

1. The body is at most 10% of the range.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Links**

- stricter form: [Cross Doji](#cross-doji)
- stricter form: [Dragonfly Doji](#dragonfly-doji)
- stricter form: [Gravestone Doji](#gravestone-doji)
- stricter form: [Inverted Cross Doji](#inverted-cross-doji)
- stricter form: [Long-Legged Doji](#long-legged-doji)
- stricter form: [Northern Doji](#northern-doji)
- stricter form: [Southern Doji](#southern-doji)
- part of: [Bearish Doji Star](#bearish-doji-star)
- part of: [Bearish Harami Cross](#bearish-harami-cross)
- part of: [Bearish Tri-Star](#bearish-tri-star)
- part of: [Bullish Doji Star](#bullish-doji-star)
- part of: [Bullish Harami Cross](#bullish-harami-cross)
- part of: [Bullish Tri-Star](#bullish-tri-star)

### Long-Legged Doji

![Long-Legged Doji](patterns/long_legged_doji.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 1 | any | shape | `CDLLONGLEGGEDDOJI` |

A doji with long shadows on both sides and a large range. The market moved far in both directions and closed where it opened.

**Rules**

1. The candle is a doji.
2. Each shadow is at least 30% of the range.
3. The range is at least the average range.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Other names:** Long Legged Doji

**Links**

- variant of: [Doji](#doji)
- stricter form: [Rickshaw Man](#rickshaw-man)
- similar to: [High Wave](#high-wave)

### Rickshaw Man

![Rickshaw Man](patterns/rickshaw_man.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 1 | any | shape | `CDLRICKSHAWMAN` |

A long-legged doji with the body near the center of the range. It shows strong indecision.

**Rules**

1. The candle is a long-legged doji.
2. The middle of the body is within 10% of the range from the middle of the range.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Links**

- variant of: [Long-Legged Doji](#long-legged-doji)

### Cross Doji

![Cross Doji](patterns/cross_doji.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 1 | any | shape | - |

A doji with the body in the upper part of the range and a short upper shadow. Sellers pushed the price down, but buyers took back most of the loss.

**Rules**

1. The candle is a doji.
2. The upper shadow is more than 5% and less than 25% of the range.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Note:** Some sources use the name cross for any doji. This book uses it for a doji with a short upper shadow and a long lower shadow.

**Links**

- opposite: [Inverted Cross Doji](#inverted-cross-doji)
- variant of: [Doji](#doji)

### Inverted Cross Doji

![Inverted Cross Doji](patterns/inverted_cross_doji.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 1 | any | shape | - |

A doji with the body in the lower part of the range and a short lower shadow. Buyers lifted the price, but sellers took back most of the gain.

**Rules**

1. The candle is a doji.
2. The lower shadow is more than 5% and less than 25% of the range.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Note:** This book uses the name for a doji with a short lower shadow and a long upper shadow.

**Links**

- opposite: [Cross Doji](#cross-doji)
- variant of: [Doji](#doji)

### Dragonfly Doji

![Dragonfly Doji](patterns/dragonfly_doji.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 1 | any | shape | `CDLDRAGONFLYDOJI` |

A doji that opens and closes at the high, with a long lower shadow. Sellers pushed the price down, but buyers pushed it back to the open.

**Rules**

1. The candle is a doji.
2. It has no upper shadow.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Links**

- opposite: [Gravestone Doji](#gravestone-doji)
- variant of: [Doji](#doji)
- similar to: [Hammer](#hammer)
- similar to: [Takuri Line](#takuri-line)

### Gravestone Doji

![Gravestone Doji](patterns/gravestone_doji.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 1 | any | shape | `CDLGRAVESTONEDOJI` |

A doji that opens and closes at the low, with a long upper shadow. Buyers lifted the price, but sellers pushed it back to the open.

**Rules**

1. The candle is a doji.
2. It has no lower shadow.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Links**

- opposite: [Dragonfly Doji](#dragonfly-doji)
- variant of: [Doji](#doji)
- similar to: [Shooting Star](#shooting-star)

### Northern Doji

![Northern Doji](patterns/northern_doji.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 1 | up | signal | - |

A doji after a rise. It warns that the rise can stop.

**Rules**

1. The prior trend is up.
2. The candle is a doji.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Doji in an uptrend

**Links**

- opposite: [Southern Doji](#southern-doji)
- variant of: [Doji](#doji)
- similar to: [Bearish Spinning Top](#bearish-spinning-top)

### Southern Doji

![Southern Doji](patterns/southern_doji.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 1 | down | signal | - |

A doji after a decline. It warns that the decline can stop.

**Rules**

1. The prior trend is down.
2. The candle is a doji.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Doji in a downtrend

**Links**

- opposite: [Northern Doji](#northern-doji)
- variant of: [Doji](#doji)
- similar to: [Bullish Spinning Top](#bullish-spinning-top)

## Hammer and shooting star

One long shadow and a small body at the other end of the range.

```mermaid
flowchart LR
  dragonfly_doji["Dragonfly Doji"]
  gravestone_doji["Gravestone Doji"]
  hammer["Hammer"]
  hanging_man["Hanging Man"]
  inverted_hammer["Inverted Hammer"]
  shooting_star["Shooting Star"]
  takuri_line["Takuri Line"]
  hammer <-->|opposite| shooting_star
  inverted_hammer <-->|opposite| hanging_man
  hammer ---|same shape| hanging_man
  inverted_hammer ---|same shape| shooting_star
  takuri_line -->|variant of| hammer
  takuri_line -. similar .- dragonfly_doji
  hammer -. similar .- dragonfly_doji
  shooting_star -. similar .- gravestone_doji
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class hammer,inverted_hammer,takuri_line bull
  class hanging_man,shooting_star bear
  class dragonfly_doji,gravestone_doji other
```

### Hammer

![Hammer](patterns/hammer.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 1 | down | signal | `CDLHAMMER` |

After a decline, a small body at the top of a long lower shadow. Sellers pushed the price down, but buyers lifted it to close near the high.

**Rules**

1. The prior trend is down.
2. The lower shadow is at least 2 times the body and at least 60% of the range.
3. The upper shadow is at most 10% of the range.
4. The range is at least half of the average range.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Bullish Pin Bar

**Links**

- opposite: [Shooting Star](#shooting-star)
- same shape: [Hanging Man](#hanging-man)
- stricter form: [Takuri Line](#takuri-line)
- similar to: [Dragonfly Doji](#dragonfly-doji)

### Hanging Man

![Hanging Man](patterns/hanging_man.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 1 | up | signal | `CDLHANGINGMAN` |

After a rise, a small body at the top of a long lower shadow. The shape of a hammer, but it warns that sellers became active.

**Rules**

1. The prior trend is up.
2. The lower shadow is at least 2 times the body and at least 60% of the range.
3. The upper shadow is at most 10% of the range.
4. The range is at least half of the average range.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Inverted Hammer](#inverted-hammer)
- same shape: [Hammer](#hammer)

### Inverted Hammer

![Inverted Hammer](patterns/inverted_hammer.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 1 | down | signal | `CDLINVERTEDHAMMER` |

After a decline, a small body at the bottom of a long upper shadow. Buyers tried to lift the price, which can start a turn up.

**Rules**

1. The prior trend is down.
2. The upper shadow is at least 2 times the body and at least 60% of the range.
3. The lower shadow is at most 10% of the range.
4. The range is at least half of the average range.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Hanging Man](#hanging-man)
- same shape: [Shooting Star](#shooting-star)

### Shooting Star

![Shooting Star](patterns/shooting_star.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 1 | up | signal | `CDLSHOOTINGSTAR` |

After a rise, a small body at the bottom of a long upper shadow. Buyers lifted the price, but sellers took it back to close near the low.

**Rules**

1. The prior trend is up.
2. The upper shadow is at least 2 times the body and at least 60% of the range.
3. The lower shadow is at most 10% of the range.
4. The range is at least half of the average range.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Bearish Pin Bar

**Links**

- opposite: [Hammer](#hammer)
- same shape: [Inverted Hammer](#inverted-hammer)
- similar to: [Gravestone Doji](#gravestone-doji)

### Takuri Line

![Takuri Line](patterns/takuri_line.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 1 | down | signal | `CDLTAKURI` |

A hammer with an extra long lower shadow and no upper shadow. Buyers took back a large loss in one session.

**Rules**

1. The prior trend is down.
2. The candle is a hammer.
3. The lower shadow is at least 3 times the body.
4. It has no upper shadow.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Takuri

**Links**

- variant of: [Hammer](#hammer)
- similar to: [Dragonfly Doji](#dragonfly-doji)

## Engulfing

A body that covers the full body of the candle before it.

```mermaid
flowchart LR
  bullish_engulfing["Bullish Engulfing"]
  bearish_engulfing["Bearish Engulfing"]
  last_engulfing_bottom["Last Engulfing Bottom"]
  last_engulfing_top["Last Engulfing Top"]
  three_outside_up["Three Outside Up"]
  three_outside_down["Three Outside Down"]
  three_line_strike_up["Upward Three-Line Strike"]
  three_line_strike_down["Downward Three-Line Strike"]
  outside_bar["Outside Bar"]
  bullish_engulfing <-->|opposite| bearish_engulfing
  last_engulfing_bottom <-->|opposite| last_engulfing_top
  three_outside_up <-->|opposite| three_outside_down
  bullish_engulfing ---|same shape| last_engulfing_top
  bearish_engulfing ---|same shape| last_engulfing_bottom
  three_line_strike_up -->|contains| bullish_engulfing
  three_line_strike_down -->|contains| bearish_engulfing
  three_outside_up ==>|confirms| bullish_engulfing
  three_outside_down ==>|confirms| bearish_engulfing
  outside_bar -. similar .- bullish_engulfing
  outside_bar -. similar .- bearish_engulfing
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class bullish_engulfing,last_engulfing_bottom,three_outside_up bull
  class bearish_engulfing,last_engulfing_top,three_outside_down bear
  class three_line_strike_up,three_line_strike_down,outside_bar other
```

### Bullish Engulfing

![Bullish Engulfing](patterns/bullish_engulfing.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | down | signal | `CDLENGULFING` |

After a decline, a green body covers the full body of the red candle before it. Buyers took control from sellers.

**Rules**

1. The prior trend is down.
2. Candle 1 is red. Candle 2 is green.
3. Candle 2 opens at or lower than the close of candle 1.
4. Candle 2 closes at or higher than the open of candle 1.
5. The body of candle 2 is longer than the body of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Bullish Engulfing Pattern

**Links**

- opposite: [Bearish Engulfing](#bearish-engulfing)
- same shape: [Last Engulfing Top](#last-engulfing-top)
- part of: [Upward Three-Line Strike](#upward-three-line-strike)
- confirmed by: [Three Outside Up](#three-outside-up)
- similar to: [Outside Bar](#outside-bar)

### Bearish Engulfing

![Bearish Engulfing](patterns/bearish_engulfing.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 2 | up | signal | `CDLENGULFING` |

After a rise, a red body covers the full body of the green candle before it. Sellers took control from buyers.

**Rules**

1. The prior trend is up.
2. Candle 1 is green. Candle 2 is red.
3. Candle 2 opens at or higher than the close of candle 1.
4. Candle 2 closes at or lower than the open of candle 1.
5. The body of candle 2 is longer than the body of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Bearish Engulfing Pattern

**Links**

- opposite: [Bullish Engulfing](#bullish-engulfing)
- same shape: [Last Engulfing Bottom](#last-engulfing-bottom)
- part of: [Downward Three-Line Strike](#downward-three-line-strike)
- confirmed by: [Three Outside Down](#three-outside-down)
- similar to: [Outside Bar](#outside-bar)

### Last Engulfing Bottom

![Last Engulfing Bottom](patterns/last_engulfing_bottom.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | down | signal | - |

After a decline, a red body covers the full body of the green candle before it. Classic books read it as the last sell-off before a bottom.

**Rules**

1. The prior trend is down.
2. Candle 1 is green. Candle 2 is red.
3. Candle 2 opens at or higher than the close of candle 1.
4. Candle 2 closes at or lower than the open of candle 1.
5. The body of candle 2 is longer than the body of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Note:** Bulkowski's tests found that the price continued lower after this pattern about 65% of the time.

**Links**

- opposite: [Last Engulfing Top](#last-engulfing-top)
- same shape: [Bearish Engulfing](#bearish-engulfing)

### Last Engulfing Top

![Last Engulfing Top](patterns/last_engulfing_top.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 2 | up | signal | - |

After a rise, a green body covers the full body of the red candle before it. Classic books read it as the last push before a top.

**Rules**

1. The prior trend is up.
2. Candle 1 is red. Candle 2 is green.
3. Candle 2 opens at or lower than the close of candle 1.
4. Candle 2 closes at or higher than the open of candle 1.
5. The body of candle 2 is longer than the body of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Note:** The candles are the same as in a bullish engulfing pattern. Only the prior trend is different.

**Links**

- opposite: [Last Engulfing Bottom](#last-engulfing-bottom)
- same shape: [Bullish Engulfing](#bullish-engulfing)

### Three Outside Up

![Three Outside Up](patterns/three_outside_up.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 3 | down | signal | `CDL3OUTSIDE` |

A bullish engulfing pattern, then a third candle that closes higher. The third candle confirms the turn.

**Rules**

1. The prior trend is down.
2. Candles 1 and 2 are a bullish engulfing pattern.
3. Candle 3 is green and closes higher than candle 2.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Three Outside Down](#three-outside-down)
- confirms: [Bullish Engulfing](#bullish-engulfing)

### Three Outside Down

![Three Outside Down](patterns/three_outside_down.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | `CDL3OUTSIDE` |

A bearish engulfing pattern, then a third candle that closes lower. The third candle confirms the turn.

**Rules**

1. The prior trend is up.
2. Candles 1 and 2 are a bearish engulfing pattern.
3. Candle 3 is red and closes lower than candle 2.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Three Outside Up](#three-outside-up)
- confirms: [Bearish Engulfing](#bearish-engulfing)

## Harami

A small body inside the long body of the candle before it.

```mermaid
flowchart LR
  doji["Doji"]
  bullish_harami["Bullish Harami"]
  bearish_harami["Bearish Harami"]
  bullish_harami_cross["Bullish Harami Cross"]
  bearish_harami_cross["Bearish Harami Cross"]
  homing_pigeon["Homing Pigeon"]
  three_inside_up["Three Inside Up"]
  three_inside_down["Three Inside Down"]
  matching_low["Matching Low"]
  inside_bar["Inside Bar"]
  bullish_harami <-->|opposite| bearish_harami
  bullish_harami_cross <-->|opposite| bearish_harami_cross
  three_inside_up <-->|opposite| three_inside_down
  bullish_harami_cross -->|variant of| bullish_harami
  bearish_harami_cross -->|variant of| bearish_harami
  homing_pigeon -->|variant of| bullish_harami
  bullish_harami_cross -->|contains| doji
  bearish_harami_cross -->|contains| doji
  three_inside_up ==>|confirms| bullish_harami
  three_inside_down ==>|confirms| bearish_harami
  inside_bar -. similar .- bullish_harami
  inside_bar -. similar .- bearish_harami
  matching_low -. similar .- homing_pigeon
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class bullish_harami,bullish_harami_cross,homing_pigeon,three_inside_up bull
  class bearish_harami,bearish_harami_cross,three_inside_down bear
  class doji,matching_low,inside_bar other
```

### Bullish Harami

![Bullish Harami](patterns/bullish_harami.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | down | signal | `CDLHARAMI` |

After a decline, a small body sits inside the long red body before it. The decline lost force.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body.
3. The body of candle 2 is inside the body of candle 1.
4. The body of candle 2 is at most 60% of the body of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Bearish Harami](#bearish-harami)
- stricter form: [Bullish Harami Cross](#bullish-harami-cross)
- stricter form: [Homing Pigeon](#homing-pigeon)
- confirmed by: [Three Inside Up](#three-inside-up)
- similar to: [Inside Bar](#inside-bar)

### Bearish Harami

![Bearish Harami](patterns/bearish_harami.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 2 | up | signal | `CDLHARAMI` |

After a rise, a small body sits inside the long green body before it. The rise lost force.

**Rules**

1. The prior trend is up.
2. Candle 1 is green with a long body.
3. The body of candle 2 is inside the body of candle 1.
4. The body of candle 2 is at most 60% of the body of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Bullish Harami](#bullish-harami)
- stricter form: [Bearish Harami Cross](#bearish-harami-cross)
- confirmed by: [Three Inside Down](#three-inside-down)
- similar to: [Inside Bar](#inside-bar)

### Bullish Harami Cross

![Bullish Harami Cross](patterns/bullish_harami_cross.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | down | signal | `CDLHARAMICROSS` |

A bullish harami with a doji as candle 2. It shows more indecision than a plain harami.

**Rules**

1. The prior trend is down.
2. Candles 1 and 2 are a bullish harami.
3. Candle 2 is a doji.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Bearish Harami Cross](#bearish-harami-cross)
- variant of: [Bullish Harami](#bullish-harami)
- contains: [Doji](#doji)

### Bearish Harami Cross

![Bearish Harami Cross](patterns/bearish_harami_cross.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 2 | up | signal | `CDLHARAMICROSS` |

A bearish harami with a doji as candle 2. It shows more indecision than a plain harami.

**Rules**

1. The prior trend is up.
2. Candles 1 and 2 are a bearish harami.
3. Candle 2 is a doji.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Bullish Harami Cross](#bullish-harami-cross)
- variant of: [Bearish Harami](#bearish-harami)
- contains: [Doji](#doji)

### Homing Pigeon

![Homing Pigeon](patterns/homing_pigeon.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | down | signal | `CDLHOMINGPIGEON` |

After a decline, a small red body sits inside the long red body before it. Sellers still won, but with less force.

**Rules**

1. The prior trend is down.
2. Candles 1 and 2 are a bullish harami.
3. Candle 2 is red.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- variant of: [Bullish Harami](#bullish-harami)
- similar to: [Matching Low](#matching-low)

### Three Inside Up

![Three Inside Up](patterns/three_inside_up.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 3 | down | signal | `CDL3INSIDE` |

A bullish harami, then a green candle that closes higher than the open of candle 1. The third candle confirms the turn.

**Rules**

1. The prior trend is down.
2. Candles 1 and 2 are a bullish harami.
3. Candle 3 is green and closes higher than the open of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Three Inside Down](#three-inside-down)
- confirms: [Bullish Harami](#bullish-harami)

### Three Inside Down

![Three Inside Down](patterns/three_inside_down.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | `CDL3INSIDE` |

A bearish harami, then a red candle that closes lower than the open of candle 1. The third candle confirms the turn.

**Rules**

1. The prior trend is up.
2. Candles 1 and 2 are a bearish harami.
3. Candle 3 is red and closes lower than the open of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Three Inside Up](#three-inside-up)
- confirms: [Bearish Harami](#bearish-harami)

## Piercing and neck lines

Candle 2 opens past candle 1 and closes back into its body, or near it.

```mermaid
flowchart LR
  piercing_pattern["Piercing Pattern"]
  dark_cloud_cover["Dark Cloud Cover"]
  above_the_stomach["Above the Stomach"]
  below_the_stomach["Below the Stomach"]
  on_neck["On-Neck"]
  in_neck["In-Neck"]
  thrusting["Thrusting"]
  bullish_meeting_line["Bullish Meeting Line"]
  bearish_meeting_line["Bearish Meeting Line"]
  piercing_pattern <-->|opposite| dark_cloud_cover
  above_the_stomach <-->|opposite| below_the_stomach
  piercing_pattern -. similar .- above_the_stomach
  dark_cloud_cover -. similar .- below_the_stomach
  on_neck -. similar .- in_neck
  in_neck -. similar .- thrusting
  thrusting -. similar .- piercing_pattern
  bullish_meeting_line -. similar .- piercing_pattern
  bearish_meeting_line -. similar .- dark_cloud_cover
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class piercing_pattern,above_the_stomach bull
  class dark_cloud_cover,below_the_stomach,on_neck,in_neck,thrusting bear
  class bullish_meeting_line,bearish_meeting_line other
```

### Piercing Pattern

![Piercing Pattern](patterns/piercing_pattern.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | down | signal | `CDLPIERCING` |

After a decline, a green candle opens lower than the prior close and closes higher than the middle of the prior red body. Buyers took back more than half of the loss.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body.
3. Candle 2 is green and opens lower than the close of candle 1.
4. Candle 2 closes higher than the middle of the body of candle 1, but lower than its open.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Piercing Line

**Links**

- opposite: [Dark Cloud Cover](#dark-cloud-cover)
- similar to: [Above the Stomach](#above-the-stomach)
- similar to: [Bullish Meeting Line](#bullish-meeting-line)
- similar to: [Thrusting](#thrusting)

### Dark Cloud Cover

![Dark Cloud Cover](patterns/dark_cloud_cover.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 2 | up | signal | `CDLDARKCLOUDCOVER` |

After a rise, a red candle opens higher than the prior close and closes lower than the middle of the prior green body. Sellers took back more than half of the gain.

**Rules**

1. The prior trend is up.
2. Candle 1 is green with a long body.
3. Candle 2 is red and opens higher than the close of candle 1.
4. Candle 2 closes lower than the middle of the body of candle 1, but higher than its open.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Piercing Pattern](#piercing-pattern)
- similar to: [Bearish Meeting Line](#bearish-meeting-line)
- similar to: [Below the Stomach](#below-the-stomach)

### Above the Stomach

![Above the Stomach](patterns/above_the_stomach.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | down | signal | - |

After a decline, a green candle opens and closes at or higher than the middle of the prior red body. Buyers had control from the open.

**Rules**

1. The prior trend is down.
2. Candle 1 is red. Candle 2 is green.
3. Candle 2 opens and closes at or higher than the middle of the body of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Below the Stomach](#below-the-stomach)
- similar to: [Piercing Pattern](#piercing-pattern)

### Below the Stomach

![Below the Stomach](patterns/below_the_stomach.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 2 | up | signal | - |

After a rise, a red candle opens and closes at or lower than the middle of the prior green body. Sellers had control from the open.

**Rules**

1. The prior trend is up.
2. Candle 1 is green. Candle 2 is red.
3. Candle 2 opens and closes at or lower than the middle of the body of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Above the Stomach](#above-the-stomach)
- similar to: [Dark Cloud Cover](#dark-cloud-cover)

### On-Neck

![On-Neck](patterns/on_neck.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish continuation | 2 | down | signal | `CDLONNECK` |

In a decline, a small green candle opens lower and closes at the low of the prior red candle. The bounce is weak, so the decline often continues.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body.
3. Candle 2 is green, but its body is not long.
4. Candle 2 opens lower than the low of candle 1.
5. Candle 2 closes at the same price as the low of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** On-Neck Line

**Links**

- similar to: [In-Neck](#in-neck)

### In-Neck

![In-Neck](patterns/in_neck.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish continuation | 2 | down | signal | `CDLINNECK` |

In a decline, a small green candle opens lower and closes a little into the prior red body. The bounce is weak, so the decline often continues.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body.
3. Candle 2 is green, but its body is not long.
4. Candle 2 opens lower than the low of candle 1.
5. Candle 2 closes at the close of candle 1 or at most 15% of that body higher.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** In-Neck Line

**Links**

- similar to: [On-Neck](#on-neck)
- similar to: [Thrusting](#thrusting)

### Thrusting

![Thrusting](patterns/thrusting.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish continuation | 2 | down | signal | `CDLTHRUSTING` |

In a decline, a green candle opens lower and closes into the prior red body, but lower than its middle. The bounce is not strong enough to turn the trend.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body.
3. Candle 2 is green and opens lower than the low of candle 1.
4. Candle 2 closes more than 15% into the body of candle 1, but lower than its middle.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Thrusting Line

**Links**

- similar to: [In-Neck](#in-neck)
- similar to: [Piercing Pattern](#piercing-pattern)

## Kickers and line pairs

Two candles of opposite color that start or end at the same level, or jump away from it.

```mermaid
flowchart LR
  piercing_pattern["Piercing Pattern"]
  dark_cloud_cover["Dark Cloud Cover"]
  bullish_kicker["Bullish Kicker"]
  bearish_kicker["Bearish Kicker"]
  bullish_meeting_line["Bullish Meeting Line"]
  bearish_meeting_line["Bearish Meeting Line"]
  bullish_separating_lines["Bullish Separating Lines"]
  bearish_separating_lines["Bearish Separating Lines"]
  bullish_kicker <-->|opposite| bearish_kicker
  bullish_meeting_line <-->|opposite| bearish_meeting_line
  bullish_separating_lines <-->|opposite| bearish_separating_lines
  bullish_kicker -. similar .- bullish_separating_lines
  bearish_kicker -. similar .- bearish_separating_lines
  bullish_meeting_line -. similar .- piercing_pattern
  bearish_meeting_line -. similar .- dark_cloud_cover
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class bullish_kicker,bullish_meeting_line,bullish_separating_lines bull
  class bearish_kicker,bearish_meeting_line,bearish_separating_lines bear
  class piercing_pattern,dark_cloud_cover other
```

### Bullish Kicker

![Bullish Kicker](patterns/bullish_kicker.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | any | signal | `CDLKICKING` |

A red candle, then a long green candle that opens higher than the open of the red candle. The mood changed fast from sellers to buyers.

**Rules**

1. Candle 1 is red with a long body.
2. Candle 2 is green with a long body.
3. Candle 2 opens higher than the open of candle 1, by more than the same-price margin.

**Confirmation:** The next close is higher than the last close of the pattern.

**Note:** A kicker has no prior-trend rule.

**Other names:** Bullish Kicking, Kicking (bullish)

**Links**

- opposite: [Bearish Kicker](#bearish-kicker)
- similar to: [Bullish Separating Lines](#bullish-separating-lines)

### Bearish Kicker

![Bearish Kicker](patterns/bearish_kicker.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 2 | any | signal | `CDLKICKING` |

A green candle, then a long red candle that opens lower than the open of the green candle. The mood changed fast from buyers to sellers.

**Rules**

1. Candle 1 is green with a long body.
2. Candle 2 is red with a long body.
3. Candle 2 opens lower than the open of candle 1, by more than the same-price margin.

**Confirmation:** The next close is lower than the last close of the pattern.

**Note:** A kicker has no prior-trend rule.

**Other names:** Bearish Kicking, Kicking (bearish)

**Links**

- opposite: [Bullish Kicker](#bullish-kicker)
- similar to: [Bearish Separating Lines](#bearish-separating-lines)

### Bullish Meeting Line

![Bullish Meeting Line](patterns/bullish_meeting_line.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | down | signal | `CDLCOUNTERATTACK` |

After a decline, a long green candle opens much lower and closes at the close of the prior red candle. Buyers stopped the decline at that price.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body.
3. Candle 2 is green with a long body and opens lower than the close of candle 1.
4. Candle 2 closes at the same price as candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Bullish Counterattack, Bullish Counterattack Line

**Links**

- opposite: [Bearish Meeting Line](#bearish-meeting-line)
- similar to: [Piercing Pattern](#piercing-pattern)

### Bearish Meeting Line

![Bearish Meeting Line](patterns/bearish_meeting_line.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 2 | up | signal | `CDLCOUNTERATTACK` |

After a rise, a long red candle opens much higher and closes at the close of the prior green candle. Sellers stopped the rise at that price.

**Rules**

1. The prior trend is up.
2. Candle 1 is green with a long body.
3. Candle 2 is red with a long body and opens higher than the close of candle 1.
4. Candle 2 closes at the same price as candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Bearish Counterattack, Bearish Counterattack Line

**Links**

- opposite: [Bullish Meeting Line](#bullish-meeting-line)
- similar to: [Dark Cloud Cover](#dark-cloud-cover)

### Bullish Separating Lines

![Bullish Separating Lines](patterns/bullish_separating_lines.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish continuation | 2 | up | signal | `CDLSEPARATINGLINES` |

In a rise, a red candle is followed by a long green candle that opens at the same price as the red candle. The rise continues.

**Rules**

1. The prior trend is up.
2. Candle 1 is red.
3. Candle 2 is green with a long body.
4. Candle 2 opens at the same price as candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Bearish Separating Lines](#bearish-separating-lines)
- similar to: [Bullish Kicker](#bullish-kicker)

### Bearish Separating Lines

![Bearish Separating Lines](patterns/bearish_separating_lines.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish continuation | 2 | down | signal | `CDLSEPARATINGLINES` |

In a decline, a green candle is followed by a long red candle that opens at the same price as the green candle. The decline continues.

**Rules**

1. The prior trend is down.
2. Candle 1 is green.
3. Candle 2 is red with a long body.
4. Candle 2 opens at the same price as candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Bullish Separating Lines](#bullish-separating-lines)
- similar to: [Bearish Kicker](#bearish-kicker)

## Tweezers and matching prices

Two or three candles that share a high, a low or a close.

```mermaid
flowchart LR
  homing_pigeon["Homing Pigeon"]
  tweezer_bottom["Tweezer Bottom"]
  tweezer_top["Tweezer Top"]
  matching_low["Matching Low"]
  matching_high["Matching High"]
  bullish_stick_sandwich["Bullish Stick Sandwich"]
  bearish_stick_sandwich["Bearish Stick Sandwich"]
  tweezer_bottom <-->|opposite| tweezer_top
  matching_low <-->|opposite| matching_high
  bullish_stick_sandwich <-->|opposite| bearish_stick_sandwich
  tweezer_bottom -. similar .- matching_low
  tweezer_top -. similar .- matching_high
  matching_low -. similar .- homing_pigeon
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class tweezer_bottom,matching_low,bullish_stick_sandwich bull
  class tweezer_top,matching_high,bearish_stick_sandwich bear
  class homing_pigeon other
```

### Tweezer Bottom

![Tweezer Bottom](patterns/tweezer_bottom.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | down | signal | - |

After a decline, a red candle and a green candle have the same low. The market rejected that price two times.

**Rules**

1. The prior trend is down.
2. Candle 1 is red. Candle 2 is green.
3. The two candles have the same low.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Tweezer Top](#tweezer-top)
- similar to: [Matching Low](#matching-low)

### Tweezer Top

![Tweezer Top](patterns/tweezer_top.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 2 | up | signal | - |

After a rise, a green candle and a red candle have the same high. The market rejected that price two times.

**Rules**

1. The prior trend is up.
2. Candle 1 is green. Candle 2 is red.
3. The two candles have the same high.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Tweezer Bottom](#tweezer-bottom)
- similar to: [Matching High](#matching-high)

### Matching Low

![Matching Low](patterns/matching_low.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | down | signal | `CDLMATCHINGLOW` |

After a decline, two red candles close at the same price. That price can become a support level.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body.
3. Candle 2 is red.
4. The two candles have the same close.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Matching High](#matching-high)
- similar to: [Homing Pigeon](#homing-pigeon)
- similar to: [Tweezer Bottom](#tweezer-bottom)

### Matching High

![Matching High](patterns/matching_high.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 2 | up | signal | - |

After a rise, two green candles close at the same price. That price can become a resistance level.

**Rules**

1. The prior trend is up.
2. Candle 1 is green with a long body.
3. Candle 2 is green.
4. The two candles have the same close.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Matching Low](#matching-low)
- similar to: [Tweezer Top](#tweezer-top)

### Bullish Stick Sandwich

![Bullish Stick Sandwich](patterns/bullish_stick_sandwich.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 3 | down | signal | `CDLSTICKSANDWICH` |

Two red candles with the same close, with a green candle between them. The common close acts as a support level.

**Rules**

1. The prior trend is down.
2. Candle 1 is red.
3. Candle 2 is green, and its low is higher than the close of candle 1.
4. Candle 3 is red and closes at the same price as candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Bearish Stick Sandwich](#bearish-stick-sandwich)

### Bearish Stick Sandwich

![Bearish Stick Sandwich](patterns/bearish_stick_sandwich.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | - |

Two green candles with the same close, with a red candle between them. The common close acts as a resistance level.

**Rules**

1. The prior trend is up.
2. Candle 1 is green.
3. Candle 2 is red, and its high is lower than the close of candle 1.
4. Candle 3 is green and closes at the same price as candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Bullish Stick Sandwich](#bullish-stick-sandwich)

## Stars

A small body that gaps away from a long body.

```mermaid
flowchart LR
  doji["Doji"]
  morning_star["Morning Star"]
  evening_star["Evening Star"]
  morning_doji_star["Morning Doji Star"]
  evening_doji_star["Evening Doji Star"]
  bullish_doji_star["Bullish Doji Star"]
  bearish_doji_star["Bearish Doji Star"]
  bullish_abandoned_baby["Bullish Abandoned Baby"]
  bearish_abandoned_baby["Bearish Abandoned Baby"]
  bullish_tri_star["Bullish Tri-Star"]
  bearish_tri_star["Bearish Tri-Star"]
  unique_three_river["Unique Three River"]
  rising_window["Rising Window"]
  falling_window["Falling Window"]
  bullish_island_reversal["Bullish Island Reversal"]
  bearish_island_reversal["Bearish Island Reversal"]
  morning_star <-->|opposite| evening_star
  morning_doji_star <-->|opposite| evening_doji_star
  bullish_doji_star <-->|opposite| bearish_doji_star
  bullish_abandoned_baby <-->|opposite| bearish_abandoned_baby
  bullish_tri_star <-->|opposite| bearish_tri_star
  morning_doji_star -->|variant of| morning_star
  evening_doji_star -->|variant of| evening_star
  bullish_abandoned_baby -->|variant of| morning_doji_star
  bearish_abandoned_baby -->|variant of| evening_doji_star
  bullish_doji_star -->|contains| doji
  bearish_doji_star -->|contains| doji
  bullish_tri_star -->|contains| doji
  bearish_tri_star -->|contains| doji
  morning_doji_star -->|builds on| bullish_doji_star
  evening_doji_star -->|builds on| bearish_doji_star
  bullish_abandoned_baby -->|builds on| falling_window
  bullish_abandoned_baby -->|builds on| rising_window
  bearish_abandoned_baby -->|builds on| rising_window
  bearish_abandoned_baby -->|builds on| falling_window
  unique_three_river -. similar .- morning_star
  bullish_abandoned_baby -. similar .- bullish_island_reversal
  bearish_abandoned_baby -. similar .- bearish_island_reversal
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class morning_star,morning_doji_star,bullish_doji_star,bullish_abandoned_baby,bullish_tri_star bull
  class evening_star,evening_doji_star,bearish_doji_star,bearish_abandoned_baby,bearish_tri_star bear
  class doji,unique_three_river,rising_window,falling_window,bullish_island_reversal,bearish_island_reversal other
```

### Morning Star

![Morning Star](patterns/morning_star.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 3 | down | signal | `CDLMORNINGSTAR` |

A long red candle, a small body that gaps lower, then a green candle that closes higher than the middle of the first body. A three-session bottom.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body.
3. Candle 2 has a short body, and its body is at or lower than the close of candle 1.
4. Candle 3 is green and closes higher than the middle of the body of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Evening Star](#evening-star)
- stricter form: [Morning Doji Star](#morning-doji-star)
- similar to: [Unique Three River](#unique-three-river)

### Evening Star

![Evening Star](patterns/evening_star.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | `CDLEVENINGSTAR` |

A long green candle, a small body that gaps higher, then a red candle that closes lower than the middle of the first body. A three-session top.

**Rules**

1. The prior trend is up.
2. Candle 1 is green with a long body.
3. Candle 2 has a short body, and its body is at or higher than the close of candle 1.
4. Candle 3 is red and closes lower than the middle of the body of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Morning Star](#morning-star)
- stricter form: [Evening Doji Star](#evening-doji-star)

### Morning Doji Star

![Morning Doji Star](patterns/morning_doji_star.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 3 | down | signal | `CDLMORNINGDOJISTAR` |

A morning star with a doji as the middle candle. The doji shows a full stop of the decline.

**Rules**

1. The prior trend is down.
2. Candles 1 to 3 are a morning star.
3. Candle 2 is a doji.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Evening Doji Star](#evening-doji-star)
- variant of: [Morning Star](#morning-star)
- stricter form: [Bullish Abandoned Baby](#bullish-abandoned-baby)
- builds on: [Bullish Doji Star](#bullish-doji-star)

### Evening Doji Star

![Evening Doji Star](patterns/evening_doji_star.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | `CDLEVENINGDOJISTAR` |

An evening star with a doji as the middle candle. The doji shows a full stop of the rise.

**Rules**

1. The prior trend is up.
2. Candles 1 to 3 are an evening star.
3. Candle 2 is a doji.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Morning Doji Star](#morning-doji-star)
- variant of: [Evening Star](#evening-star)
- stricter form: [Bearish Abandoned Baby](#bearish-abandoned-baby)
- builds on: [Bearish Doji Star](#bearish-doji-star)

### Bullish Doji Star

![Bullish Doji Star](patterns/bullish_doji_star.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | down | signal | `CDLDOJISTAR` |

After a decline, a long red candle and then a doji that gaps lower. The decline can stop here.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body.
3. Candle 2 is a doji, and its body is lower than the close of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Bearish Doji Star](#bearish-doji-star)
- contains: [Doji](#doji)
- used by: [Morning Doji Star](#morning-doji-star)

### Bearish Doji Star

![Bearish Doji Star](patterns/bearish_doji_star.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 2 | up | signal | `CDLDOJISTAR` |

After a rise, a long green candle and then a doji that gaps higher. The rise can stop here.

**Rules**

1. The prior trend is up.
2. Candle 1 is green with a long body.
3. Candle 2 is a doji, and its body is higher than the close of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Note:** Bulkowski reports that in a bull market the price continued higher after this pattern about 69% of the time.

**Links**

- opposite: [Bullish Doji Star](#bullish-doji-star)
- contains: [Doji](#doji)
- used by: [Evening Doji Star](#evening-doji-star)

### Bullish Abandoned Baby

![Bullish Abandoned Baby](patterns/bullish_abandoned_baby.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 3 | down | signal | `CDLABANDONEDBABY` |

A morning doji star with gaps on both sides of the doji. No shadow of the doji touches the candles next to it.

**Rules**

1. The prior trend is down.
2. Candles 1 to 3 are a morning doji star.
3. The high of candle 2 is lower than the low of candle 1.
4. The low of candle 3 is higher than the high of candle 2.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Bearish Abandoned Baby](#bearish-abandoned-baby)
- variant of: [Morning Doji Star](#morning-doji-star)
- builds on: [Falling Window](#falling-window)
- builds on: [Rising Window](#rising-window)
- similar to: [Bullish Island Reversal](#bullish-island-reversal)

### Bearish Abandoned Baby

![Bearish Abandoned Baby](patterns/bearish_abandoned_baby.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | `CDLABANDONEDBABY` |

An evening doji star with gaps on both sides of the doji. No shadow of the doji touches the candles next to it.

**Rules**

1. The prior trend is up.
2. Candles 1 to 3 are an evening doji star.
3. The low of candle 2 is higher than the high of candle 1.
4. The high of candle 3 is lower than the low of candle 2.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Bullish Abandoned Baby](#bullish-abandoned-baby)
- variant of: [Evening Doji Star](#evening-doji-star)
- builds on: [Falling Window](#falling-window)
- builds on: [Rising Window](#rising-window)
- similar to: [Bearish Island Reversal](#bearish-island-reversal)

### Bullish Tri-Star

![Bullish Tri-Star](patterns/bullish_tri_star.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 3 | down | signal | `CDLTRISTAR` |

After a decline, three doji in a row, with the middle doji lower than the other two. Three sessions of balance end the decline.

**Rules**

1. The prior trend is down.
2. Candles 1, 2 and 3 are doji.
3. The body of candle 2 is lower than the bodies of candles 1 and 3.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Bullish Tristar

**Links**

- opposite: [Bearish Tri-Star](#bearish-tri-star)
- contains: [Doji](#doji)

### Bearish Tri-Star

![Bearish Tri-Star](patterns/bearish_tri_star.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | `CDLTRISTAR` |

After a rise, three doji in a row, with the middle doji higher than the other two. Three sessions of balance end the rise.

**Rules**

1. The prior trend is up.
2. Candles 1, 2 and 3 are doji.
3. The body of candle 2 is higher than the bodies of candles 1 and 3.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Bearish Tristar

**Links**

- opposite: [Bullish Tri-Star](#bullish-tri-star)
- contains: [Doji](#doji)

## Three-candle runs

Three or four candles that move in one direction, and how the run ends.

```mermaid
flowchart LR
  bullish_engulfing["Bullish Engulfing"]
  bearish_engulfing["Bearish Engulfing"]
  morning_star["Morning Star"]
  three_white_soldiers["Three White Soldiers"]
  three_black_crows["Three Black Crows"]
  identical_three_crows["Identical Three Crows"]
  advance_block["Advance Block"]
  deliberation["Deliberation"]
  three_line_strike_up["Upward Three-Line Strike"]
  three_line_strike_down["Downward Three-Line Strike"]
  three_stars_in_the_south["Three Stars in the South"]
  unique_three_river["Unique Three River"]
  two_crows["Two Crows"]
  upside_gap_two_crows["Upside Gap Two Crows"]
  ladder_bottom["Ladder Bottom"]
  three_white_soldiers <-->|opposite| three_black_crows
  three_line_strike_up <-->|opposite| three_line_strike_down
  identical_three_crows -->|variant of| three_black_crows
  three_line_strike_up -->|contains| bullish_engulfing
  three_line_strike_down -->|contains| bearish_engulfing
  advance_block -. similar .- three_white_soldiers
  deliberation -. similar .- three_white_soldiers
  advance_block -. similar .- deliberation
  two_crows -. similar .- upside_gap_two_crows
  three_line_strike_up -. similar .- three_black_crows
  three_line_strike_down -. similar .- three_white_soldiers
  unique_three_river -. similar .- morning_star
  ladder_bottom -. similar .- three_black_crows
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class three_white_soldiers,three_line_strike_up,three_stars_in_the_south,unique_three_river bull
  class three_black_crows,identical_three_crows,advance_block,deliberation,three_line_strike_down,two_crows,upside_gap_two_crows bear
  class bullish_engulfing,bearish_engulfing,morning_star,ladder_bottom other
```

### Three White Soldiers

![Three White Soldiers](patterns/three_white_soldiers.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 3 | down | signal | `CDL3WHITESOLDIERS` |

After a decline, three long green candles in a row. Each opens inside the prior body and closes near its high.

**Rules**

1. The prior trend is down.
2. Three green candles. Candle 1 has a long body.
3. Each body is at least 60% of the body before it.
4. Candles 2 and 3 open inside the body of the candle before them.
5. Each candle closes higher than the candle before it.
6. Each upper shadow is at most 25% of its body.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Three Advancing White Soldiers, 3 White Soldiers

**Links**

- opposite: [Three Black Crows](#three-black-crows)
- similar to: [Advance Block](#advance-block)
- similar to: [Deliberation](#deliberation)
- similar to: [Downward Three-Line Strike](#downward-three-line-strike)

### Three Black Crows

![Three Black Crows](patterns/three_black_crows.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | `CDL3BLACKCROWS` |

After a rise, three long red candles in a row. Each opens inside the prior body and closes near its low.

**Rules**

1. The prior trend is up.
2. Three red candles. Candle 1 has a long body.
3. Each body is at least 60% of the body before it.
4. Candles 2 and 3 open inside the body of the candle before them.
5. Each candle closes lower than the candle before it.
6. Each lower shadow is at most 25% of its body.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** 3 Black Crows

**Links**

- opposite: [Three White Soldiers](#three-white-soldiers)
- stricter form: [Identical Three Crows](#identical-three-crows)
- similar to: [Ladder Bottom](#ladder-bottom)
- similar to: [Upward Three-Line Strike](#upward-three-line-strike)

### Identical Three Crows

![Identical Three Crows](patterns/identical_three_crows.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | `CDLIDENTICAL3CROWS` |

Three black crows where each candle opens at the close of the candle before it. Sellers do not let the price bounce.

**Rules**

1. The prior trend is up.
2. Candles 1 to 3 are three black crows.
3. Candles 2 and 3 open at the same price as the close before them.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- variant of: [Three Black Crows](#three-black-crows)

### Advance Block

![Advance Block](patterns/advance_block.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | `CDLADVANCEBLOCK` |

In a rise, three green candles with smaller bodies and longer upper shadows. The rise loses force.

**Rules**

1. The prior trend is up.
2. Three green candles. Candle 1 has a long body.
3. Each body is shorter than the body before it.
4. Candles 2 and 3 open inside the body before them and close higher.
5. The upper shadow of candle 3 is longer than that of candle 1.
6. The upper shadow of candle 3 is at least half of its body.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- similar to: [Deliberation](#deliberation)
- similar to: [Three White Soldiers](#three-white-soldiers)

### Deliberation

![Deliberation](patterns/deliberation.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | `CDLSTALLEDPATTERN` |

In a rise, two long green candles and then a small green candle at the top. Buyers hesitate.

**Rules**

1. The prior trend is up.
2. Candles 1 and 2 are green with long bodies.
3. Candle 2 opens inside the body of candle 1 and closes higher.
4. Candle 3 is green, with a body at most half of the body of candle 2.
5. Candle 3 opens at most 10% of the body of candle 2 lower than its close, or higher.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Stalled Pattern

**Links**

- similar to: [Advance Block](#advance-block)
- similar to: [Three White Soldiers](#three-white-soldiers)

### Upward Three-Line Strike

![Upward Three-Line Strike](patterns/three_line_strike_up.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 4 | down | signal | `CDL3LINESTRIKE (-100)` |

Three red candles with lower closes, then one long green candle that closes higher than the open of the first red candle. One session takes back three.

**Rules**

1. The prior trend is down.
2. Candles 1, 2 and 3 are red, and each closes lower than the candle before it.
3. Candle 4 is green with a long body.
4. Candle 4 opens at or lower than the close of candle 3.
5. Candle 4 closes higher than the open of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Note:** Names differ between sources. TA-Lib and classic books name the pattern after the first three candles and read it as a continuation. Bulkowski's tests found that the price more often follows the strike candle. This book names the pattern after the strike candle.

**Other names:** Three White Strike, Bearish Three-Line Strike (classic name)

**Links**

- opposite: [Downward Three-Line Strike](#downward-three-line-strike)
- contains: [Bullish Engulfing](#bullish-engulfing)
- similar to: [Three Black Crows](#three-black-crows)

### Downward Three-Line Strike

![Downward Three-Line Strike](patterns/three_line_strike_down.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 4 | up | signal | `CDL3LINESTRIKE (+100)` |

Three green candles with higher closes, then one long red candle that closes lower than the open of the first green candle. One session takes back three.

**Rules**

1. The prior trend is up.
2. Candles 1, 2 and 3 are green, and each closes higher than the candle before it.
3. Candle 4 is red with a long body.
4. Candle 4 opens at or higher than the close of candle 3.
5. Candle 4 closes lower than the open of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Note:** Names differ between sources. TA-Lib and classic books name the pattern after the first three candles and read it as a continuation. Bulkowski's tests found that the price more often follows the strike candle. This book names the pattern after the strike candle.

**Other names:** Bullish Three-Line Strike (classic name)

**Links**

- opposite: [Upward Three-Line Strike](#upward-three-line-strike)
- contains: [Bearish Engulfing](#bearish-engulfing)
- similar to: [Three White Soldiers](#three-white-soldiers)

### Three Stars in the South

![Three Stars in the South](patterns/three_stars_in_the_south.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 3 | down | signal | `CDL3STARSINSOUTH` |

In a decline, three red candles that get smaller, each with a higher low. The last is a small candle with no shadows. Sellers lose force.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body, and its lower shadow is at least 30% of its range.
3. Candle 2 is red with a smaller body. It opens higher than the close of candle 1 and not higher than its high.
4. The low of candle 2 is higher than the low of candle 1, and candle 2 has a lower shadow.
5. Candle 3 is red with a short body and no shadows, inside the range of candle 2.

**Confirmation:** The next close is higher than the last close of the pattern.

### Unique Three River

![Unique Three River](patterns/unique_three_river.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 3 | down | signal | `CDLUNIQUE3RIVER` |

After a decline, a long red candle, a red candle with a new low, then a small green candle. A slow bottom.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body.
3. Candle 2 is red. Its body is inside the body of candle 1, and its low is lower than the low of candle 1.
4. Candle 3 is green with a short body. It opens higher than the low of candle 2 and closes lower than the close of candle 2.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Unique Three River Bottom, Unique 3 River

**Links**

- similar to: [Morning Star](#morning-star)

### Two Crows

![Two Crows](patterns/two_crows.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | `CDL2CROWS` |

After a rise, a long green candle, then two red candles. The second red candle closes inside the green body.

**Rules**

1. The prior trend is up.
2. Candle 1 is green with a long body.
3. Candle 2 is red, and its body is higher than the close of candle 1.
4. Candle 3 is red. It opens inside the body of candle 2 and closes inside the body of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- similar to: [Upside Gap Two Crows](#upside-gap-two-crows)

### Upside Gap Two Crows

![Upside Gap Two Crows](patterns/upside_gap_two_crows.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 | up | signal | `CDLUPSIDEGAP2CROWS` |

After a rise, a long green candle, a red candle that gaps higher, then a larger red candle that covers it. The gap stays open, but buyers lost force.

**Rules**

1. The prior trend is up.
2. Candle 1 is green with a long body.
3. Candle 2 is red, and its body is higher than the close of candle 1.
4. Candle 3 is red. It opens higher than the open of candle 2 and closes lower than the close of candle 2.
5. Candle 3 closes higher than the close of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- similar to: [Two Crows](#two-crows)

## Three methods and holds

A pause inside a trend, then a candle that continues the trend.

```mermaid
flowchart LR
  rising_three_methods["Rising Three Methods"]
  falling_three_methods["Falling Three Methods"]
  mat_hold["Mat Hold"]
  bullish_j_hook["Bullish J-Hook"]
  bearish_j_hook["Bearish J-Hook"]
  rising_three_methods <-->|opposite| falling_three_methods
  mat_hold -. similar .- rising_three_methods
  bullish_j_hook -. similar .- rising_three_methods
  bearish_j_hook -. similar .- falling_three_methods
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class rising_three_methods,mat_hold bull
  class falling_three_methods bear
  class bullish_j_hook,bearish_j_hook other
```

### Rising Three Methods

![Rising Three Methods](patterns/rising_three_methods.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish continuation | 5 | up | signal | `CDLRISEFALL3METHODS` |

In a rise, a long green candle, three small candles inside its range, then a long green candle that closes at a new high. The rise continues.

**Rules**

1. The prior trend is up.
2. Candle 1 is green with a long body.
3. Candles 2, 3 and 4 stay inside the range of candle 1.
4. Their bodies are at most half of the body of candle 1.
5. At least two of them are red.
6. Candle 5 is green with a long body and closes higher than the close of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Falling Three Methods](#falling-three-methods)
- similar to: [Bullish J-Hook](#bullish-j-hook)
- similar to: [Mat Hold](#mat-hold)

### Falling Three Methods

![Falling Three Methods](patterns/falling_three_methods.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish continuation | 5 | down | signal | `CDLRISEFALL3METHODS` |

In a decline, a long red candle, three small candles inside its range, then a long red candle that closes at a new low. The decline continues.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body.
3. Candles 2, 3 and 4 stay inside the range of candle 1.
4. Their bodies are at most half of the body of candle 1.
5. At least two of them are green.
6. Candle 5 is red with a long body and closes lower than the close of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Rising Three Methods](#rising-three-methods)
- similar to: [Bearish J-Hook](#bearish-j-hook)

### Mat Hold

![Mat Hold](patterns/mat_hold.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish continuation | 5 | up | signal | `CDLMATHOLD` |

In a rise, a long green candle, three small candles that hold the gain, then a green candle that closes at a new high.

**Rules**

1. The prior trend is up.
2. Candle 1 is green with a long body.
3. Candles 2, 3 and 4 have bodies at most half of the body of candle 1.
4. The body of candle 2 is higher than the close of candle 1.
5. Candle 3 closes lower than candle 2, and candle 4 closes lower than candle 3.
6. The bodies of candles 2, 3 and 4 do not go more than 30% into the body of candle 1.
7. Candle 5 is green and opens higher than the close of candle 4.
8. Candle 5 closes higher than the highs of candles 2, 3 and 4.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- similar to: [Rising Three Methods](#rising-three-methods)

## Windows and gaps

Patterns built on a gap between two candles.

```mermaid
flowchart LR
  bullish_abandoned_baby["Bullish Abandoned Baby"]
  bearish_abandoned_baby["Bearish Abandoned Baby"]
  rising_window["Rising Window"]
  falling_window["Falling Window"]
  upside_tasuki_gap["Upside Tasuki Gap"]
  downside_tasuki_gap["Downside Tasuki Gap"]
  upside_gap_three_methods["Upside Gap Three Methods"]
  downside_gap_three_methods["Downside Gap Three Methods"]
  bullish_side_by_side_white_lines["Bullish Side-by-Side White Lines"]
  bearish_side_by_side_white_lines["Bearish Side-by-Side White Lines"]
  bullish_island_reversal["Bullish Island Reversal"]
  bearish_island_reversal["Bearish Island Reversal"]
  rising_window <-->|opposite| falling_window
  upside_tasuki_gap <-->|opposite| downside_tasuki_gap
  upside_gap_three_methods <-->|opposite| downside_gap_three_methods
  bullish_side_by_side_white_lines <-->|opposite| bearish_side_by_side_white_lines
  bullish_island_reversal <-->|opposite| bearish_island_reversal
  bullish_island_reversal -->|builds on| falling_window
  bullish_island_reversal -->|builds on| rising_window
  bearish_island_reversal -->|builds on| rising_window
  bearish_island_reversal -->|builds on| falling_window
  bullish_abandoned_baby -->|builds on| falling_window
  bullish_abandoned_baby -->|builds on| rising_window
  bearish_abandoned_baby -->|builds on| rising_window
  bearish_abandoned_baby -->|builds on| falling_window
  upside_gap_three_methods -. similar .- upside_tasuki_gap
  downside_gap_three_methods -. similar .- downside_tasuki_gap
  upside_tasuki_gap -. similar .- rising_window
  downside_tasuki_gap -. similar .- falling_window
  bullish_side_by_side_white_lines -. similar .- rising_window
  bearish_side_by_side_white_lines -. similar .- falling_window
  bullish_abandoned_baby -. similar .- bullish_island_reversal
  bearish_abandoned_baby -. similar .- bearish_island_reversal
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class rising_window,upside_tasuki_gap,upside_gap_three_methods,bullish_side_by_side_white_lines,bullish_island_reversal bull
  class falling_window,downside_tasuki_gap,downside_gap_three_methods,bearish_side_by_side_white_lines,bearish_island_reversal bear
  class bullish_abandoned_baby,bearish_abandoned_baby other
```

### Rising Window

![Rising Window](patterns/rising_window.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish continuation | 2 | any | signal | - |

A gap between the high of one candle and the low of the next. The gap often acts later as a support level.

**Rules**

1. The low of candle 2 is higher than the high of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Upside Gap, Gap Up

**Links**

- opposite: [Falling Window](#falling-window)
- used by: [Bearish Abandoned Baby](#bearish-abandoned-baby)
- used by: [Bearish Island Reversal](#bearish-island-reversal)
- used by: [Bullish Abandoned Baby](#bullish-abandoned-baby)
- used by: [Bullish Island Reversal](#bullish-island-reversal)
- similar to: [Bullish Side-by-Side White Lines](#bullish-side-by-side-white-lines)
- similar to: [Upside Tasuki Gap](#upside-tasuki-gap)

### Falling Window

![Falling Window](patterns/falling_window.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish continuation | 2 | any | signal | - |

A gap between the low of one candle and the high of the next. The gap often acts later as a resistance level.

**Rules**

1. The high of candle 2 is lower than the low of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Downside Gap, Gap Down

**Links**

- opposite: [Rising Window](#rising-window)
- used by: [Bearish Abandoned Baby](#bearish-abandoned-baby)
- used by: [Bearish Island Reversal](#bearish-island-reversal)
- used by: [Bullish Abandoned Baby](#bullish-abandoned-baby)
- used by: [Bullish Island Reversal](#bullish-island-reversal)
- similar to: [Bearish Side-by-Side White Lines](#bearish-side-by-side-white-lines)
- similar to: [Downside Tasuki Gap](#downside-tasuki-gap)

### Upside Tasuki Gap

![Upside Tasuki Gap](patterns/upside_tasuki_gap.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish continuation | 3 | up | signal | `CDLTASUKIGAP` |

In a rise, two green candles with a gap between their bodies. Then a red candle closes into the gap, but the gap stays open.

**Rules**

1. The prior trend is up.
2. Candles 1 and 2 are green, and the body of candle 2 is higher than the body of candle 1.
3. Candle 3 is red and opens inside the body of candle 2.
4. Candle 3 closes lower than the open of candle 2, but higher than the body of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Downside Tasuki Gap](#downside-tasuki-gap)
- similar to: [Rising Window](#rising-window)
- similar to: [Upside Gap Three Methods](#upside-gap-three-methods)

### Downside Tasuki Gap

![Downside Tasuki Gap](patterns/downside_tasuki_gap.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish continuation | 3 | down | signal | `CDLTASUKIGAP` |

In a decline, two red candles with a gap between their bodies. Then a green candle closes into the gap, but the gap stays open.

**Rules**

1. The prior trend is down.
2. Candles 1 and 2 are red, and the body of candle 2 is lower than the body of candle 1.
3. Candle 3 is green and opens inside the body of candle 2.
4. Candle 3 closes higher than the open of candle 2, but lower than the body of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Upside Tasuki Gap](#upside-tasuki-gap)
- similar to: [Downside Gap Three Methods](#downside-gap-three-methods)
- similar to: [Falling Window](#falling-window)

### Upside Gap Three Methods

![Upside Gap Three Methods](patterns/upside_gap_three_methods.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish continuation | 3 | up | signal | `CDLXSIDEGAP3METHODS` |

In a rise, two long green candles with a gap between their bodies, then a red candle that closes the gap. Buyers keep control.

**Rules**

1. The prior trend is up.
2. Candles 1 and 2 are green with long bodies.
3. The body of candle 2 is higher than the body of candle 1.
4. Candle 3 is red and opens inside the body of candle 2.
5. Candle 3 closes inside the body of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Downside Gap Three Methods](#downside-gap-three-methods)
- similar to: [Upside Tasuki Gap](#upside-tasuki-gap)

### Downside Gap Three Methods

![Downside Gap Three Methods](patterns/downside_gap_three_methods.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish continuation | 3 | down | signal | `CDLXSIDEGAP3METHODS` |

In a decline, two long red candles with a gap between their bodies, then a green candle that closes the gap. Sellers keep control.

**Rules**

1. The prior trend is down.
2. Candles 1 and 2 are red with long bodies.
3. The body of candle 2 is lower than the body of candle 1.
4. Candle 3 is green and opens inside the body of candle 2.
5. Candle 3 closes inside the body of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Upside Gap Three Methods](#upside-gap-three-methods)
- similar to: [Downside Tasuki Gap](#downside-tasuki-gap)

### Bullish Side-by-Side White Lines

![Bullish Side-by-Side White Lines](patterns/bullish_side_by_side_white_lines.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish continuation | 3 | up | signal | `CDLGAPSIDESIDEWHITE` |

In a rise, a gap higher, then two green candles of similar size that open at the same price. The rise continues.

**Rules**

1. The prior trend is up.
2. Candles 1, 2 and 3 are green.
3. The body of candle 2 is higher than the body of candle 1.
4. Candle 3 opens at the same price as candle 2.
5. The body of candle 3 is within 30% of the size of the body of candle 2.
6. The body of candle 3 stays higher than the body of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Upside Gap Side-by-Side White Lines

**Links**

- opposite: [Bearish Side-by-Side White Lines](#bearish-side-by-side-white-lines)
- similar to: [Rising Window](#rising-window)

### Bearish Side-by-Side White Lines

![Bearish Side-by-Side White Lines](patterns/bearish_side_by_side_white_lines.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish continuation | 3 | down | signal | `CDLGAPSIDESIDEWHITE` |

In a decline, a gap lower, then two green candles of similar size that open at the same price. The bounce is weak, and the decline continues.

**Rules**

1. The prior trend is down.
2. Candle 1 is red. Candles 2 and 3 are green.
3. The body of candle 2 is lower than the body of candle 1.
4. Candle 3 opens at the same price as candle 2.
5. The body of candle 3 is within 30% of the size of the body of candle 2.
6. The body of candle 3 stays lower than the body of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Downside Gap Side-by-Side White Lines

**Links**

- opposite: [Bullish Side-by-Side White Lines](#bullish-side-by-side-white-lines)
- similar to: [Falling Window](#falling-window)

### Bullish Island Reversal

![Bullish Island Reversal](patterns/bullish_island_reversal.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 3 or more | down | signal | - |

After a decline, a gap lower, a group of 1 to 5 candles, then a gap higher. The group stays alone, as an island.

**Rules**

1. The prior trend is down.
2. The next 1 to 5 candles after candle 1 make the island.
3. Every high of the island is lower than the low of candle 1.
4. The last candle has a low higher than every high of the island.

**Confirmation:** The next close is higher than the last close of the pattern.

**Note:** The match starts at the last candle before the first gap.

**Other names:** Island Bottom

**Links**

- opposite: [Bearish Island Reversal](#bearish-island-reversal)
- builds on: [Falling Window](#falling-window)
- builds on: [Rising Window](#rising-window)
- similar to: [Bullish Abandoned Baby](#bullish-abandoned-baby)

### Bearish Island Reversal

![Bearish Island Reversal](patterns/bearish_island_reversal.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 3 or more | up | signal | - |

After a rise, a gap higher, a group of 1 to 5 candles, then a gap lower. The group stays alone, as an island.

**Rules**

1. The prior trend is up.
2. The next 1 to 5 candles after candle 1 make the island.
3. Every low of the island is higher than the high of candle 1.
4. The last candle has a high lower than every low of the island.

**Confirmation:** The next close is lower than the last close of the pattern.

**Note:** The match starts at the last candle before the first gap.

**Other names:** Island Top

**Links**

- opposite: [Bullish Island Reversal](#bullish-island-reversal)
- builds on: [Falling Window](#falling-window)
- builds on: [Rising Window](#rising-window)
- similar to: [Bearish Abandoned Baby](#bearish-abandoned-baby)

## Long reversals

Patterns of four or five candles that turn a trend.

```mermaid
flowchart LR
  three_black_crows["Three Black Crows"]
  bullish_breakaway["Bullish Breakaway"]
  bearish_breakaway["Bearish Breakaway"]
  ladder_bottom["Ladder Bottom"]
  concealing_baby_swallow["Concealing Baby Swallow"]
  bullish_breakaway <-->|opposite| bearish_breakaway
  ladder_bottom -. similar .- three_black_crows
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class bullish_breakaway,ladder_bottom,concealing_baby_swallow bull
  class bearish_breakaway bear
  class three_black_crows other
```

### Bullish Breakaway

![Bullish Breakaway](patterns/bullish_breakaway.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 5 | down | signal | `CDLBREAKAWAY` |

After a decline, a long red candle, a gap lower, three candles that continue lower, then a green candle that closes inside the gap.

**Rules**

1. The prior trend is down.
2. Candle 1 is red with a long body.
3. Candle 2 is red and opens lower than the close of candle 1.
4. Candles 3 and 4 each have a lower high and a lower low than the candle before. Candle 4 is red.
5. Candle 5 is green and closes inside the gap.
6. That close is higher than the open of candle 2 and lower than the close of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- opposite: [Bearish Breakaway](#bearish-breakaway)

### Bearish Breakaway

![Bearish Breakaway](patterns/bearish_breakaway.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 5 | up | signal | `CDLBREAKAWAY` |

After a rise, a long green candle, a gap higher, three candles that continue higher, then a red candle that closes inside the gap.

**Rules**

1. The prior trend is up.
2. Candle 1 is green with a long body.
3. Candle 2 is green and opens higher than the close of candle 1.
4. Candles 3 and 4 each have a higher high and a higher low than the candle before. Candle 4 is green.
5. Candle 5 is red and closes inside the gap.
6. That close is lower than the open of candle 2 and higher than the close of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Links**

- opposite: [Bullish Breakaway](#bullish-breakaway)

### Ladder Bottom

![Ladder Bottom](patterns/ladder_bottom.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 5 | down | signal | `CDLLADDERBOTTOM` |

After a decline, three red candles that step lower, a red candle with an upper shadow, then a green candle that closes higher.

**Rules**

1. The prior trend is down.
2. Candles 1, 2 and 3 are red, and each opens and closes lower than the candle before it.
3. Candle 4 is red, and its upper shadow is at least 25% of its range.
4. Candle 5 is green. It opens higher than the open of candle 4 and closes higher than the high of candle 4.

**Confirmation:** The next close is higher than the last close of the pattern.

**Links**

- similar to: [Three Black Crows](#three-black-crows)

### Concealing Baby Swallow

![Concealing Baby Swallow](patterns/concealing_baby_swallow.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 4 | down | signal | `CDLCONCEALBABYSWALL` |

After a decline, two red candles with no shadows, then a small red candle that the fourth red candle covers. Sellers lose force.

**Rules**

1. The prior trend is down.
2. Candles 1 and 2 are red with no shadows.
3. Candle 3 is red and opens lower than the close of candle 2.
4. The high of candle 3 is higher than the close of candle 2.
5. Candle 4 is red. It opens higher than the high of candle 3 and closes lower than the low of candle 3.

**Confirmation:** The next close is higher than the last close of the pattern.

## Price-action setups

Bar patterns that use highs, lows and closes, not body colors.

```mermaid
flowchart LR
  bullish_engulfing["Bullish Engulfing"]
  bearish_engulfing["Bearish Engulfing"]
  bullish_harami["Bullish Harami"]
  bearish_harami["Bearish Harami"]
  rising_three_methods["Rising Three Methods"]
  falling_three_methods["Falling Three Methods"]
  inside_bar["Inside Bar"]
  outside_bar["Outside Bar"]
  bullish_key_reversal["Bullish Key Reversal"]
  bearish_key_reversal["Bearish Key Reversal"]
  bullish_hikkake["Bullish Hikkake"]
  bearish_hikkake["Bearish Hikkake"]
  bullish_j_hook["Bullish J-Hook"]
  bearish_j_hook["Bearish J-Hook"]
  bullish_key_reversal <-->|opposite| bearish_key_reversal
  bullish_hikkake <-->|opposite| bearish_hikkake
  bullish_j_hook <-->|opposite| bearish_j_hook
  bullish_hikkake -->|builds on| inside_bar
  bearish_hikkake -->|builds on| inside_bar
  inside_bar -. similar .- bullish_harami
  inside_bar -. similar .- bearish_harami
  outside_bar -. similar .- bullish_engulfing
  outside_bar -. similar .- bearish_engulfing
  bullish_key_reversal -. similar .- outside_bar
  bearish_key_reversal -. similar .- outside_bar
  bullish_j_hook -. similar .- rising_three_methods
  bearish_j_hook -. similar .- falling_three_methods
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class bullish_key_reversal,bullish_hikkake,bullish_j_hook bull
  class bearish_key_reversal,bearish_hikkake,bearish_j_hook bear
  class inside_bar,outside_bar flat
  class bullish_engulfing,bearish_engulfing,bullish_harami,bearish_harami,rising_three_methods,falling_three_methods other
```

### Inside Bar

![Inside Bar](patterns/inside_bar.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 2 | any | shape | - |

The range of candle 2 is inside the range of candle 1. The market is quiet before its next move.

**Rules**

1. The high of candle 2 is lower than the high of candle 1.
2. The low of candle 2 is higher than the low of candle 1.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Other names:** Inside Day

**Links**

- used by: [Bearish Hikkake](#bearish-hikkake)
- used by: [Bullish Hikkake](#bullish-hikkake)
- similar to: [Bearish Harami](#bearish-harami)
- similar to: [Bullish Harami](#bullish-harami)

### Outside Bar

![Outside Bar](patterns/outside_bar.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| indecision | 2 | any | shape | - |

The range of candle 2 covers the full range of candle 1. The market tested both sides.

**Rules**

1. The high of candle 2 is higher than the high of candle 1.
2. The low of candle 2 is lower than the low of candle 1.

**Confirmation:** No confirmation rule. The next candles set the direction.

**Other names:** Outside Day, Engulfing Bar

**Links**

- similar to: [Bearish Engulfing](#bearish-engulfing)
- similar to: [Bearish Key Reversal](#bearish-key-reversal)
- similar to: [Bullish Engulfing](#bullish-engulfing)
- similar to: [Bullish Key Reversal](#bullish-key-reversal)

### Bullish Key Reversal

![Bullish Key Reversal](patterns/bullish_key_reversal.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish reversal | 2 | down | signal | - |

After a decline, the candle makes a new low and then closes higher than the high of the candle before it. Buyers took back all the loss.

**Rules**

1. The prior trend is down.
2. The low of candle 2 is lower than the low of candle 1.
3. Candle 2 closes higher than the high of candle 1.

**Confirmation:** The next close is higher than the last close of the pattern.

**Other names:** Bullish Key Reversal Day, Bullish Outside Reversal

**Links**

- opposite: [Bearish Key Reversal](#bearish-key-reversal)
- similar to: [Outside Bar](#outside-bar)

### Bearish Key Reversal

![Bearish Key Reversal](patterns/bearish_key_reversal.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish reversal | 2 | up | signal | - |

After a rise, the candle makes a new high and then closes lower than the low of the candle before it. Sellers took back all the gain.

**Rules**

1. The prior trend is up.
2. The high of candle 2 is higher than the high of candle 1.
3. Candle 2 closes lower than the low of candle 1.

**Confirmation:** The next close is lower than the last close of the pattern.

**Other names:** Bearish Key Reversal Day, Bearish Outside Reversal

**Links**

- opposite: [Bullish Key Reversal](#bullish-key-reversal)
- similar to: [Outside Bar](#outside-bar)

### Bullish Hikkake

![Bullish Hikkake](patterns/bullish_hikkake.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish breakout | 4 or more | any | signal | `CDLHIKKAKE` |

An inside bar, a false break lower, then a close higher than the inside bar within 3 bars. Traders who sold the break are trapped.

**Rules**

1. Candle 2 is an inside bar of candle 1.
2. Candle 3 has a lower high and a lower low than candle 2.
3. Within the next 3 candles, a close is higher than the high of candle 2. The match ends on that candle.

**Confirmation:** The next close is higher than the last close of the pattern.

**Note:** Daniel L. Chesler named the pattern. The match is dated on the confirmation candle, so the scan never uses a later price.

**Other names:** Bullish Hikkake Setup, Inside Day False Breakout (bullish)

**Links**

- opposite: [Bearish Hikkake](#bearish-hikkake)
- builds on: [Inside Bar](#inside-bar)

### Bearish Hikkake

![Bearish Hikkake](patterns/bearish_hikkake.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish breakout | 4 or more | any | signal | `CDLHIKKAKE` |

An inside bar, a false break higher, then a close lower than the inside bar within 3 bars. Traders who bought the break are trapped.

**Rules**

1. Candle 2 is an inside bar of candle 1.
2. Candle 3 has a higher high and a higher low than candle 2.
3. Within the next 3 candles, a close is lower than the low of candle 2. The match ends on that candle.

**Confirmation:** The next close is lower than the last close of the pattern.

**Note:** Daniel L. Chesler named the pattern. The match is dated on the confirmation candle, so the scan never uses a later price.

**Other names:** Bearish Hikkake Setup, Inside Day False Breakout (bearish)

**Links**

- opposite: [Bullish Hikkake](#bullish-hikkake)
- builds on: [Inside Bar](#inside-bar)

### Bullish J-Hook

![Bullish J-Hook](patterns/bullish_j_hook.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bullish continuation | 4 or more | up | signal | - |

In a rise, a short pullback that holds most of the gain, then a close higher than the swing high. The rise starts again.

**Rules**

1. The prior trend is up.
2. The swing high is the highest high of the 20 bars before the last candle.
3. At least 2 bars come between the swing high and the last candle.
4. The pullback after the swing high falls by at least the average range.
5. The pullback keeps at least 38.2% of the rise of the 10 bars up to the swing high.
6. The last candle closes higher than the swing high, for the first time.

**Confirmation:** The next close is higher than the last close of the pattern.

**Note:** The J-hook is a chart pattern. The prior trend is the trend at the bar before the swing high.

**Other names:** J-Hook

**Links**

- opposite: [Bearish J-Hook](#bearish-j-hook)
- similar to: [Rising Three Methods](#rising-three-methods)

### Bearish J-Hook

![Bearish J-Hook](patterns/bearish_j_hook.svg)

| Signal | Candles | Prior trend | Role | TA-Lib |
| --- | --- | --- | --- | --- |
| bearish continuation | 4 or more | down | signal | - |

In a decline, a short bounce that holds most of the loss, then a close lower than the swing low. The decline starts again.

**Rules**

1. The prior trend is down.
2. The swing low is the lowest low of the 20 bars before the last candle.
3. At least 2 bars come between the swing low and the last candle.
4. The bounce after the swing low rises by at least the average range.
5. The bounce keeps at least 38.2% of the decline of the 10 bars up to the swing low.
6. The last candle closes lower than the swing low, for the first time.

**Confirmation:** The next close is lower than the last close of the pattern.

**Note:** The mirror form of the bullish J-hook. The prior trend is the trend at the bar before the swing low.

**Other names:** Inverted J-Hook

**Links**

- opposite: [Bullish J-Hook](#bullish-j-hook)
- similar to: [Falling Three Methods](#falling-three-methods)

## References

- Steve Nison. Japanese Candlestick Charting Techniques, 2nd edition. New York Institute of Finance, 2001.
- Gregory L. Morris. Candlestick Charting Explained, 3rd edition. McGraw-Hill, 2006.
- Thomas N. Bulkowski. Encyclopedia of Candlestick Charts. Wiley, 2008. Test results at thepatternsite.com.
- Daniel L. Chesler. Trading False Moves with the Hikkake Pattern. Active Trader, April 2004.
- TA-Lib pattern recognition functions (CDL...): https://ta-lib.github.io/function.html
