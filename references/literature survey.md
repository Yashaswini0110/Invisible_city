# Literature survey: accessibility to hospitals, schools, and parks in Bengaluru

Working note for the Intro to Data Visualisation project. Use this when writing the report. It is a survey of published work, a comparison of methods, and a recommended project gap. It is not the report itself.

**Project idea.** An interactive ward dashboard for Bengaluru. The score is walking or driving time to the nearest hospital, school, or park, weighted by population. The comparison is against a simple count of facilities per ward. Data are OpenStreetMap, WorldPop, and public ward boundaries.

**How to read the flags.** Every paper below was checked against a publisher page, a DOI record, or the paper PDF. If a detail was not on the page that was opened, it is marked **unverified**. Two items are preprints and are marked as such. Do not treat those as peer-reviewed.

**Scope of the search.** Eleven of the twelve papers are from 2023 or later. Priority was Indian and other Global South cities, and work that uses OpenStreetMap or WorldPop.

---

## 1. Papers

### 1. Bhor and Mayavel (2024) — parks in Bengaluru

**Title.** The Socio-Spatial Distribution and Equity of Access to Urban Parks: A Case Study of Bengaluru, India

**Authors.** Nilanjan Bhor and Dhananjayan Mayavel

**Year.** 2024

**Venue.** *Challenges*, 15, 20

**Link.** https://doi.org/10.3390/challe15020020

**City.** Bengaluru (198 BBMP wards)

**Method.** Count of parks per ward, plus road-network service areas at 400 m (neighbourhood parks) and 800 m (community parks).

**Data.** BBMP park list (2015), positions checked against Google Earth, OSM roads via QuickOSM, 2011 Census ward attributes (population density, children under 6, a proxy wealth index, scheduled caste share).

**Visualisation.** Static maps of park locations and ward choropleths of the share of ward area inside each service area (their Figure 5).

**Limitation.** The park list stops in 2015, population is the 2011 Census, and coverage is the share of area rather than the share of people. They also say ward-level health outcomes were unavailable, so use of parks is not measured.

**Finding worth citing.** 19 of 198 wards had no park. 36 had only one. About 25–29% of wards had no access to a neighbourhood or community park within 400–800 m. Those gaps sit on the periphery, in the east where the scheduled caste share is higher, and in lower-income areas in the west and southern periphery.

---

### 2. Priyadarshan and Mishra (2026) — emergency hospitals in Bengaluru

**Title.** Traffic-Congestion-Weighted Service Area and Population Coverage for Medical Emergencies in Bengaluru City, India

**Authors.** Adwait Priyadarshan and Manish Kumar Mishra

**Year.** 2026

**Venue.** *The GIS-IDEAS Journal*, 2(3), 15–24

**Link.** https://doi.org/10.82667/gisideas.2.3_15

**City.** Bengaluru

**Method.** Network travel time. Dijkstra service areas of 5, 10, and 15 minutes, with speed reduced by a congestion index. This is not 2SFCA.

**Data.** 62 OSM hospitals checked by hand, OSM roads, BBMP boundary from the BBMP portal and the DataMeet GitHub repository, GHSL population (not WorldPop), TomTom historical traffic for August 2024.

**Visualisation.** Isochrone maps (concave hulls around the reached streets) and a population-coverage figure.

**Limitation.** The 62 hospitals are treated as equal. One-way streets are ignored. The walk from a building to the road is missing, so times are short of a real response time. TomTom is outside a free-data project.

**Finding worth citing.** About 71% of the urban area is inside a 10-minute congested drive of one of the 62 hospitals, and about 81% is inside 15 minutes. Coverage is stronger toward west and south Bengaluru than toward the north and east.

---

### 3. Arora, Kulkarni, and Srinivasa (2025) — healthcare across Karnataka

**Title.** GeoHealth Karnataka: A Geospatial Framework for Comprehensive Healthcare Accessibility Analysis

**Authors.** Anuj Arora, Apurva Kulkarni, and Srinath Srinivasa

**Year.** 2025

**Venue.** *Proceedings of the 19th International Symposium on Spatial and Temporal Data* (ACM). Page numbers **unverified**.

**Link.** https://doi.org/10.1145/3748777.3748798

**City.** Karnataka. Bengaluru appears only as part of the state. The unit is the district.

