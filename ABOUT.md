# Invisible City — Where to look in Bengaluru

A full-screen map of Bengaluru that shows how long it takes people to reach everyday places — hospitals, schools, parks, metro stations, and bus stations — **on foot or by car**.

Live site: [web-kappa-one-87.vercel.app](https://web-kappa-one-87.vercel.app)  
Local: `http://localhost:5173/` (from the `web/` folder: `npm run dev`)

A click-by-click demo script is in [`USAGE.md`](USAGE.md).

---

## What it is supposed to do

The app answers a planner’s question that a facility count alone cannot:

> A ward can have many hospitals on paper and still be a long walk for the people who live there.

It colours the **street network** by travel time from nearby population cells to the nearest place of each type. You can search a ward, click any spot, compare the walk with the drive, follow both routes along the roads, and jump to wards where the **count looks kinder than the walk**.

It is a **static browser app**: scores are precomputed. The browser never runs routing algorithms on the full road graph.

---

## What makes it different

| Typical city dashboard | This app |
| --- | --- |
| Hex blobs or choropleths on a blank page | Real Bengaluru basemap, with streets coloured only inside the measured city |
| “How many hospitals per ward?” | “How long is the walk, and how long is the drive, from where people live?” |
| One number for the trip | Walk and drive side by side, marked **Faster** and **Nearer** |
| A straight line for the car | Both routes follow streets. A person marks the start and a pin marks the destination |
| Count-only “underserved” lists | **Hidden Gaps**: wards where the facility count ranks better than the trip |

**Core idea:** access is **minutes on the network**, and the useful comparison is whether walking or driving is faster, nearer, or both.

Colour is never the only channel. Hover, the city figure, and the spot card always show minutes. The colour key on the map reads “Under 10 / 10 to 20 / Over 20 minutes.”

---

## End-to-end features

### 1. Full-screen city map

- Dark OpenFreeMap basemap, north up, fitted to Bengaluru.
- The map view does not scroll; the map fills the window.
- Travel-time colour is clipped to the measured city. Outside that boundary the basemap stays an ordinary road map.
- Attribution: OpenFreeMap, OpenMapTiles, OpenStreetMap.

### 2. Street colours (default layer)

- Walk-network edges painted from the nearest **500 m WorldPop cell**.
- Served as a compact **PMTiles** vector archive, not a giant GeoJSON.
- At the opening zoom you see main roads; zoom in and local streets fill in.
- Pale cream is a short trip. Deep orange and red are a long trip.
- Hover lights the **whole ward** under the cursor and shows that ward’s average trip.

### 3. Left panel

- Title: **Invisible City** / **Where to look in Bengaluru**.
- **Search an area**: a filterable box of the 198 ward names. Choosing one flies the map there, flashes the ward boundary for a couple of seconds, and opens the spot card on the most populous cell in that ward.
- Tabs: **Map** · **Findings** (URL hash `#map` or `#findings`).
- Place chips: Hospitals, Schools, Parks, Metro, Bus stations. The chips stay available on Findings, because the rankings follow the place you pick.
- **Walk** / **Drive** as one pair. This sets the street colour and the city figure. The spot card still shows both modes.
- A large city figure. On Walk it is the share of the city more than 15 minutes from the place. On Drive it is the share within 15 minutes by car, with the walk share underneath.
- Layer chips: **Streets** · **Area** · **Ward gap**.
- **Where the count is kinder than the walk**: up to ten wards for the active place and mode.
- **?** brings the intro card back.

### 4. Intro card

- First visit: a short explanation of street colour and the “many places, still a long walk” idea.
- **Okay** dismisses it and remembers the choice in `localStorage`.
- Refresh keeps it closed. **?** opens it again.

### 5. Colour key

A small key sits on the map, bottom right.

- Streets and Area: Under 10 minutes, 10 to 20 minutes, Over 20 minutes.
- Ward gap: Walk kinder than the count, About the same, Count kinder than the walk.

### 6. Spot card

Click the map inside the measured city, or open a ward from search, the gaps list, or Findings. The card sits on the **right**, so it does not cover the left panel.

- Ward name and “To a hospital” (or school, park, metro station, bus station).
- **Walk** and **Drive** together: minutes, straight-line distance, and tags for **Faster** and **Nearer**.
- A one-line verdict, for example “Drive is faster, and walk is nearer.”
- If the nearest walk place and the nearest drive place differ, each column names its own place. If they are the same, one “Nearest …” line is enough.
- Clicking a column sets Walk or Drive for the map as well.
- **More** reveals the population share this cell is worse than, the ward average, the five place types for the selected mode, and a caption when the stored path is missing.
- **×** or Esc closes the card.
- A click far outside the scored city says “Outside the measured area.”

**Faster** compares rounded minutes. **Nearer** compares distance, and only appears when the two trips differ by at least 100 metres.

### 7. Route

Drawn with the spot card, along the roads:

| End | Mark |
| --- | --- |
| Start (the population cell) | A person |
| Destination (the nearest place) | A pin |

Walk uses the stored walk path. Drive uses a stored street path to the nearest **drive** facility. The minutes stay the precomputed drive times. They are free-flow, with no traffic. If a path was not stored, the line falls back to straight and **More** says so.

### 8. Hidden Gaps

- Header: **Where the count is kinder than the walk.**
- Up to ten eligible wards with a positive rank gap for the active place and mode.
- A row reads like `Name · N min · K hospitals`.
- Click flies to the ward, outlines it, and opens the card on the highest-population cell there.

### 9. Area layer

- Each ward is one shape, coloured by that ward’s **average** trip for the selected place and mode.
- Street travel-time colour hides while Area is on.
- Hover outlines the ward under the cursor.

### 10. Ward gap layer

- Wards coloured by the rank gap between facility count and travel time.
- Blue: the trip ranks kinder than the count.
- Grey: about the same.
- Orange: the **count** makes the ward look better served than the trip.
- The map key switches to those three labels.
- Click a ward to fly there and open the card.

### 11. Findings

Replaces the map. The page scrolls. Place chips in the left panel still change the rankings.

First, two lists for the selected place, using each ward’s average trip:

- **A walk comes closest** — the five smallest gaps. On these scores, driving is faster in every ward, so this list is where a walk is only a minute or two behind.
- **Driving is faster** — the five wards where the car saves the most minutes.

Open a row to return to the map on that ward.

Under the lists, five charts:

1. Share of people more than **15 minutes on foot**, by place type.
2. Widest **hospital-walk gaps**.
3. Walk time from the centre outward (**Core / Inner / Outer / Edge**).
4. Share **inside 15 minutes by car and beyond 15 on foot**.
5. Wards with the most of these walks beyond 15 minutes.

Each chart has one reading sentence and a smaller limits note.

### 12. Ward network (under the charts)

- Collapsed by default.
- Opens a scatter of wards, sized by population and coloured by the hospital-walk gap, with a link to the ward that holds the nearest hospital.

---

## What the colours and numbers mean

- **Street colour** is minutes from the nearest 500 m population cell to the nearest place, for Walk or Drive.
- **Area colour** is the ward’s population-weighted average of those minutes.
- **City figure** is a share of sampled population: beyond 15 minutes on foot, or within 15 minutes by car.
- **Worse than X%** (behind More) is the share of sampled population whose trip is shorter than this cell’s.
- **Hidden Gap / Ward gap** is a rank difference. Orange means the count flatters the ward relative to the trip.
- **Drive times** are free-flow. There is no traffic and no wait.
- **Nearer** is straight-line distance between the cell and the facility, not the length of the drawn route.

---

## Limits

- Population is a **500 m WorldPop sample**, not a census block. Everyone in a cell shares one travel time.
- Places come from **OpenStreetMap**. A missing or mistagged place changes the nearest facility.
- A ward average can hide a short trip in one corner and a long trip in another.
- The edge rings on Findings are quartiles of distance from the population-weighted centre of the cells, not an official core.
- If a street path was not stored, the line is straight and the minutes are unchanged.

---

## Stack

| Piece | Choice |
| --- | --- |
| UI | Vite, React, TypeScript |
| Map | MapLibre GL, OpenFreeMap Dark, PMTiles |
| Charts | Plotly, loaded when Findings opens |
| Data export | `pipeline/export_web.py` |
| Drive paths | `pipeline/export_drive_routes.py` (street paths on the walk network; minutes stay the drive scores) |
| Hosting | Static deploy on Vercel (`web/` root). PMTiles are served with byte-range support |

Scoring scripts and the older Streamlit `app.py` remain in the repo. The website is the Vite map.

---

## One-line summary

**Invisible City** paints Bengaluru’s streets by the minutes to a hospital, school, park, metro station, or bus station, then lets you compare the walk with the drive and see where a high facility count still hides a long trip.
