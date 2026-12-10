# Invisible City — Where to look in Bengaluru

A full-screen map of Bengaluru that shows how long it takes people to reach everyday places — **hospitals, schools, parks, metro stations, and bus stations** — on foot or by car.

**Live demo:** [https://web-kappa-one-87.vercel.app](https://web-kappa-one-87.vercel.app)

---

## What this is

Facility counts alone can mislead. A ward can list many hospitals and still be a long walk for the people who live there.

This app colours Bengaluru’s **street network** by travel time from nearby population cells to the nearest place of each type. You can click a street, read the minutes, follow the route, and jump to wards where the **count looks kinder than the walk**.

Scores are precomputed. The browser never runs Dijkstra on the full road graph.

---

## Why it’s different

| Typical dashboard | Invisible City |
| --- | --- |
| Hex blobs on a blank page | Real basemap + coloured streets |
| “How many hospitals per ward?” | “How long is the walk / drive?” |
| Count-only “underserved” lists | **Hidden Gaps**: count ranks better than travel time |
| Abstract scores | Click → spot card + cream route line |

**Core idea:** access as **minutes on the network**, and the mismatch between **supply counts** and **lived travel time**.

Colour is never the only channel — hover and cards always show minutes.

---

## Features

### Map

- Dark OpenFreeMap basemap fitted to Bengaluru
- Streets coloured pale → deep orange by minutes (Walk or Drive)
- Place chips: Hospitals, Schools, Parks, Metro, Bus stations
- Layers (one at a time): **Streets** · **Area** (hexes) · **Ward gap**
- Intro card on first visit (`?` brings it back)

### Spot card & route

- Click snaps to the nearest ~500 m population cell
- Ward, minutes, “worse than X% of population,” ward average, five place rows, nearest place
- **Walk:** cream line along streets (+ destination dot)
- **Drive:** straight line; minutes are the drive (“The line is straight…”)

### Hidden Gaps

- Collapsed list: wards where the facility count ranks kinder than the walk/drive
- Click flies to the ward, outlines it, opens the card

### Findings

- Tab with five Plotly charts (access, gaps, core/edge rings, car-vs-walk, far wards)
- Optional ward network: each ward points at the ward holding its nearest hospital

More product detail: [`ABOUT.md`](ABOUT.md)

---

## Quick start (run the website)

```bash
cd web
npm install
npm run dev
```

Open the URL Vite prints (usually `http://localhost:5173/`).

Static data for the map already lives in `web/public/data/` (PMTiles, cells, wards, routes, insights, …).

### Production build

```bash
cd web
npm run build
npm run preview
```

### Deploy from GitHub (automatic)

Pushes to `main` deploy production via GitHub Actions (`.github/workflows/deploy.yml`) into the Vercel project **invisible-city**. You do not need to run `vercel` from your laptop for updates — push to GitHub and the site rebuilds.

Vercel root for this app is the `web/` folder. `web/vercel.json` sets PMTiles `Content-Type` and `Accept-Ranges` so byte-range tile reads work.

**Live:** [https://web-kappa-one-87.vercel.app](https://web-kappa-one-87.vercel.app) (also listed under the Vercel project **invisible-city**)

---

## How to use (demo path)

1. Open the site → read the intro → **Okay**
2. Leave **Hospitals** + **Walk** on; notice pale centre vs warmer edges
3. Switch **Drive** — streets go pale (short drives cover more ground)
4. Try **Metro** on Walk — stays warmer (sparse stations)
5. Click a central street, then a southern one; compare minutes on the card
6. Open **Where the count is kinder than the walk** → click the top ward
7. Switch **Area** / **Ward gap**, then back to **Streets**
8. Open **Findings**, skim the charts, expand the network block

| Control | Effect |
| --- | --- |
| Place chips | Recolour map + update sentence / route |
| Walk / Drive | Walk vs free-flow drive minutes |
| Streets / Area / Ward gap | One thematic layer |
| Map click | Spot card (+ route) |
| Gaps row | Fly to ward + card |
| Findings tab | Charts (`#findings`) |
| Esc / × | Close spot card |

---

## Repository layout

```
web/                  Vite + React + MapLibre app (what you deploy)
  public/data/        Browser-ready tiles and JSON
  src/                UI, map, panels, charts
pipeline/             Export + scoring helpers (Python)
  export_web.py       Builds files under web/public/data/
data/
  processed/          Ward/cell/facility scores (keep)
  raw/                Large OSM/graphs (gitignored)
app.py                Older Streamlit prototype (optional)
ABOUT.md              Longer product description
```

### Rebuild web data (optional)

Requires the local Python venv and processed scores (not the raw 500 MB OSM extract if you only re-export from existing GeoJSON):

```bash
python -m venv .venv
.\.venv\Scripts\activate          # Windows
pip install -r requirements.txt
python pipeline/export_web.py findings   # hexes, insights, network
python pipeline/export_web.py routes     # walk polylines (slow; cached)
```

Street PMTiles need tippecanoe (Docker). See `pipeline/export_web.py`.

---

## What the numbers mean

- **Street / Area colour** — minutes from the nearest 500 m WorldPop cell to the nearest place
- **Ward average** — population-weighted mean, not median
- **Worse than X%** — share of sampled population with a shorter trip
- **Hidden / Ward gap** — rank gap; orange means the **count** flatters the ward vs the trip
- **Drive times** — free-flow (no traffic); drive **geometry** is a straight line on purpose

### Limits

- WorldPop sample, not a census
- One travel time per cell
- Places from OpenStreetMap (filtered); missing tags change results
- Walk polylines are pre-stored; missing paths fall back to a straight line with a caption

---

## Stack

- **UI:** Vite, React, TypeScript  
- **Map:** MapLibre GL, OpenFreeMap Dark, PMTiles  
- **Charts:** Plotly (loaded on Findings)  
- **Host:** Static site on Vercel  

---

## License / data

Map tiles and labels: OpenFreeMap / OpenMapTiles / OpenStreetMap contributors.  
Population: WorldPop. Places and streets: OpenStreetMap.