**Method.** Nearest-facility travel time, access-population coverage at 30, 60, and 90 minutes, provider-to-population ratios inside Voronoi catchments, then enhanced two-step floating catchment area (E2SFCA) with a Gaussian decay.

**Data.** 8,086 OSM healthcare points via QuickOSM, checked against the Karnataka NHM portal, WorldPop 100 m, JRC Global Accessibility Map friction surface, district income and literacy from *Karnataka at a Glance*.

**Visualisation.** Binary green/white maps of who is inside each time threshold, and a blue-to-yellow choropleth of the E2SFCA score. The paper describes an interactive dashboard in its analytics layer. No public URL is given.

**Limitation.** A district score cannot show which Bengaluru wards are poorly served. The friction surface is motorised.

**Finding worth citing.** The authors argue that provider-to-population ratios and Euclidean distance miss travel impedance. They report that modelled times agree with the Google Maps API (R² = 0.89) and that scores correlate with NFHS-5 utilisation (ρ = 0.72). They also report that 23% of the rural population faces both a trip over 30 minutes and income under Rs 25,000 a month.

---

### 4. Marwal and Silva (2024) — schools, hospitals, and other services in Delhi

**Title.** Analysing Inequity in Accessibility to Services with Neighbourhood Location and Socio-Economic Characteristics in Delhi, India

**Authors.** Aviral Marwal and Elisabete A. Silva

**Year.** 2024 (published 8 March 2024)

**Venue.** *Geographical Analysis*. Volume and pages **unverified**.

**Link.** https://doi.org/10.1111/gean.12396

**City.** Delhi

**Method.** E2SFCA. Distance bands of 0–1 km, 1–2 km, and 2–5 km stand in for walking, cycling, and driving, with step weights. Every facility is assumed to have the same supply. Geographically weighted regression then relates the score to a richness index and the scheduled caste share.

**Data.** 4,145 residential locations from the Delhi State Election Commission roll, geocoded in Google Maps, facility addresses from department websites (verified with the departments in October 2022), household income from a survey, Earth-observation built form and land price. Aggregated to 1 km cells. The authors reject wards as the unit because people and services are uneven inside a ward.

**Visualisation.** Choropleth of E2SFCA scores (their Figure 4). Hospital access is highest in central-west and south Delhi. School access is high in parts of west and east Delhi, and low in the centre.

**Limitation.** Straight distance bands are not a road-network travel time. Equal facility size hides the difference between a small clinic and a large hospital. OSM is not the facility source.

**Finding worth citing.** At neighbourhood scale, inequity in access is driven more by location in the city than by income or the scheduled caste share, and the effect of those social variables changes from place to place.

---

### 5. Dasgupta, Thakur, and Hashimoto (2025) — green space in New Delhi

**Title.** Modelling spatial accessibility and equity of urban green spaces in New Delhi

**Authors.** Rajarshi Dasgupta, Radhika Thakur, and Shizuka Hashimoto

**Year.** 2025 (published 22 October 2025)

**Venue.** *Discover Cities*. Volume and article number **unverified**.

**Link.** https://doi.org/10.1007/s44327-025-00142-7

**City.** New Delhi (272 wards under the Municipal Corporation of Delhi)

**Method.** Two scores. A container ratio (green area divided by population in a cell) and a gravity model (size of green space relative to distance from cell centroids). The methods text indicates a Euclidean near-distance for that step. The full formula was cut off on the page that was read, so “Euclidean” is verified only for that near-distance step.

**Data.** Sentinel-2 NDVI, OSM green spaces checked against Google Earth and some field points, WorldPop 100 m for 2020.

**Visualisation.** Side-by-side raster maps of the two indices, both rescaled to 0–1, read against ward boundaries.

**Limitation.** The authors state that the study is static and supply-side. There is no user survey and no season. OSM green space and NDVI also disagree on what counts as a park. Sentinel-2 can mark non-park vegetation as green.

**Finding worth citing.** Accessibility indices in central and southern wards are up to about five times those in the dense eastern and western wards, where the green-space-to-population ratio stays below 0.1.

---

### 6. Bahale, Arora, and Schuetze (2025) — parks in one ward of Kalyan-Dombivli

**Title.** Comparative Framework for Multi-Modal Accessibility Assessment Within the 15-Minute City Concept: Application to Parks and Playgrounds in an Indian Urban Neighborhood

**Authors.** Swati Bahale, Amarpreet Singh Arora, and Thorsten Schuetze

