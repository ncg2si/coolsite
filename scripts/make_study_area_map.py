"""Draw docs/figures/07_study_area_map.png: the 23 project cities, grouped by the evidence for each city.

Evidence per city: data/seed/cities_all.csv (my_group, cw2026_tier) and docs/cities.md.
Basemap: Natural Earth low-res, bundled with geopandas < 1.0 (pip install "geopandas==0.14.4").
Run from the repo root: python scripts/make_study_area_map.py
"""

import csv

import geopandas as gpd
import matplotlib.pyplot as plt
from shapely.geometry import Point

SEED = "data/seed/cities_all.csv"
OUT = "docs/figures/07_study_area_map.png"
CRS = "EPSG:3035"  # ETRS89-LAEA Europe

STYLE = {
    "FLAP-D hub": {"marker": "s", "color": "#1F2933", "s": 150},
    "Ranked by Cushman & Wakefield 2026 (top 10)": {"marker": "o", "color": "#1E8C7E", "s": 110},
    "Included in C&W 2026, not ranked": {"marker": "D", "color": "#3B6FB6", "s": 100},
    "Climate extreme (not a market)": {"marker": "^", "color": "#E0663A", "s": 150},
}

# label offsets in metres (EPSG:3035), only where the default would overlap
OFFSETS = {
    "London": (-400e3, -20e3), "Brussels": (-320e3, -120e3), "Amsterdam": (40e3, 40e3),
    "Paris": (-270e3, -60e3), "Frankfurt": (40e3, -80e3), "Barcelona": (40e3, -60e3),
    "Marseille": (-150e3, -110e3), "Zurich": (-290e3, -80e3), "Copenhagen": (50e3, -50e3),
    "Dublin": (-330e3, 30e3), "Lisbon": (-330e3, -20e3), "Oslo": (-180e3, 30e3),
}


def evidence(row):
    if row["my_group"] == "FLAP-D":
        return "FLAP-D hub"
    if row["city"] == "lulea":
        return "Climate extreme (not a market)"
    if row["cw2026_tier"]:
        return "Ranked by Cushman & Wakefield 2026 (top 10)"
    return "Included in C&W 2026, not ranked"


with open(SEED, encoding="utf-8") as f:
    rows = [r for r in csv.DictReader(f) if r["scope"] == "project"]

points = gpd.GeoDataFrame(
    {"name": [r["name"] for r in rows], "group": [evidence(r) for r in rows]},
    geometry=[Point(float(r["lon"]), float(r["lat"])) for r in rows],
    crs="EPSG:4326",
).to_crs(CRS)
world = gpd.read_file(gpd.datasets.get_path("naturalearth_lowres")).to_crs(CRS)

fig, ax = plt.subplots(figsize=(13, 11), dpi=200)
world.plot(ax=ax, color="#ECEEF1", edgecolor="#C5CBD3", linewidth=0.6)
for group, style in STYLE.items():
    sub = points[points["group"] == group]
    ax.scatter(sub.geometry.x, sub.geometry.y, label=f"{group} ({len(sub)})",
               edgecolor="white", linewidth=1.2, zorder=3, **style)
for _, p in points.iterrows():
    dx, dy = OFFSETS.get(p["name"], (45e3, 10e3))
    weight = "bold" if p["group"] == "FLAP-D hub" else "normal"
    ax.text(p.geometry.x + dx, p.geometry.y + dy, p["name"], fontsize=13,
            fontweight=weight, color="#1F2933", zorder=4)

ax.set_xlim(2.55e6, 6.25e6)
ax.set_ylim(1.45e6, 5.35e6)
ax.set_axis_off()
ax.legend(loc="upper left", bbox_to_anchor=(1.0, 0.95), fontsize=12.5, frameon=True,
          framealpha=0.95, edgecolor="#C5CBD3", borderpad=0.9, labelspacing=0.9)
ax.set_title("CoolSite study area: 23 European cities", fontsize=24, fontweight="bold",
             loc="left", color="#1F2933", pad=14)
fig.text(
    0.125, 0.06,
    "Source: Cushman & Wakefield, Global Data Center Market Comparison 2026 (included markets p. 5, rankings p. 8); "
    "FLAP-D grid waits: Banque de France, Eco Notepad 470 (2026), Chart 1.\n"
    "Luleå: added for the coldest climate (Meta data centre with direct outside-air cooling, Condair). "
    "Basemap: Natural Earth. Projection: ETRS89-LAEA (EPSG:3035).",
    fontsize=9.5, color="#5A6573",
)
plt.savefig(OUT, bbox_inches="tight", facecolor="white")
