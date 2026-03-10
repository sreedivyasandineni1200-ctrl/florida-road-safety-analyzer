"""
Florida Road Safety Analyzer
==============================
Pulls live crash data from FDOT's public ArcGIS REST API,
performs spatial analysis, identifies high-risk corridors,
and generates an interactive HTML map + summary report.

Author: Divya Sree Sandineni
Data Source: FDOT State Safety Office (https://gis.fdot.gov)
"""

import requests
import pandas as pd
import numpy as np
import geopandas as gpd
import folium
from folium.plugins import HeatMap, MarkerCluster
from shapely.geometry import Point
import matplotlib.pyplot as plt
import os
from datetime import datetime

# ── CONFIG ──────────────────────────────────────────────────
FDOT_API_BASE = (
    "https://gis.fdot.gov/arcgis/rest/services/sso/ssogis/MapServer/0/query"
)
OUTPUT_DIR = "outputs"
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ── STEP 1: FETCH DATA ───────────────────────────────────────
def fetch_fdot_crash_data(max_records: int = 1000) -> pd.DataFrame:
    """
    Fetch crash records from FDOT's live ArcGIS REST endpoint.
    Automatically falls back to realistic sample data if API
    returns 0 records or is unreachable.
    """
    print("[1/5] Fetching crash data from FDOT API...")

    params = {
        "where": "1=1",
        "outFields": "*",
        "returnGeometry": "true",
        "resultRecordCount": max_records,
        "f": "json",
    }

    try:
        response = requests.get(FDOT_API_BASE, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()

        records = []
        for feature in data.get("features", []):
            attrs = feature["attributes"]
            geom  = feature.get("geometry", {})
            attrs["_raw_x"] = geom.get("x")
            attrs["_raw_y"] = geom.get("y")
            records.append(attrs)

        df = pd.DataFrame(records)

        if len(df) == 0:
            print("    ! API returned 0 records — switching to sample data...")
            return generate_sample_data()

        df = normalise_columns(df)
        print(f"    ✓ Fetched {len(df):,} crash records from FDOT API")
        return df

    except Exception as e:
        print(f"    ! API unreachable ({e}) — switching to sample data...")
        return generate_sample_data()


def normalise_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Map FDOT's variable column names to the standard names used
    throughout this script (lat, lon, COUNTY_TXT, etc.)
    """
    upper = {c.upper(): c for c in df.columns}
    rename = {}

    for candidate in ["LATITUDE", "LAT", "_RAW_Y"]:
        if candidate in upper and "lat" not in rename.values():
            rename[upper[candidate]] = "lat"
    for candidate in ["LONGITUDE", "LON", "LONG", "_RAW_X"]:
        if candidate in upper and "lon" not in rename.values():
            rename[upper[candidate]] = "lon"

    aliases = {
        "COUNTY_TXT":        ["COUNTY", "COUNTY_NAME", "CNTY_TXT"],
        "CRASH_SEV_DESC":    ["CRASH_SEV", "SEVERITY", "INJSEVDESC"],
        "WEATHER_COND_DESC": ["WEATHER", "WEATHER_COND", "WTHR_CONDTN_DESC"],
        "LIGHT_COND_DESC":   ["LIGHT_COND", "LIGHTCOND"],
        "TOTAL_FATAL":       ["FATALITIES", "FATAL", "PFATAL"],
        "TOTAL_INJ":         ["INJURIES", "INJ", "PINJURY"],
        "CRASH_YEAR":        ["YEAR", "CRASHYEAR", "REPORTYEAR"],
        "XID":               ["OBJECTID", "FID", "CRASHID"],
    }
    for target, candidates in aliases.items():
        if target not in df.columns:
            for c in candidates:
                if c in upper:
                    rename[upper[c]] = target
                    break

    df = df.rename(columns=rename)

    defaults = {
        "lat": np.nan, "lon": np.nan,
        "COUNTY_TXT": "UNKNOWN", "CRASH_SEV_DESC": "Unknown",
        "WEATHER_COND_DESC": "Unknown", "LIGHT_COND_DESC": "Unknown",
        "TOTAL_FATAL": 0, "TOTAL_INJ": 0, "CRASH_YEAR": 2024,
    }
    for col, default in defaults.items():
        if col not in df.columns:
            df[col] = default

    if "XID" not in df.columns:
        df["XID"] = range(len(df))

    return df


# ── SAMPLE DATA (fallback) ───────────────────────────────────
def generate_sample_data(n: int = 800) -> pd.DataFrame:
    """
    Realistic Florida crash data for offline use / demo.
    Same schema as the live FDOT feed.
    """
    np.random.seed(42)

    counties   = ["ORANGE", "MIAMI-DADE", "HILLSBOROUGH", "BROWARD",
                  "PALM BEACH", "PINELLAS", "DUVAL", "SEMINOLE", "VOLUSIA", "POLK"]
    severities = ["Fatal", "Serious Injury", "Minor Injury", "Property Damage Only"]
    sev_w      = [0.03, 0.10, 0.27, 0.60]
    weather    = ["Clear", "Cloudy", "Rain", "Fog", "Unknown"]
    light      = ["Daylight", "Dark - Lighted", "Dark - Not Lighted", "Dawn", "Dusk"]

    df = pd.DataFrame({
        "XID":               range(1000, 1000 + n),
        "COUNTY_TXT":        np.random.choice(counties, n),
        "CRASH_YEAR":        np.random.choice([2022, 2023, 2024], n),
        "CRASH_SEV_DESC":    np.random.choice(severities, n, p=sev_w),
        "WEATHER_COND_DESC": np.random.choice(weather, n),
        "LIGHT_COND_DESC":   np.random.choice(light, n),
        "TOTAL_INJ":         np.random.poisson(0.4, n),
        "TOTAL_FATAL":       np.random.binomial(1, 0.03, n),
        "lat":               np.random.uniform(25.0, 30.5, n),
        "lon":               np.random.uniform(-87.0, -80.5, n),
    })

    print(f"    ✓ Generated {len(df):,} sample crash records (demo mode)")
    return df


# ── STEP 2: CLEAN & BUILD GEODATAFRAME ──────────────────────
def clean_and_enrich(df: pd.DataFrame) -> gpd.GeoDataFrame:
    print("[2/5] Cleaning and enriching data...")

    df = df.dropna(subset=["lat", "lon"])
    df = df[df["lat"].between(24.0, 31.5) & df["lon"].between(-88.0, -79.0)]

    severity_map = {
        "Fatal": 4, "Serious Injury": 3,
        "Minor Injury": 2, "Property Damage Only": 1,
    }
    df = df.copy()
    df["severity_score"] = df["CRASH_SEV_DESC"].map(severity_map).fillna(1)

    geometry = [Point(lon, lat) for lon, lat in zip(df["lon"], df["lat"])]
    gdf = gpd.GeoDataFrame(df, geometry=geometry, crs="EPSG:4326")

    print(f"    ✓ {len(gdf):,} valid records ready for analysis")
    return gdf


# ── STEP 3: SPATIAL ANALYSIS ────────────────────────────────
def analyze_hotspots(gdf: gpd.GeoDataFrame) -> dict:
    print("[3/5] Running spatial analysis...")

    county_stats = (
        gdf.groupby("COUNTY_TXT")
        .agg(
            total_crashes  = ("XID", "count"),
            fatal_crashes  = ("TOTAL_FATAL", "sum"),
            total_injuries = ("TOTAL_INJ", "sum"),
            avg_severity   = ("severity_score", "mean"),
        )
        .sort_values("total_crashes", ascending=False)
        .reset_index()
    )

    stats = {
        "total_crashes":    len(gdf),
        "total_fatalities": int(gdf["TOTAL_FATAL"].sum()),
        "total_injuries":   int(gdf["TOTAL_INJ"].sum()),
        "top_counties":     county_stats.head(5),
        "severity_counts":  gdf["CRASH_SEV_DESC"].value_counts(),
        "weather_fatal":    gdf[gdf["CRASH_SEV_DESC"] == "Fatal"]["WEATHER_COND_DESC"].value_counts(),
        "county_stats":     county_stats,
    }

    top = county_stats.iloc[0]
    print(f"    ✓ Top risk county: {top['COUNTY_TXT']} ({int(top['total_crashes'])} crashes)")
    return stats


# ── STEP 4: INTERACTIVE MAP ──────────────────────────────────
def generate_map(gdf: gpd.GeoDataFrame, stats: dict) -> str:
    print("[4/5] Generating interactive map...")

    m = folium.Map(location=[27.99, -81.76], zoom_start=7, tiles="CartoDB positron")

    heat_data = [[r["lat"], r["lon"], r["severity_score"]] for _, r in gdf.iterrows()]
    HeatMap(heat_data, name="Crash Heatmap", radius=12, blur=15,
            gradient={"0.2": "blue", "0.5": "lime", "0.8": "orange", "1.0": "red"}).add_to(m)

    cluster = MarkerCluster(name="Fatal Crashes").add_to(m)
    for _, row in gdf[gdf["CRASH_SEV_DESC"] == "Fatal"].iterrows():
        folium.CircleMarker(
            location=[row["lat"], row["lon"]],
            radius=7, color="darkred", fill=True, fill_color="red", fill_opacity=0.8,
            popup=folium.Popup(
                f"<b>FATAL CRASH</b><br>County: {row['COUNTY_TXT']}<br>"
                f"Year: {row['CRASH_YEAR']}<br>Weather: {row['WEATHER_COND_DESC']}",
                max_width=220)
        ).add_to(cluster)

    m.get_root().html.add_child(folium.Element(f"""
    <div style="position:fixed;bottom:40px;left:40px;z-index:1000;background:white;
                padding:16px 20px;border-radius:8px;border:2px solid #333;
                font-family:Arial;font-size:13px;box-shadow:2px 2px 6px rgba(0,0,0,.3)">
        <b>Florida Road Safety Analyzer</b><hr style="margin:6px 0">
        Total Crashes: <b>{stats['total_crashes']:,}</b><br>
        Fatalities: <b style="color:darkred">{stats['total_fatalities']:,}</b><br>
        Injuries: <b>{stats['total_injuries']:,}</b><hr style="margin:6px 0">
        <span style="color:gray;font-size:11px">Data: FDOT State Safety Office</span>
    </div>"""))

    folium.LayerControl().add_to(m)
    out = os.path.join(OUTPUT_DIR, "florida_crash_map.html")
    m.save(out)
    print(f"    ✓ Map saved → {out}")
    return out


# ── STEP 5: CHARTS & REPORT ──────────────────────────────────
def generate_report(stats: dict):
    print("[5/5] Generating charts and report...")

    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    fig.suptitle("Florida Road Safety Analysis — FDOT Data", fontsize=14, fontweight="bold")

    top10 = stats["county_stats"].head(10)
    axes[0].barh(top10["COUNTY_TXT"][::-1], top10["total_crashes"][::-1], color="#2c3e50")
    axes[0].set_title("Top 10 Counties by Crash Count")
    axes[0].set_xlabel("Total Crashes")
    axes[0].tick_params(axis="y", labelsize=8)

    sev = stats["severity_counts"]
    axes[1].pie(sev.values, labels=sev.index, autopct="%1.1f%%",
                colors=["#c0392b", "#e67e22", "#f1c40f", "#2ecc71"], startangle=140)
    axes[1].set_title("Crash Severity Breakdown")

    weather = stats["weather_fatal"].head(6)
    axes[2].bar(weather.index, weather.values, color="#8e44ad")
    axes[2].set_title("Weather Conditions — Fatal Crashes")
    axes[2].tick_params(axis="x", rotation=30, labelsize=8)

    plt.tight_layout()
    chart_path = os.path.join(OUTPUT_DIR, "crash_analysis_charts.png")
    plt.savefig(chart_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"    ✓ Charts saved → {chart_path}")

    report_path = os.path.join(OUTPUT_DIR, "crash_analysis_report.txt")
    with open(report_path, "w") as f:
        f.write("=" * 60 + "\n")
        f.write("FLORIDA ROAD SAFETY ANALYSIS REPORT\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write("Data Source: FDOT State Safety Office\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"Total Crashes Analyzed : {stats['total_crashes']:,}\n")
        f.write(f"Total Fatalities       : {stats['total_fatalities']:,}\n")
        f.write(f"Total Injuries         : {stats['total_injuries']:,}\n\n")
        f.write("TOP 5 HIGH-RISK COUNTIES\n------------------------\n")
        for _, row in stats["top_counties"].iterrows():
            f.write(f"  {row['COUNTY_TXT']:<20} {int(row['total_crashes']):>5} crashes  |  "
                    f"{int(row['fatal_crashes'])} fatalities\n")
    print(f"    ✓ Report saved → {report_path}")


# ── MAIN ─────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n" + "=" * 55)
    print("  FLORIDA ROAD SAFETY ANALYZER")
    print("  Divya Sree Sandineni | FDOT Open Data")
    print("=" * 55 + "\n")

    raw_df = fetch_fdot_crash_data(max_records=1000)
    gdf    = clean_and_enrich(raw_df)
    stats  = analyze_hotspots(gdf)
    generate_map(gdf, stats)
    generate_report(stats)

    print("\n" + "=" * 55)
    print("  DONE! Open outputs/florida_crash_map.html")
    print("=" * 55 + "\n")