**Year.** 2025 (published 2 December 2025)

**Venue.** *ISPRS International Journal of Geo-Information*, 14(12), 479

**Link.** https://doi.org/10.3390/ijgi14120479

**City.** Ward 60, Kalyan-Dombivli, Mumbai Metropolitan Region. Municipal population given as 12,727.

**Method.** Network travel time on 25 m and 100 m grids, at peak and off-peak, for walk, cycle, public transport, private vehicles, and autorickshaw (intermediate public transport). Three tools are compared: QGIS, OSMnx, and space syntax.

**Data.** OSM streets and park/playground locations, municipal population for that ward.

**Visualisation.** Grid maps of travel time by mode, plus closeness and betweenness maps. The authors find QGIS steadier at 25 m and OSMnx steadier at 100 m and above.

**Limitation.** One ward, and parks and playgrounds only. The paper compares software more than it ranks a city’s wards.

**Finding worth citing.** The authors say empirical 15-minute-city accessibility work is still sparse for Indian cities, and that autorickshaw access to parks is rarely measured. Many walking trips in this ward fall in a 10–25 minute band, with a maximum around 30 minutes. Treat the 30-minute figure as coming from the paper’s results discussion. If a report needs the exact sentence, open the PDF before quoting it.

---

### 7. Singh and Kour (2025) — rural healthcare in Jammu

**Title.** Mapping rural healthcare accessibility in Jammu district India using geospatial techniques

**Authors.** Rajender Singh and Gursheen Kour

**Year.** 2025 (published 5 October 2025)

**Venue.** *Discover Public Health*. Volume **unverified**.

**Link.** https://doi.org/10.1186/s12982-025-00968-x

**City.** Rural community-development blocks of Jammu district.

**Method.** Three simple methods on the same facilities: kernel density and nearest-neighbour statistics for clustering, Euclidean buffers at 1, 2, and 3 km, and drive-time service areas at 5, 10, 15, and 20 minutes assuming 40 km/h. The authors discuss 2SFCA and then do not use it. Their reason is that the decay function and the catchment size are hard to justify across a varied district, and that floating-catchment outputs are difficult to compare across studies.

**Data.** Facility coordinates from the authors’ GPS survey, village points, roads, Directorate of Health Services lists, 2011 Census population. Mapped in ArcGIS. Not OSM or WorldPop.

**Visualisation.** Buffer maps, kernel-density surfaces, and block-wise network service-area maps.

**Limitation.** The authors state that results are an average for the whole population, that socio-economic data are absent, that population is from 2011, and that slope, weather, and speed changes are ignored. Facilities with no paved road drop out of the network analysis, so the network map and the buffer map do not cover the same set of facilities.

**Finding worth citing.** 32% of villages fall outside a 20-minute drive. The share is 76% in Bhalwal, 47% in Akhnoor, and 40% in Satwari. Facilities are strongly clustered (z = −5.515). The authors also state that Euclidean buffers overestimate coverage relative to network service areas.

---

### 8. Jayalakshmi, Bose, and Ali (2024) — schools in Chamarajanagara

**Title.** Assessment of elementary education in Chamarajanagara District, Karnataka: a geospatial analysis

**Authors.** Jayalakshmi G, Mahalingam Bose, and Mohsin Ali

**Year.** 2024 (published 29 June 2024)

**Venue.** *GeoJournal*, 89, article 143

**Link.** https://doi.org/10.1007/s10708-024-11096-5

**Name note.** The Springer byline is “Jayalakshmi G”, and the journal’s own citation is G, J., Bose, M. & Ali, M. A secondary index expands the name to “Garrabost Jayalakshmi”. That expansion is **unverified**. Cite the Springer form.

**City.** Chamarajanagara district, Karnataka. Rural. This is not Bengaluru.

**Method.** Road-network service areas at the Right to Education distances: 1 km for primary schools, 3 km for upper primary (classes 6–7), 5 km for class 8.

**Data.** School list from the Deputy Director of Public Instruction, settlement locations, road network. The abstract and author block that were read do not name OSM or WorldPop.

**Visualisation.** GIS maps of served and unserved settlements. Figure types beyond that are **unverified**.

**Limitation.** The authors attribute the gap to population distribution, transport, socio-economic conditions, and the lack of regular monitoring. Results are not weighted by the number of children at each settlement.

