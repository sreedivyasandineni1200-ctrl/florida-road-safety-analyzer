# 🗺️ Florida Road Safety Analyzer

A GIS data analysis and visualization project that pulls **live crash data from the Florida Department of Transportation (FDOT)** public API, performs spatial analysis to identify high-risk corridors, and generates an interactive HTML map and summary report.

> Built as a portfolio project demonstrating GIS data pipeline development, spatial analysis, and web-based map production using real Florida transportation data — skills directly aligned with infrastructure GIS work.

---

## 📸 Output Preview

| Interactive Heatmap | County Risk Chart | Severity Breakdown |
|---|---|---|
| `outputs/florida_crash_map.html` | `outputs/crash_analysis_charts.png` | `outputs/crash_analysis_report.txt` |

---

## 🔍 What This Project Does

1. **Data Ingestion** — Connects to FDOT's live ArcGIS REST API (`gis.fdot.gov`) and fetches up to 2,000 crash records with geolocation, severity, weather, and road condition data
2. **Data Conversion & Cleaning** — Converts raw JSON API response → Pandas DataFrame → GeoPandas GeoDataFrame (point geometry, EPSG:4326)
3. **Spatial Analysis** — Aggregates crashes by county, calculates severity-weighted hotspot scores, identifies high-risk corridors
4. **Map Production** — Generates a multi-layer interactive Folium map with:
   - Severity-weighted heatmap layer
   - Clustered fatal crash markers with popups
   - Summary statistics overlay
5. **Reporting** — Outputs a PNG chart dashboard and a plain-text summary report

---

## 🛠️ Tech Stack

| Tool | Purpose |
|---|---|
| `Python` | Core language |
| `Pandas / NumPy` | Data cleaning, aggregation, analysis |
| `GeoPandas` | Spatial data handling, GeoDataFrame, CRS management |
| `Folium` | Interactive web map generation (Leaflet.js wrapper) |
| `Matplotlib / Seaborn` | Chart production |
| `Requests` | Live API data fetching from FDOT ArcGIS REST |
| `Shapely` | Point geometry creation |

---

## 📁 Project Structure

```
florida-road-safety-analyzer/
│
├── analyze.py              # Main pipeline: fetch → clean → analyze → visualize
├── requirements.txt        # Python dependencies
├── README.md
│
├── data/                   # (Optional) cached local data files
│
└── outputs/                # Generated on run
    ├── florida_crash_map.html       # Interactive map (open in browser)
    ├── crash_analysis_charts.png    # Summary charts
    └── crash_analysis_report.txt    # Text report
```

---

## 🚀 Getting Started

### 1. Clone the repo
```bash
git clone https://github.com/YOUR_USERNAME/florida-road-safety-analyzer.git
cd florida-road-safety-analyzer
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

> **Note on GeoPandas on Windows:** If you hit install issues, use conda:
> ```bash
> conda install geopandas
> ```

### 3. Run the analysis
```bash
python analyze.py
```

### 4. View results
Open `outputs/florida_crash_map.html` in any browser for the interactive map.

---

## 📊 Sample Output

```
=======================================================
  FLORIDA ROAD SAFETY ANALYZER
  Divya Sree Sandineni | FDOT Open Data
=======================================================

[1/5] Fetching crash data from FDOT API...
    ✓ Fetched 2,000 crash records
[2/5] Cleaning and enriching data...
    ✓ 1,987 valid records after cleaning
[3/5] Running spatial analysis...
    ✓ Top risk county: MIAMI-DADE (312 crashes)
[4/5] Generating interactive map...
    ✓ Interactive map saved → outputs/florida_crash_map.html
[5/5] Generating charts and report...
    ✓ Charts saved → outputs/crash_analysis_charts.png
    ✓ Report saved → outputs/crash_analysis_report.txt

=======================================================
  ANALYSIS COMPLETE
=======================================================
```

---

## 🌐 Data Source

**FDOT State Safety Office — ArcGIS REST API**
- URL: `https://gis.fdot.gov/arcgis/rest/services/sso/ssogis/MapServer`
- Portal: [FDOT Open Data Hub](https://gis-fdot.opendata.arcgis.com)
- Data is publicly available and updated weekly from FLHSMV crash records

---

## 🔮 Future Enhancements

- [ ] Add FDOT road network shapefile overlay to map crash density per road segment
- [ ] Integrate ArcGIS Python API (`arcpy`) for ESRI-native analysis
- [ ] Add PowerBI dashboard export via REST API
- [ ] Add time-series animation showing crash trends by month
- [ ] Extend to all Florida counties with batch API pagination

---

## 👩‍💻 Author

**Divya Sree Sandineni**
Software Engineer | GIS & Geospatial Data Developer
Orlando, FL | [LinkedIn](#) | [GitHub](#)

---

## 📄 License

MIT License — free to use, fork, and build upon.
