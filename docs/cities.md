# CoolSite – city selection

The source of truth is `data/seed/city_list_all.csv` (one row per city, with a `reason`); `src/build_cities.py` adds coordinates, timezone and climate class → `data/seed/cities_all.csv`.

CoolSite uses **two scopes with two different purposes**:

| Scope | Cities | Purpose |
|---|---|---|
| `project` | 23 European cities | the main story: FLAP-D hubs vs. challengers |
| `outlook` | 83 global cities | shows that the method scales beyond Europe; not part of the main story |

## 1. Project scope (23 cities)

**Baseline – the 5 FLAP-D hubs** (Frankfurt, London, Amsterdam, Paris, Dublin). They hold three quarters of the compute capacity installed in Europe, and a new grid connection there can take more than seven years (Banque de France, Eco Notepad 470, text and Chart 1).

**Challengers – 18 cities.** A challenger must meet both conditions:

1. **It is an existing or emerging data-centre market.** 17 of the 18 challengers are on the list of *Included Markets* of Cushman & Wakefield's *Global Data Center Market Comparison 2026* (p. 5); 14 of them are also ranked in a regional top-10 list. Berlin and Warsaw also appear among the main European hubs in Banque de France, Eco Notepad 470, Chart 1. Only Luleå is not a market.
2. **Together, the challengers cover Europe's climate types** (Köppen: BSk cold semi-arid, Cfa humid subtropical, Cfb oceanic, Cfc subpolar oceanic, Csa hot-summer Mediterranean, Csb warm-summer Mediterranean, Dfb humid continental, Dfc subarctic) and its regions: north, south, centre and east.

**Climate extremes.** Luleå (subarctic; a Meta data centre with direct outside-air cooling, [Condair](https://www.condair.com/en/solutions/projects-and-references/condair-humidifies-facebook)) and Lisbon (Atlantic Mediterranean) were added to cover the cold and the mild-Mediterranean ends of the range. Lisbon is also a data-centre market (C&W 2026, included markets); Luleå is not a market – it is in the list only for its climate.

**Not used for selection: the C&W rank.** The C&W web page says the report compares 107 markets on 24 variables, but it does not explain how markets are assigned to tiers. The report is used only to confirm that a city is a real data-centre market; tier and rank are kept as descriptive columns (`cw2026_tier`, `cw2026_rank`), comparable only within the same region and tier.

<img src="figures/07_study_area_map.png" alt="CoolSite study area: 23 European cities grouped by the evidence for each city" width="1000">

| City | Country | Zone | Group | Climate (Köppen) | Evidence: why it is on the list |
|---|---|---|---|---|---|
| Frankfurt | DE | EU | FLAP-D | Cfb (oceanic) | BdF Chart 1: grid wait > 7 years · C&W 2026 Fundamentals #9 |
| London | GB | non-EU | FLAP-D | Cfb (oceanic) | BdF Chart 1: grid wait > 7 years · C&W 2026 Fundamentals #8 |
| Amsterdam | NL | EU | FLAP-D | Cfb (oceanic) | C&W 2026 included market · BdF Chart 1: grid wait > 7 years |
| Paris | FR | EU | FLAP-D | Cfb (oceanic) | C&W 2026 Primary #10 · BdF Chart 1: 2–4 years |
| Dublin | IE | EU | FLAP-D | Cfb (oceanic) | C&W 2026 included market · BdF Chart 1: grid wait > 7 years |
| Stockholm | SE | EU | challenger | Dfb (humid continental) | C&W 2026 Primary #6 · BdF Chart 1: < 2 years |
| Helsinki | FI | EU | challenger | Dfb (humid continental) | C&W 2026 Primary #1 |
| Copenhagen | DK | EU | challenger | Cfb (oceanic) | C&W 2026 Secondary #5 · BdF Chart 1: moratorium |
| Luleå | SE | EU | challenger | Dfc (subarctic) | climate extreme (coldest) – not a market; Meta site with direct outside-air cooling (Condair) |
| Oslo | NO | EEA | challenger | Dfb (humid continental) | C&W 2026 Primary #2 · BdF Chart 1: < 2 years |
| Reykjavik | IS | EEA | challenger | Cfc (subpolar oceanic) | C&W 2026 Secondary #1 |
| Madrid | ES | EU | challenger | BSk (cold semi-arid) | C&W 2026 Primary #5 · BdF Chart 1: 4–7 years |
| Barcelona | ES | EU | challenger | Csa (hot-summer Mediterranean) | C&W 2026 Tertiary #6 |
| Lisbon | PT | EU | challenger | Csb (warm-summer Mediterranean) | C&W 2026 included market; added for the mild Atlantic climate |
| Milan | IT | EU | challenger | Cfa (humid subtropical) | C&W 2026 Primary #4 · BdF Chart 1: 4–7 years |
| Marseille | FR | EU | challenger | Csa (hot-summer Mediterranean) | C&W 2026 Tertiary #1 |
| Athens | GR | EU | challenger | Csa (hot-summer Mediterranean) | C&W 2026 Secondary #3 |
| Berlin | DE | EU | challenger | Cfb (oceanic) | C&W 2026 included market · BdF Chart 1: grid wait 4–7 years |
| Warsaw | PL | EU | challenger | Dfb (humid continental) | C&W 2026 included market · BdF Chart 1: grid wait 2–4 years |
| Vienna | AT | EU | challenger | Cfb (oceanic) | C&W 2026 Secondary #2 |
| Brussels | BE | EU | challenger | Cfb (oceanic) | C&W 2026 Tertiary #7 |
| Prague | CZ | EU | challenger | Cfb (oceanic) | C&W 2026 Tertiary #4 |
| Zurich | CH | non-EU | challenger | Cfb (oceanic) | C&W 2026 Primary #9 |

Zone = regulatory zone: EU (EU data-centre reporting applies), EEA (Norway, Iceland), non-EU.

## 2. Outlook scope (83 cities)

Americas 40, APAC 30, EMEA 13. All 83 are on the list of *Included Markets* of C&W 2026 (p. 5), checked on 10 Dec 2026; 66 of them are also ranked in a regional top-10 list, and their tier and rank in `cities_all.csv` match the report. C&W names some markets by region, so one city stands for it (e.g. Ashburn for Virginia, Hillsboro for Oregon, Santa Clara for Silicon Valley, Abilene for West Texas, Harrisburg for Pennsylvania). One inconsistency in the report itself: the list of included markets says *Oklahoma City* (new in 2026), while all ranking tables name the market *Tulsa* (Americas Tertiary #4). The 2025 ranks are kept in the `reason` column where they exist. Every check is recorded in the `reason` column of `data/seed/city_list_all.csv`.

## 3. Columns used for selection and filtering

| Column | Meaning |
|---|---|
| `scope` | `project` or `outlook` |
| `my_group` | CoolSite's own grouping: `FLAP-D` / `challenger` (project scope) |
| `regulatory_zone` | EU / EEA / non-EU |
| `cw_region` | Americas / APAC / EMEA |
| `cw2026_tier`, `cw2026_rank` | C&W 2026 tier and rank within its region's top-10 list; empty if not listed |
| `reason` | one-line reason for including the city |

Source: Cushman & Wakefield, *Global Data Center Market Comparison* 2026 (included markets p. 5, regional rankings p. 8) and 2025 (rankings p. 9). Names, tiers and ranks only; see `governance.md`.