**Finding worth citing.** 252 of 884 settlements are beyond the distance norm for a school.

---

### 9. Das, Dutta, Roy, Das, and Rath (2023) — hospitals in Midnapore

**Title.** Spatial accessibility modeling to healthcare facilities in the case of health shocks of Midnapore municipality, India

**Authors.** Manas Das, Bikash Dutta, Utpal Roy, Sutapa Das, and Sutapa Rath

**Year.** 2023 (accepted 30 January 2023, published online 11 February 2023)

**Venue.** *GeoJournal*. Volume and article number **unverified**.

**Link.** https://doi.org/10.1007/s10708-023-10838-1

**City.** Midnapore municipality, West Bengal.

**Method.** Straight-line Near analysis, road-network travel time, then Analytical Hierarchy Process to propose sites for new facilities.

**Data.** Roads, elevation, facility locations, municipal boundary, slum points, satellite images, and a household questionnaire. ArcGIS. Not an open-data stack.

**Visualisation.** Network-accessibility maps and a five-class suitability map.

**Limitation.** One small municipality, proprietary software, and a survey that cannot be repeated from OSM and WorldPop. Facility capacity is not modelled.

**Finding worth citing.** About 84% of the municipal area is within about 12 minutes of a facility. About 16% is in a 12–30 minute band, and that band includes slum neighbourhoods. Suitability for a new site splits as most suitable 2%, suitable 5%, moderate 35%, poor 54%, very poor 4%.

---

### 10. Weiss and colleagues (2020) — global travel time to healthcare

**Title.** Global maps of travel time to healthcare facilities

**Authors.** D. J. Weiss, A. Nelson, C. A. Vargas-Ruiz, K. Gligorić, S. Bavadekar, E. Gabrilovich, A. Bertozzi-Villa, J. Rozier, H. S. Gibson, T. Shekel, C. Kamath, A. Lieber, K. Schulman, Y. Shao, V. Qarkaxhija, A. K. Nandi, S. H. Keddie, S. Rumisha, P. Amratia, R. Arambepola, E. G. Chestnutt, J. J. Millar, T. L. Symons, E. Cameron, K. E. Battle, S. Bhatt, and P. W. Gething

**Year.** 2020 (published 28 September 2020)

**Venue.** *Nature Medicine*, 26, 1835–1838

**Link.** https://doi.org/10.1038/s41591-020-1059-1

**Author note.** This is the set printed on the *Nature Medicine* page that was opened. If the PDF inserts further names, use the PDF list.

**City.** Global. India is inside the raster, not mapped as cities.

**Method.** Least-cost path over a friction surface to the nearest hospital or clinic. One surface uses motorised speeds. One uses a 5 km/h walk. Population inside 10, 30, and 60 minutes is then summed.

**Data.** Facilities from OSM (via healthsites.io), Google Maps, and published continental inventories, extracted mid-2019. Roads from OSM and Google. A gridded population surface. The text that was read does **not** name WorldPop.

**Visualisation.** Continuous travel-time rasters for the two modes, plus a chart of the share of world population in each time band (their Figure 3). This is the clearest published example of walking and motorised access drawn as two maps of the same facilities.

**Limitation.** The authors’ main limit is that facility lists are incomplete and that “hospital” and “clinic” mean different things in different countries. The maps show time to the nearest basic facility. They ignore price, opening hours, congestion, and the fact that people do not always use the nearest facility.

**Finding worth citing.** With motorised transport, 8.9% of the world’s population (646 million people) cannot reach a hospital or clinic within one hour. On foot, that share is 43.3% (3.16 billion). With motorised transport, 60.3% live within 10 minutes, 82.6% within 30, and 91.1% within 60. On foot those shares are 14.2%, 39.8%, and 56.9%.

---

### 11. Patil and colleagues (2025) — PHCs and CHCs across India

**Title.** Geospatial Accessibility to Primary and Community Health Centres in India

**Authors.** Shreyas Patil, Aamir Miyajiwala, Anoushka Arora, Ankit Raj, Harsh Thakkar, Mukta Takalika, and Siddhesh Zadey

**Year.** 2025 (posted 13 May 2025)

**Venue.** medRxiv preprint. **Not peer-reviewed.**

**Link.** https://doi.org/10.1101/2025.05.13.25327502

**City.** India, down to district, split into urban and rural. Bengaluru Urban would appear as one district number, not as wards.

