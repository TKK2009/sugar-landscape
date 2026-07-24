
# The Sugar Landscape

An analysis of sugar across 1,143 dessert items from five national chains.

**Question:** How much sugar is in a dessert order, how much of that depends on the
chain versus the portion size, and does the industry disclose enough for anyone to find out?

## Findings

1. Ice cream is ice cream. Sugar density varies only about 17 percent across all five
   chains (19.9 to 23.2 g per 100 g).
2. Portion size decides everything. Sugar scales near-linearly with serving size at
   every chain. There is no per-scoop benefit to ordering large.
3. The same 97 Cold Stone flavors cross zero guidelines at the smallest size and all
   three at the largest (16 g to 63 g added sugar).
4. Published guidelines disagree. One standard scoop is 54 percent (FDA), 75 percent
   (AHA men), or 108 percent (AHA women) of a daily added-sugar limit.
5. Two of five chains publish no added-sugar data at all. Their nutrition guides date
   to 2015 and 2021.

## Data

All data is first-party, taken from each company's own published nutrition documents.
No third-party aggregators were used. No value was estimated or inferred; unpublished
fields are left blank.

| Chain | Items | Added sugar published | Guide date |
|---|---|---|---|
| Cold Stone Creamery | 518 | 440 (bases only) | n/a |
| Baskin-Robbins | 315 | 315 | Jun 2026 |
| Haagen-Dazs | 25 | 25 | ~Mar 2021 |
| Dairy Queen | 139 | 0 | Jan 2021 |
| Culver's | 146 | 0 | 2015 |

Every row in `data/all_chains.csv` carries a source URL and effective date.

## Method

Each chain's published nutrition document was parsed into a clean per-chain CSV, then
reconciled into a unified dataset with a common schema. Every parsed row was re-checked
against its original source before analysis.

## Limitations

- Cold Stone appears to carry the most sugar at its largest size largely because it is
  the only chain publishing a 340 g serving. This is a disclosure artifact, not a
  difference in the product.
- Culver's and Dairy Queen publish only two base flavors each and are excluded from
  distribution comparisons.
- Source documents differ in age, from 2015 to 2026.
- Total sugar includes naturally occurring lactose. Comparisons against added-sugar
  guidelines use only the added-sugar column.

## Files

- `data/all_chains.csv` unified dataset, 1,143 rows
- `data/*.csv` per-chain parsed data
- `scripts/` parsers and analysis

Reference values: FDA Daily Value for added sugars 50 g. American Heart Association
limits 36 g for men and 25 g for women.

