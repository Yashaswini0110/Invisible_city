# Invisible City — Where to look in Bengaluru

A full-screen map of Bengaluru that shows how long it takes people to reach everyday places — hospitals, schools, parks, metro stations, and bus stations — **on foot or by car**.

Live site: [web-kappa-one-87.vercel.app](https://web-kappa-one-87.vercel.app)  
Local: `http://localhost:5173/` (from the `web/` folder: `npm run dev`)

---

## What it is supposed to do

The app answers a planner’s question that a facility count alone cannot:

> A ward can have many hospitals on paper and still be a long walk for the people who live there.

It does this by colouring the **street network** (and optional area / ward layers) by travel time from nearby population cells to the nearest place of each type. You can click any spot, see the minutes, follow the route, and jump to wards where the **count looks kinder than the walk**.

It is a **static browser app**: scores are precomputed; the browser never runs routing algorithms on the full road graph.

---

## What makes it different

| Typical city dashboard | This app |
| --- | --- |
| Hex blobs or choropleths floating on a blank page | Real Bengaluru basemap (lakes, ring road, neighbourhoods) with streets on top |
| “How many hospitals per ward?” | “How long is the walk / drive from where people live?” |
| One map mode | Streets, Area hexes, and Ward-gap ranks as a single-choice switch |
| Abstract scores | Click a street → spot card + cream route line to the nearest place |
| Count-only “underserved” lists | **Hidden Gaps**: wards where facility count ranks better than travel time |

**Core uniqueness:** it treats **access as minutes on the network**, not as dots on a map, and it surfaces the mismatch between **supply counts** and **lived travel time**.

Colour is never the only channel: hover and cards always show minutes; the legend keeps the words “Under 10 / 10 to 20 / Over 20 minutes.”

---

## End-to-end features

### 1. Full-screen city map

- Dark OpenFreeMap basemap, north up, fitted to Bengaluru.
- Page does not scroll on the map view; the map fills the window.
- Attribution: OpenFreeMap, OpenMapTiles, OpenStreetMap.

### 2. Street colours (default layer)

- ~635k walk-network edges painted from the nearest **500 m WorldPop cell**.
- Served as a compact **PMTiles** vector archive (~10 MB), not a giant GeoJSON.
- At the opening zoom you see main roads; zoom in and local streets fill in.
- Pale cream → short trip; deep orange/red → long trip.
- Hover a coloured street to see minutes (e.g. `4 min`).

### 3. Left panel controls

- Title: **Invisible City** / **Where to look in Bengaluru**.
- Tabs: **Map** · **Findings** (remembered in the URL hash: `#map`, `#findings`).
- Place chips: Hospitals, Schools, Parks, Metro, Bus stations.
- Mode: **Walk** / **Drive**.
- Opening sentence that updates with the chip and mode (example: Kempegowda Ward still has a long hospital walk despite many hospitals).
- Layer switch: **Streets** · **Area** · **Ward gap** (one at a time).
- Minute legend (or gap legend when Ward gap is on).
- **?** brings back the intro card.

### 4. Intro card

- First visit: centred explanation of street colour and the “many places, still a long walk” idea.
- **Okay** dismisses it and remembers the choice in `localStorage`.
- Refresh keeps it closed; **?** opens it again.

### 5. Spot card (click)

Click the map (street, hex, or empty ground inside the measured area):

- Snaps to the nearest of ~2,750 population cells.
- Card (bottom-left of the map, clear of the panel): ward name, large minutes, walk/drive wording, “worse than X% of Bengaluru’s population,” ward average, five place-type rows, nearest place name and straight-line distance.
- Thin white outline of the selected ward.
- Esc or **×** closes the card.
- Far outside the scored city → “Outside the measured area.”

### 6. Route line

Drawn with the spot card:

| Mode | Line | Caption |
| --- | --- | --- |
| Walk | Cream line following streets to the place (+ destination dot) | Street path when available |
| Drive | Straight line cell → facility | “The line is straight. The minutes are the drive.” |
| Walk path missing | Straight line fallback | “The street path was not stored…” |

Switching Walk/Drive or place chips **redraws the line**; the minutes on the card stay tied to the selected spot and active place/mode fields.

### 7. Hidden Gaps

- Collapsed header: **Where the count is kinder than the walk.**
- Up to ten eligible wards with a positive rank gap for the active place + mode.
- Row format: `Name · N min · K hospitals` (or schools / parks / …).
- Click → fly to the ward, outline it, open the spot card on the **highest-population cell** in that ward.

### 8. Area layer

- 979 hexes coloured with the same minute ramp as streets.
- Streets hide while Area is on.
- Click still snaps to a population cell; the spot card still works.

### 9. Ward gap layer

- Ward polygons coloured by rank gap (`gap_{place}_{mode}`).
- Blue: walk/drive ranks kinder than the facility count.
- Orange: **count** makes the ward look better served than the trip.
- Legend replaces the minute legend while this layer is on.
- Click a ward → same fly-to + card behaviour as the gaps list.

### 10. Findings view

Replaces the map (scroll lives inside the findings page, not the browser chrome):

1. Share of people more than **15 minutes on foot**, by place type.
2. Widest **hospital-walk gaps** (horizontal bars).
3. Walk time from the centre outward (**Core / Inner / Outer / Edge**).
4. Share **inside 15 minutes by car and beyond 15 on foot**.
5. Wards with the most of these walks beyond 15 minutes (bars).

Each block has one reading sentence and a smaller **limits** note (WorldPop sample, free-flow speeds, OSM completeness, etc.).

### 11. Ward network (under Findings)

- Collapsed by default.
- Opens to a Plotly scatter: ward dots sized by population, coloured by hospital-walk gap, with links to the ward that holds the nearest hospital.
- Sentence on how many wards keep their nearest hospital **inside** the ward.

---

## How to use the app

### Quick tour (demo path)

1. Open the site. Read the intro → **Okay**.
2. Leave **Hospitals** + **Walk** on. Look at the city: centre tends pale; southern / outer areas often warmer.
3. Switch to **Drive** — most streets go pale; that is the finding (a short drive covers more ground).
4. Switch to **Metro** on Walk — the map stays warmer; stations are sparse.
5. Click a street in the centre, then one further south (e.g. toward Electronic City / Begur). Compare metro walk minutes on the card.
6. Open **Where the count is kinder than the walk** → click **Kempegowda Ward** (or the top row). Watch the fly-to, outline, and card.
7. Try **Area**, then **Ward gap**, then return to **Streets**.
8. Open **Findings**, skim the five charts, expand the network block, then return to **Map**.

### Controls cheat sheet

| Control | Effect |
| --- | --- |
| Place chips | Recolour map + update opening sentence + rewrite route if a card is open |
| Walk / Drive | Same, using walk or free-flow drive minutes |
| Streets / Area / Ward gap | One thematic layer at a time |
| Map click | Spot card (+ route on Streets/Area) |
| Gaps row / Ward polygon | Fly to ward + card |
| Findings tab | Charts; hash becomes `#findings` |
| ? | Show intro again |
| Esc / × | Close spot card |

### Run locally

```bash
cd web
npm install
npm run dev
```

Open the URL Vite prints (usually `http://localhost:5173/`).

Data files live in `web/public/data/` (tiles, cells, wards, facilities, routes, hexes, insights, network). They are produced by `pipeline/export_web.py` from existing scores — scoring itself is not rerun for a normal UI change.

---

## What the colours and numbers mean

- **Street / Area colour** = minutes from the nearest 500 m population cell to the nearest place of that type, for Walk or Drive.
- **Ward average** on the card = population-weighted ward mean (`mean_minutes_*`), not a median.
- **Worse than X%** = share of sampled WorldPop whose trip is shorter than this cell’s.
- **Hidden Gap / Ward gap** = rank difference between facility count (or rate) and travel time: positive orange means the **count** flatters the ward relative to the walk/drive.
- **Drive times** are free-flow from the road graph (no traffic, no wait).
- **Drive route geometry** is intentionally a straight line; only the **minutes** are the drive model. Walk routes follow stored street polylines when available.

---

## Limits (read these with the Findings captions)

- Population is a **500 m WorldPop sample**, not a census block.
- Everyone in a cell shares one travel time.
- Places come from **OpenStreetMap** (filtered hospitals, etc.); missing or mis-tagged places change the map.
- Walk paths in `routes.json` cover stored cell→facility traces; if a path is missing, the UI falls back to a straight line and says so.
- Edge rings are quartiles of distance from the population-weighted centre of cells, not an official “core” definition.

---

## Stack (for context)

| Piece | Choice |
| --- | --- |
| UI | Vite + React + TypeScript |
| Map | MapLibre GL + OpenFreeMap Dark + PMTiles |
| Charts | Plotly (loaded when Findings opens) |
| Data export | `pipeline/export_web.py` |
| Hosting | Static deploy on Vercel (`web/` root); PMTiles served with byte-range support |

Scoring / graph build scripts (`build_scores.py`, `audit_places.py`, `bake_streets.py`) and the older Streamlit `app.py` remain in the repo; the **website you use now is the Vite map**, not the hex Plotly page.

---

## One-line summary

**Invisible City** is a Bengaluru access map that paints streets by walk and drive minutes to everyday places, lets you inspect any spot and its route, and highlights wards where a high facility count still hides a long trip.