**Method.** Three outcomes: facilities per million people, median travel time on a friction surface (Dijkstra), and access-population coverage. “Timely” walking access is 30 minutes for a primary health centre and 60 minutes for a community health centre. Motorised thresholds are 60 and 120 minutes.

**Data.** PHC and CHC coordinates from the PMGSY GIS dataset for 2021. Walking and motorised friction surfaces from the Malaria Atlas Project, 2020. A population raster. The sections that were read do **not** name WorldPop. Facility points are missing for several units, including Delhi, Goa, Chandigarh, Puducherry, Lakshadweep, Andaman and Nicobar, and Dadra and Nagar Haveli and Daman and Diu, plus many districts.

**Visualisation.** District maps and tables of density, median minutes, and the percent of population covered.

**Limitation.** Preprint. Missing facilities make some districts look worse than they are. The authors cannot tell which centres are open. A district median is the wrong unit for a ward dashboard.

**Finding worth citing.** In 2021 India had 23.22 PHCs and 3.07 CHCs per million people. Median PHC time was 79.53 minutes walking and 16.77 minutes motorised (urban: 60.77 and 6.99). The share of people with timely walking access to a PHC was 18.69% overall, 20.51% rural, and 13.81% urban. Motorised coverage of PHCs was about 98%. Urban walking coverage can be worse than rural walking coverage because of where people live inside cities, even when the typical urban trip is shorter.

---

### 12. Ghuriki and Chanti (2025) — many amenities in Bengaluru

**Title.** One Size Fits None: A Personalized Framework for Urban Accessibility Using Exponential Decay

**Authors.** Prabhanjana Ghuriki and S. Chanti

**Year.** 2025 (arXiv identifier 2512, so December 2025)

**Venue.** arXiv:2512.08941. **Preprint, not peer-reviewed.** The given name of Chanti is not expanded in the preprint.

**Link.** https://arxiv.org/abs/2512.08941

**City.** Bengaluru, all 198 BBMP wards.

**Method.** 15-minute walking catchments on the street network, then an exponential decay so the second and third nearby facility of the same type add less than the first. The user can change category weights. This is a cumulative-opportunity score. It is not population-weighted time to the nearest facility, and it is not 2SFCA.

**Data.** OSM amenities as of July 2025: more than 20,000 features in 45 categories. Ward boundaries from the Urban Data Portal, 2015. Routing with a local Valhalla engine on an OSM France extract. Points, small polygons (centroid if perimeter ≤ 250 m), and large polygons (origins every 250 m, catchments unioned).

**Visualisation.** The paper describes grid maps and an interactive interface that separates a heavy precompute from light, real-time weight changes. No public URL was in the text that was read.

**Limitation.** Preprint. Walking only. Footpath quality, safety, and slope are stated as out of scope. Ward boundaries are a 2015 file. Population does not enter the score.

**Why this paper matters for the gap.** It is the closest existing Bengaluru multi-amenity accessibility tool. A claim that “nobody has built an interactive Bengaluru accessibility map” would be false. The narrower claim in Section 3 still holds.

---

### Item checked and not listed as a separate paper

A *Lancet Planetary Health* 2024 piece (PIIS2542-5196(24)00078-0) repeats the same 25–29% ward figure as Bhor and Mayavel. It was not opened far enough to confirm whether it is only a meeting abstract of that study. It is not given its own entry, so do not cite it unless you open it.

---

## 2. Comparison of approaches

