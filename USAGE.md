# Using Invisible City — a demo

This is a path through the live app, in the order a short demo works best. Each step says what to do and what should appear.

Product background is in [`ABOUT.md`](ABOUT.md).

**Live:** [https://web-kappa-one-87.vercel.app](https://web-kappa-one-87.vercel.app)  
**Local:** from `web/`, run `npm install` once, then `npm run dev`, and open the URL Vite prints (usually `http://localhost:5173/`).

Use a window wide enough that the left panel and the right-hand card can sit beside the map. The map does not scroll. Findings does.

---

## What you are showing

One idea, said up front:

> A ward can list many hospitals and still be a long walk. The map shows the minutes. The card shows whether walking or driving is faster, and which is nearer.

Everything else is an example of that.

---

## 1. Open the map

1. Open the site.
2. If the intro card is in the centre, read it aloud, then press **Okay**. It stays dismissed on this browser. **?** in the panel brings it back.
3. Leave **Hospitals**, **Walk**, and **Streets** selected.

You should see:

- A dark map of Bengaluru, streets coloured cream to deep orange.
- The colour key at the bottom right: Under 10, 10 to 20, Over 20 minutes.
- A large figure on the left. For hospitals on foot it reads as the share of the city more than 15 minutes from a hospital, with a line such as Kempegowda Ward having many hospitals and the walk still taking well over 10 minutes.

Say: pale streets are a short walk. Orange and red are a long one. The colour stops at the edge of the measured city. Beyond that, the roads are just the basemap.

Hover a street. The whole ward under the cursor lights up, with that ward’s average trip.

---

## 2. Show that a car changes the picture

1. Press **Drive** in the left panel.

The streets go pale. The figure switches to the share of people **within 15 minutes of a hospital by car**, and keeps the walk share underneath.

Say: the minutes are free-flow. There is no traffic in this model. The point is how much ground a short drive covers compared with a walk.

2. Press **Walk** again before the next step, so the streets are coloured by the walk.

---

## 3. Click one spot and compare walk with drive

1. Click a coloured street in the south, around Begur, or search **Begur** (step 4) and use that card.
2. Look at the card on the **right**.

You should see two columns:

- **Walk** and **Drive**, each with minutes and a distance.
- **Faster** on the shorter time. **Nearer** only when the distances differ by at least 100 metres.
- A sentence under the columns, such as “Drive is faster.” If the nearest school on foot is a different building from the nearest school by car, the sentence can be “Drive is faster, and walk is nearer,” and each column names its own place.

On the map:

- A **person** stands at the start of the trip.
- A **pin** marks the destination.
- The line follows the roads.

3. Click the **Drive** column on the card.

The left panel’s Drive control follows, the streets recolour, and the line switches to the drive path. The minutes on the card do not change; you are looking at the same spot.

4. Press **More**.

That opens the rest of the spot: how this cell compares with the rest of the city, the ward average, and the five place types for the mode you have selected. **Less** closes it. **×** or Esc closes the card.

If a stored path is missing, More says the line is straight and the minutes are unchanged. That is a fallback, not the usual case.

---

## 4. Search a ward

1. Click **Search an area**.
2. Type `beg`. Names that start with those letters come first, then names that contain them. At most eight are listed.
3. Choose **Begur**.

The map flies to that ward. The boundary goes bright for about two seconds, then fades. The card opens on the most populous cell in the ward, not on a hand-picked building.

Try the same search with **Schools** selected. Begur is a clear split: the walk can be nearer, to a different school, while the drive is much faster.

Arrow keys move through the list. Enter picks the highlighted name. Escape closes the list.

---

## 5. Change what the trip is to

With a card open, press **Metro**, then **Parks**, then back to **Hospitals**.

The card title, both columns, and the route all follow. Metro stays warmer on the map because stations are sparse. Parks and schools are generally closer than metro.

The city figure updates with the chip. Read it rather than memorising a percentage. It is the same 15-minute cut every time.

---

## 6. Where the count is kinder than the walk

1. Set **Hospitals** and **Walk**.
2. Open **Where the count is kinder than the walk** at the bottom of the left panel.
3. Click the top row, or Kempegowda Ward if it is listed.

The map flies there, outlines the ward, and opens the card. The row itself is `name · minutes · how many hospitals`.

Say: these wards rank better on “how many places” than on “how long the trip is.” A long walk with hospitals inside the ward is the case the map is for.

The list follows the place chip and Walk or Drive. Close it with the same header.

---

## 7. Switch the map layer

Stay on the map.

1. Press **Area**.

Each ward becomes one shape, coloured by that ward’s **average** trip. Street colour hides. Hover still outlines the ward under the cursor. The colour key is the same minute ramp.

2. Press **Ward gap**.

The key changes:

- Blue: the trip is kinder than the count.
- Grey: about the same.
- Orange: the count is kinder than the trip.

Click an orange ward. You get the same fly-to and card as the list in step 6.

3. Press **Streets** to return to the road colouring.

Only one of Streets, Area, and Ward gap is on at a time.

---

## 8. Findings

1. Press **Findings**. The address ends in `#findings`.
2. Leave **Hospitals** selected. The chips are still in the left panel.

At the top of the page:

- A line that driving is faster in every ward on the average, and walking is faster in none.
- **A walk comes closest**: five wards where the walk is only a minute or two behind the drive. For hospitals that includes central wards such as Sriramamandir and Chickpete.
- **Driving is faster**: five wards where the car saves the most minutes. For hospitals that includes Anjanapura, with a walk near half an hour and a drive of a few minutes.

3. Press **Schools**. Both lists change. The charts below do not. They are city-wide.

4. Scroll for the five charts, in this order:
   - Share of people more than 15 minutes’ walk from each kind of place.
   - The widest hospital-walk gaps.
   - Walk time in rings from the population centre outward.
   - People who are inside 15 minutes by car and still beyond 15 minutes on foot.
   - Wards where several of these walks are beyond 15 minutes.

Read the sentence under a chart, then the smaller grey note. The note is the limit: WorldPop cells, free-flow speeds, OpenStreetMap completeness.

5. At the bottom, open **Each ward points at the ward that holds its nearest hospital**. Dots are wards. Links show where the nearest hospital actually sits.

6. Click a ward in either list, for example Anjanapura.

You return to the map, on that ward, with the card open. **Map** in the left panel does the same without picking a ward.

---

## If someone asks

| Question | Answer |
| --- | --- |
| Is this live traffic? | No. Drive times are free-flow, with no congestion and no waiting. |
| Why is driving always faster in the Findings lists? | Those are ward averages. A car’s minutes are lower in every ward. The useful split is how many minutes it saves, and whether the walk is nearer. |
| Is “nearer” the route length? | No. It is the straight-line distance from the cell to the facility. The line on the map is the street path. |
| Why one time for a whole patch of streets? | Streets take their time from the nearest 500 m population cell. People in that cell share one walk and one drive. |
| Can a place be missing? | Yes. Places come from OpenStreetMap. A missing tag changes which facility is nearest. |
| What is outside the coloured area? | The measured wards. Beyond the boundary you see the normal basemap, and a click says you are outside the measured area. |

---

## Controls

| Control | What it does |
| --- | --- |
| Search an area | Filters ward names, flies there, flashes the boundary, opens the card |
| Hospitals, Schools, Parks, Metro, Bus stations | Changes the trip the map, figure, card, and Findings lists describe |
| Walk / Drive | Colours the map and sets the city figure. The card still shows both |
| Streets / Area / Ward gap | One layer. Streets by cell, Area by ward average, Ward gap by count versus trip |
| Map click | Card on the right, person at the start, pin at the end, route along the roads |
| Card column | Selects Walk or Drive for the map |
| More | Population comparison, ward average, the other place types |
| Gaps list or a Findings row | Flies to that ward and opens the card |
| Findings | Rankings, then charts. Hash `#findings` |
| ? | Intro again |
| Esc or × | Closes the card |

---

## A ten-minute order

If you only have one pass:

1. Intro, then the hospital walk figure and the coloured streets.
2. Drive, then back to Walk.
3. Search Begur. Read Faster and Nearer. Show the person and the pin. Click Drive on the card.
4. Switch to Schools on that same card so the two schools can differ.
5. Open the gaps list and visit one ward.
6. Ward gap, then back to Streets.
7. Findings: the two lists, one chart, then click Anjanapura to land back on the map.