| Approach | Data needed | Strengths | Weaknesses | How it is visualised |
| --- | --- | --- | --- | --- |
| Count per area | Facility points, ward polygons, a population total | Fast. Matches how BBMP inventories and OpenCity already publish services. Easy to explain on a slide. | A ward can rank high because one hospital sits just inside the boundary, while most residents live far from it. Marwal and Silva (2024) reject wards for this reason. Arora, Kulkarni, and Srinivasa (2025) say a provider-to-population ratio misses travel impedance. | Ward choropleth of facilities per 10,000 people. OpenCity’s ward public-goods table is this kind of count, without the travel-time argument. https://data.opencity.in/dataset/bbmp-ward-wise-public-goods-data |
| Buffer (straight-line) | Facility points and a distance cutoff | Easy in QGIS. Singh and Kour (2025) use 1, 2, and 3 km circles as the simple baseline next to a network analysis. | The circle crosses lakes, railways, and campus walls. Singh and Kour state that buffers overestimate who is covered. Facilities off the paved network also disappear from the network map and remain in the buffer map, so the two maps are not of the same set. | Circles around facilities, or wards coloured by whether they meet a circle. |
| Network travel time | A routable street network with speeds, facility points, and population cells or points | Follows streets. Weiss et al. (2020), Patil et al. (2025), and Priyadarshan and Mishra (2026) all show that walking and driving (or congested driving) describe different cities. Bhor and Mayavel (2024) use the network for Bengaluru parks. | Needs a clean routable graph. Missing footpaths and ignored one-way streets bias the time. A full 100 m WorldPop run for all of Bengaluru is slow for a one-day build. Congestion, as in the 2026 Bengaluru paper, needs TomTom or similar, which is not free. | Isochrones, or a choropleth of minutes. A working example of precomputed 5/10/15-minute walk maps is the Hyderabad Accessibility Atlas (a different city): https://hyderabad.urbanobservatory.in/access/ |
| Floating catchment (2SFCA, E2SFCA) | Facilities, population, a catchment, and a supply size (beds, teachers, park area) | Measures crowding, not only distance to the nearest facility. Used for Delhi schools and hospitals by Marwal and Silva (2024) and for Karnataka healthcare by Arora, Kulkarni, and Srinivasa (2025). | OSM does not consistently record beds, teachers, or usable park area. Without supply, the method collapses toward a distance-weighted count. Singh and Kour (2025) skip it because the decay and the cutoff are arbitrary and hard to compare across studies. Too large a method to add on top of a one-day dashboard. | Choropleth of a unitless score. Harder to explain in a short demo than “minutes to the nearest facility”. |
| Gravity and container (used for green space) | Park or green area, a distance, a population grid | Dasgupta, Thakur, and Hashimoto (2025) compute both for Delhi with WorldPop. The container score is green area per person. Gravity also rewards a large park that is close. | Gravity still needs a distance rule. NDVI counts roadside trees and private compounds as green, so the “park” a resident can enter is mixed with vegetation they cannot use. | Two rasters scaled to 0–1, compared across wards. |
| Bengaluru tools already online | Whatever that tool has already cleaned | **OpenWorks** maps park area and serviced versus unserviced area by ward: https://www.ichangemycity.com/openwork/openworkmap. **BBMP Park Monitoring System** lists parks (1,236 on the page that was opened) and inspection status by zone: https://pms.bbmp.gov.in/park. **Bengaluru Livability Tracker**, a personal design prototype, scores healthcare and education from places within about 2 km, and parks and lakes from overlapping polygon area: https://www.ganeshramdesigns.com/projects/bengaluru-livability-tracker. **Ghuriki and Chanti (2025)** describe an interactive 15-minute walking tool for the 198 wards. | These are counts, park area, a fixed-radius container, or a walking amenity score with diminishing returns. None of the public tools that were verified is a population-weighted time to the nearest hospital, school, and park, with walk and drive on the same wards. Janaagraha’s ward walkability booklets score footpath quality. That is a different question from distance to a facility. | Choropleth, inventory table, or a score panel with a radar chart (Livability Tracker). |

---

## 3. Gaps that fit a one-day free-data project

2SFCA is a poor target for this deadline. OSM will not give beds, teachers, or park capacity in a consistent way. Without capacity, the method loses the reason to use it. Marwal and Silva had to assume every school and hospital was the same size. Leave it out.

### Gap 1. Show where the facility count and the travel time disagree

**What is already done.** Bhor and Mayavel (2024) map Bengaluru parks both as a count and as a walking service area, in static figures, for parks only, with 2011 population and a 2015 park list. Arora, Kulkarni, and Srinivasa (2025) argue that a provider-to-population ratio and Euclidean distance miss real access, then map the result for Karnataka districts. Singh and Kour (2025) run buffers and network service areas on the same facilities and get different sets of unserved villages. OpenCity and the Livability Tracker still lead with counts, area, or a fixed radius.

**What is still open.** One interactive ward map, for hospitals, schools, and parks, on which a count per 10,000 people and a population-weighted time to the nearest facility are both visible.

**How strong is this gap.** Modest as a scientific claim. The disagreement between a count and a travel time is already known. The missing piece is that comparison, for those three services, in Bengaluru, as a map a user can click. That is a solid data-visualisation project and a weak claim if the slide says “we discovered that counts are misleading”.

**Feature.** A choropleth of rank difference: the ward’s rank on facilities per 10,000 people, minus its rank on population-weighted minutes to the nearest facility. The click popup shows both raw numbers and the facility points. One layer each for hospitals, schools, and parks.

**Doable in one day.** Medium. Drawing the map is an evening. The medium part is the precompute: sample WorldPop cells (a 500 m sample is enough to defend on a slide), snap them to OSM, and run a nearest-facility search in OSMnx or QGIS. State on the slide that the score uses a sample of cells, not every 100 m cell. A single centroid per ward is easy and should be avoided. Marwal and Silva (2024) exist to say that one point per ward hides the pattern.

### Gap 2. Put walking and driving on the same wards

**What is already done.** Weiss et al. (2020) and Patil et al. (2025) already show the split, at global scale and at Indian district scale. Patil and colleagues find urban walking coverage of PHCs (13.81%) below rural walking coverage (20.51%), while motorised urban coverage is almost complete. Priyadarshan and Mishra (2026) model congested driving to 62 Bengaluru hospitals. Bhor and Mayavel (2024) model walking to parks. Ghuriki and Chanti (2025) model walking to many amenity types and do not model driving.

**What is still open.** A Bengaluru ward switch between walk and drive, for hospitals, schools, and parks, with WorldPop weights. The fact that the two modes differ would not be a new finding. The local map would be.

**How strong is this gap.** Weak as a research discovery. Useful as a control on the Gap 1 map. Keep speeds fixed, for example 4.5 km/h on foot and a simple speed by OSM road class for driving. Do not chase live congestion. That is the TomTom layer in Priyadarshan and Mishra, and it is not free.

**Feature.** A walk/drive switch that recolours the same choropleth.

**Doable in one day.** Medium, and only because the network from Gap 1 is already built. Two fixed speeds. No live traffic.

### Gap 3. Report the share of people left out, not only the ward average

**What is already done.** Marwal and Silva (2024) refuse ward averages in Delhi because people and facilities are uneven inside a ward, and they use 1 km cells. Bhor and Mayavel report the share of ward *area* inside a park service area, which can look acceptable while many residents sit outside it. Ghuriki and Chanti grid Bengaluru, so a gridded walking view of the city already exists as a preprint.

**What is still open.** A small number on the ward popup: the share of sampled WorldPop inside the ward that is more than 15 minutes from the nearest facility. That number falls out of the Gap 1 cell sample. It does not need a second method.

**How strong is this gap.** Weak if the slide says the project discovered within-ward inequality. Reasonable as one extra number on the map. A full grid explorer would repeat Ghuriki and Chanti’s preprint and will not fit in a day.

**Feature.** In the ward popup, “share of sampled population more than 15 minutes away”.

**Doable in one day.** Medium, on the same cell loop as Gap 1. Easy only if it is wrongly computed from the ward centroid.

---

## 4. Recommendation

Build Gap 1. Add the walk/drive switch if the nearest-facility script is working by midday. Gap 2 is a control on the same map, not a second project. Gap 3 is one line in the popup, from the same sample. Leave 2SFCA out.

Ward boundaries in the Bengaluru papers are the 198-ward BBMP file (Bhor and Mayavel; Ghuriki and Chanti, who use the 2015 Urban Data Portal extract). DataMeet is the public source Priyadarshan and Mishra cite. Use that file and write its year on the map. If the corporation boundary has since been redrawn, say so in one caption line rather than silently mixing two ward maps.

### Problem statement (for a slide)

Counts of hospitals, schools, and parks per ward are the numbers Bengaluru’s open dashboards already show. A ward can hold several facilities and still leave a large share of its residents a long walk from the nearest one, and a short drive changes that picture again. Published Bengaluru studies cover this in pieces: parks as walking service areas, emergency hospitals as congested drive times, or many amenities as a 15-minute walk. They do not put a count and a population-weighted travel time on the same interactive ward map for all three services. This project does that with OpenStreetMap facilities and streets, WorldPop, and public ward boundaries, so the map shows where the usual count would mis-rank a ward.

### Objectives (for a slide)

1. Map OSM hospitals, schools, and parks to Bengaluru wards and compute facilities per 10,000 people with WorldPop.
2. Estimate walk time and drive time from a sample of WorldPop cells to the nearest facility on the OSM network, then average those times by population within each ward.
3. Present an interactive map, one layer per service, that colours wards by how far the count rank and the travel-time rank diverge, with walk and drive as a switch.

---

## 5. References

Arora, A., Kulkarni, A., & Srinivasa, S. (2025). GeoHealth Karnataka: A geospatial framework for comprehensive healthcare accessibility analysis. In *Proceedings of the 19th International Symposium on Spatial and Temporal Data*. https://doi.org/10.1145/3748777.3748798

Bahale, S., Arora, A. S., & Schuetze, T. (2025). Comparative framework for multi-modal accessibility assessment within the 15-minute city concept: Application to parks and playgrounds in an Indian urban neighborhood. *ISPRS International Journal of Geo-Information, 14*(12), 479. https://doi.org/10.3390/ijgi14120479

Bhor, N., & Mayavel, D. (2024). The socio-spatial distribution and equity of access to urban parks: A case study of Bengaluru, India. *Challenges, 15*, 20. https://doi.org/10.3390/challe15020020

Das, M., Dutta, B., Roy, U., Das, S., & Rath, S. (2023). Spatial accessibility modeling to healthcare facilities in the case of health shocks of Midnapore municipality, India. *GeoJournal*. https://doi.org/10.1007/s10708-023-10838-1

Dasgupta, R., Thakur, R., & Hashimoto, S. (2025). Modelling spatial accessibility and equity of urban green spaces in New Delhi. *Discover Cities*. https://doi.org/10.1007/s44327-025-00142-7

Ghuriki, P., & Chanti, S. (2025). *One size fits none: A personalized framework for urban accessibility using exponential decay* [Preprint]. arXiv. https://arxiv.org/abs/2512.08941

Jayalakshmi G, Bose, M., & Ali, M. (2024). Assessment of elementary education in Chamarajanagara District, Karnataka: A geospatial analysis. *GeoJournal, 89*, 143. https://doi.org/10.1007/s10708-024-11096-5

Marwal, A., & Silva, E. A. (2024). Analysing inequity in accessibility to services with neighbourhood location and socio-economic characteristics in Delhi, India. *Geographical Analysis*. https://doi.org/10.1111/gean.12396

Patil, S., Miyajiwala, A., Arora, A., Raj, A., Thakkar, H., Takalika, M., & Zadey, S. (2025). *Geospatial accessibility to primary and community health centres in India* [Preprint]. medRxiv. https://doi.org/10.1101/2025.05.13.25327502

Priyadarshan, A., & Mishra, M. K. (2026). Traffic-congestion-weighted service area and population coverage for medical emergencies in Bengaluru City, India. *The GIS-IDEAS Journal, 2*(3), 15–24. https://doi.org/10.82667/gisideas.2.3_15

Singh, R., & Kour, G. (2025). Mapping rural healthcare accessibility in Jammu district India using geospatial techniques. *Discover Public Health*. https://doi.org/10.1186/s12982-025-00968-x

Weiss, D. J., Nelson, A., Vargas-Ruiz, C. A., Gligorić, K., Bavadekar, S., Gabrilovich, E., Bertozzi-Villa, A., Rozier, J., Gibson, H. S., Shekel, T., Kamath, C., Lieber, A., Schulman, K., Shao, Y., Qarkaxhija, V., Nandi, A. K., Keddie, S. H., Rumisha, S., Amratia, P., Arambepola, R., Chestnutt, E. G., Millar, J. J., Symons, T. L., Cameron, E., Battle, K. E., Bhatt, S., & Gething, P. W. (2020). Global maps of travel time to healthcare facilities. *Nature Medicine, 26*, 1835–1838. https://doi.org/10.1038/s41591-020-1059-1

---

## 6. Tools mentioned, not papers

These are for the “existing dashboards” row. Do not put them in the reference list as journal articles.

- OpenCity, BBMP ward-wise public goods: https://data.opencity.in/dataset/bbmp-ward-wise-public-goods-data
- I Change My City, OpenWorks park map: https://www.ichangemycity.com/openwork/openworkmap
- BBMP Park Monitoring System: https://pms.bbmp.gov.in/park
- Bengaluru Livability Tracker (personal prototype, Ganesh Ram): https://www.ganeshramdesigns.com/projects/bengaluru-livability-tracker
- Hyderabad Accessibility Atlas (method example, different city): https://hyderabad.urbanobservatory.in/access/
