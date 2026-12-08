# Research brief: Zindi "Underwater Vessel Noise Challenge" (French Embassy in South Africa)

The physics and literature support a vessel-noise simulator in which each added passage follows a CPA-shaped received-level curve with spreading exponent 10–20 (central 15), a shallow-water low-frequency cutoff, and spectra that peak near 20–100 Hz for large ships and broadly over 200 Hz–5 kHz for small craft; the best-supported modelling route is a simulator-trained, mask-style estimator with robust background features, domain randomisation and ensembling, validated leave-one-station-out.

**TL;DR**
- Simulator priors: large ships stay audible about 10–90 min and small craft about 1–15 min at one hydrophone; TL ≈ N·log10(r) with N = 10–20; at close range the median modern ship raises levels 17–35 dB above a quiet background between 200 Hz and 20 kHz (Veirs et al. 2016); wind, rain, snapping shrimp and mooring noise each move single bands by up to 15–35 dB.
- VTUAD v1.3.2 (Zenodo, CC BY 4.0, 32 kHz, 11 vessel classes + background) offers strict-interval WAVs (AIS-qualified single-vessel minutes, at least 2 min long); avoid the 167 wrap-around splice containers. HearMyShip's data licence could not be verified. ONC-owned data are CC BY 4.0.
- Rank 1: predict a per-cell ratio mask and aggregate it with energy weights, plus robust background features. Train on heavily randomised simulations, use a zero-inflated output and deep ensembles, and calibrate only on simulated or held-out real data, never on test inputs (the rules forbid it).

## 1. Priors table

Notation: d = CPA distance, v = speed, h = water depth, c_w/c_b = water/bottom sound speed. "SNR" means vessel-to-background energy ratio. The organisers keep their actual variation of trajectory, channel and energy secret (zindi2026), so all ranges below are deliberately wide and physics-based.

| parameter | plausible range | basis | source | confidence |
|---|---|---|---|---|
| Audible duration, large ship (>100 m), one hydrophone | 10–90 min; often longer than the 15-min window, so many windows contain only part of a passage | At 40 Hz, container-ship noise was above background up to 7 km ahead and 19 km astern;[1] at ~14 kn (7.2 m/s) that span takes ~60 min. Noisier coastal backgrounds shorten it | mckenna2011abs; mckenna2012 | medium |
| Audible duration, small craft (<25 m) | 1–15 min | No published duration found. Physics: lower source level plus near-surface (Lloyd-mirror) loss limit audibility to ~0.3–3 km; crossing twice that range at 5–25 kn (2.6–13 m/s) takes ~1–20 min | no source found (physics reasoning); context hermannsen2019, jmse2021meta | low |
| Length of usable VTUAD passages | strict intervals ≥2 min (median interval ~3 min); released containers 119–2,220 s (median 300 s) | AIS-qualified single-vessel minutes inside a 4 km inclusion radius | yuan2026vtuad | high (record) / medium (preprint figures)[2] |
| Range–time geometry around CPA | r(t)=√(d²+v²(t−t0)²); d = 0.1–5 km; v = 2–10 m/s; t0 uniform inside the window or up to ±30 min outside it, so that partial passages occur | Straight-line kinematics | gassmann2017 (CPA-centred analysis) | high (form) |
| Spreading exponent N, TL = N·log10 r | 10–20; central 15 in shallow water beyond a few depths; 18 in class-society shallow-water guidance; ~20 near CPA[3][4][5] | Ducting between surface and seabed | dtic_ada091375; ccs2024; ainslie2010; jensen2011 | medium |
| Aspect asymmetry | stern-aspect noise 5–10 dB higher than bow aspect for all ship types (McKenna et al. 2012), so the decay after CPA is slower than the rise | Propeller is at the stern | mckenna2012 | medium |
| Seawater absorption | ≈0.07 dB/km at 1 kHz; ≈0.8 dB/km at 8 kHz (Thorp) | Negligible below 2 kHz for r < 5 km | ainslie2010 | high |
| Large-ship spectrum (decidecade source level) | peak 20–100 Hz (container ships/tankers mostly <40 Hz, bulk carriers ~100 Hz); declining above ~100 Hz but measurable to >10 kHz at <3 km; per-ship scatter σ ≈ 6 dB[6][7][8] | Machinery and cavitation; J-E reference spectrum by AIS class | mckenna2012; macgillivray2021; veirs2016 | medium |
| Small-craft spectrum | flatter; energy concentrated in 200 Hz–5 kHz (4-stroke engines 200–800 Hz; speed-dependent cavitation 1–10 kHz); levels can match large ships[9][10] | Outboard/inboard engines at high RPM | shipton2025hearmyship; shipton2025mpb; shipton2026frontiers; hermannsen2019 | medium[9] |
| Shallow-water low-frequency cutoff | f_c ≈ c_w/(4h√(1−c_w²/c_b²)) ≈ 800/h Hz for c_b = 1,700 m/s: h = 10 m → ~80 Hz, 30 m → ~27 Hz, 50 m → ~16 Hz; strong extra loss below f_c | Waveguide mode cutoff | jensen2011 | medium (formula), low (station depths unknown) |
| Relative channel shape across the 25 bands | low-frequency roll-off of 0–30 dB below a corner at 30–300 Hz; broadband tilt ±10 dB/decade; per-band ripple ±3 dB; drifting slowly over minutes | Lloyd mirror (~6 dB/octave loss below a geometry-dependent frequency), multipath, bottom type | jensen2011; ainslie2010; jmse2021meta | low |
| Vessel level above ambient, per band, at close range | large ship <3 km: +32–35 dB (20–200 Hz) and +17–35 dB (200 Hz–20 kHz) above a quiet (5th-percentile) background; mean vessel contribution of 8 dB (10–500 Hz) at a South African west-coast site; small craft up to +55 dB (125 Hz) and +47 dB (2 kHz)[11][12][13] | Measured spectra | veirs2016; westcoast2022; hermannsen2019 | medium |
| Window share ↔ SNR mapping | s = E_v/(E_v+E_b), so SNR_dB = 10·log10(s/(1−s)); sampling window SNR from −25 to +25 dB gives s ≈ 0.003–0.997; also include s = 0 windows (their rate is secret)[14] | Definition of the target | zindi2026 | high (maths) |
| Wind-driven ambient | wind-dependence parameter n = 0.9–1.2 for 200 Hz–10 kHz and 0.2–0.5 below 100 Hz; spectral slope ~−5 dB/decade (10–100 Hz) and ~−15 dB/decade (0.4–20 kHz); ships dominate 10–500 Hz, wind/surface dominates 0.5–25 kHz[15][16] | Breaking waves and bubbles | hildebrand2021; hildebrand2009; wenz1962 | medium |
| Rain | rain can raise ambient levels by up to 35 dB across several hundred Hz to >20 kHz (National Research Council 2003, Ocean Noise and Marine Mammals); the light-rain peak (~15 kHz) lies above the top band | Drop impacts and bubbles | National Research Council 2003; hildebrand_mmc; ma2005rain | medium-low |
| Snapping shrimp | chorus about 20 dB above ambient between 2 and 20 kHz (Cato 1980, cited in the Springer chapter "Sources of Underwater Noise"), covering the top ~8 bands; diel swing 2–6 dB; seasonal ~15 dB (1.5–20 kHz) | Impulsive cavitation snaps | erbe_sources; bohnenstiehl2016 | medium |
| Fish/invertebrate choruses, whales | twilight choruses up to +20 dB at 100–300 Hz; humpback song 150 Hz–1 kHz in False Bay (seasonal)[17][18] | Biological | erbe_sources; falsebay_arxiv; falsebay_humpback | medium |
| Mooring/flow noise | dominates below ~150 Hz on a moored False Bay hydrophone; tide-dependent[17] | Strumming and flow | falsebay_arxiv | medium (one site) |
| Algoa Bay context | high ambient; +2 dB SPL after ship-to-ship bunkering began in 2016, which corresponds to double the noise intensity, alongside an 85% decline in St Croix penguin numbers (Pichegru et al. 2022) | AIS-based modelling plus measurements | pichegru2022 | medium |

**Band grid.** The 25 bands are decidecades (ISO 18405 "decidecade" = IEC 61260-1 "one-third octave", base 10) (isoterm; adeon2018; jomopans_terms).[19][20][21] Exact centres are f_c = 1 kHz·10^(n/10) for n = −15…+9: 31.6, 39.8, 50.1, 63.1, 79.4, 100, 126, 158, 200, 251, 316, 398, 501, 631, 794, 1000, 1259, 1585, 1995, 2512, 3162, 3981, 5012, 6310 and 7943 Hz. Edges lie at f_c·10^(±1/20), so the grid spans 28.2 Hz–8.91 kHz. Any source must therefore be sampled at ≥17.8 kHz, and 32 kHz VTUAD and 48 kHz HearMyShip both qualify.[22] Base-2 bands differ by about 0.3% in bandwidth, which is less than 0.1 dB (boem2020).[23] With 2-s Hann segments the resolution is 0.5 Hz, which puts about 14 bins in the lowest band.

**Simulator implications.**
1. Add the whole VTUAD clip energy, including its ONC ambient. The organisers state that a passage reference "may include ambient sound from its original recording" (zindi2026).[19]
2. Sample partial passages. Large-ship passages are often longer than the 15-min window.
3. Apply the channel filter in the dB domain per band, then sum in linear energy with the real background.

## 2. VTUAD v1.3.2

| item | value |
|---|---|
| URL / DOI | https://zenodo.org/records/23037895, DOI 10.5281/zenodo.23037895 (yuan2026vtuad)[24] |
| Version / date | 1.3.2, published 29 Sep 2026. A newer v1.3.3 (30 Oct 2026, DOI 10.5281/zenodo.23773305) adds conflict registers, scenario tables and a hull-disjoint split; no data-layer file changed (yuan2026vtuad133)[25] |
| Creators | Yuan H., Wang W., Li T., Chen G., Zeng L., Liu S. (Wuhan University of Science and Technology; CSSC-LINCOM Electronics)[24] |
| Licence | CC BY 4.0. Source audio is ONC data used under CC BY 4.0[24][26] |
| Content | 525 clips (509 vessel + 16 background), ~56 h, 32 kHz mono WAV; ONC icListen ICLISTENAF2523, Strait of Georgia, BC; May 2016–May 2017; 22 metadata columns (MMSI, UTC interval, vessel length/beam, CTD covariates); frozen 369/80/76 split[24][26] |
| Classes | tug, cargo, passengership, other, fishing, pleasurecraft, dredger, sailing, tanker, rescue, pilotvessel + background[2] |

**Cut rules and "strict interval".** Every label comes from AIS, and no human listened to the audio.[24][26] These rules come from the dataset's data-descriptor preprint (written for v1.2.0) as read by my subagent; the record pages confirm the strict-interval WAVs and the splice manifest.
- **Radii.** AIS messages are filtered to a 4,000 m inclusion radius, with a 6,000 m exclusion radius (inclusion + 2,000 m).[2]
- **Admitted minute.** A minute is admitted only if exactly one AIS-tracked vessel is inside the exclusion radius and all of its interpolated positions in that minute lie inside the inclusion radius.[2]
- **Strict interval.** Consecutive admitted minutes that last at least 2 min form the strict (AIS-qualified) interval.[2]
- **Background clips.** These need at least 30 consecutive minutes with no AIS vessel inside 6 km.[2]
- **Container cutting.** Audio is cut on the archive's 5-min file boundaries, so containers can exceed the interval by up to 300 s.[2] Since v1.3.0 the strict-interval WAVs are cut exactly to the AIS bounds.[24]

**Caveats the authors state.**
- v1.3.2 adds a manifest of 167 wrap-around splice clips. These are the single-source-WAV subset of the 184 containers that are exactly 300 s longer than the labelled interval, and their tail "re-reads the beginning of the same source file (audio recorded before utc_begin)". The authors recommend using the strict-interval WAVs.[24]
- AIS only confirms which vessels carry transponders. Untracked small craft may still be audible, and AIS static fields were audited, with conflict counts given as a lower bound.[24][2]
- The registry check of a 30-MMSI sample found 28 confirmed and 2 unresolved (suspected MMSI reuse).[24]
- Users can enforce hull-level split isolation through MMSI or hull_id.[24]

**For S1.** Use the strict WAVs. Group train and validation by hull_id so that no hull appears in both. Remember that "single AIS vessel within 4 km" is a geometric definition, not an audibility guarantee: some clips are weak and some contain non-AIS boats.[2]

**Required citation.** The record's own "Citation" box is rendered by JavaScript and returned no text, and CITATION.cff could not be fetched (status: not found; see Section 7). The preprint's recommended citation names only Yuan & Wang and v1.2.0, and says that users "must cite both ONC and this descriptor".[2] Recommended practice: cite the Zenodo record for v1.3.2 with all six creators, plus the ONC deployment DOI.

## 3. HearMyShip and ONC

| item | HearMyShip | Ocean Networks Canada (ONC) |
|---|---|---|
| URL | https://hearmyship.fer.hr/ ; data DOI 10.57760/sciencedb.13099 (obradovic2024rawdata); article DOI 10.1038/s41597-025-04584-x (shipton2025hearmyship)[27] | https://www.oceannetworks.ca/data/ ; https://data.oceannetworks.ca/SearchHydrophoneData (onc_policy)[28][29] |
| Version | Data record cited as 2024 ("Accessed 11-09-2024"); record version number not found; code record 10.57760/sciencedb.13532 | Continuously growing archive; versioned per deployment DOI, e.g. 10.34943/b521061b-43e8-49d7-8831-e34d4612521d (onc_deployment)[27][30] |
| Licence | Data licence: not found (the ScienceDB page could not be opened). The article is open access under CC BY-NC-ND 4.0 per Nature metadata[27][31] | ONC-owned data: CC BY 4.0. Partner-owned data may be CC BY-NC or more restrictive, and mixed reuse inherits the most restrictive licence[32] |
| Content | 1,148 vessels of opportunity (ferries, fishing boats, yachts, speed boats) at St Anthony's Channel, Šibenik, Croatia; source pressure levels at CPA, photos/video, speed, size, type; 9 visual classes; recorder ran 07:00–19:00, 48 kHz, 24-bit; most vessels <55 m (shipton2025mpb)[27][9][10] | Cabled-observatory hydrophones (e.g. icListen) in the NE Pacific, Strait of Georgia and Arctic; calibrated waveform data, wav/flac/mp3 and spectrogram products[9][33][22][34][35][30] |
| Access | Web front end (filter, compare, download) plus ScienceDB deposit; login requirement not determined[27] | Free; a secondary source states that registration is needed only for batch orders and API tokens (not confirmed on an ONC page)[27][36] |
| Citation | Cite the article and the data DOI | Cite the deployment DOI: `Ocean Networks Canada Society. <year>. <site> Hydrophone Deployed <date>. https://doi.org/…`[30] |

**Relevance.** HearMyShip covers the small-craft spectral range that VTUAD under-represents, and it measures directly beneath the vessel.[10] That near-field geometry differs from the coastal-receiver geometry in South Africa, so a channel model must be applied. The data licence is unresolved, so do not redistribute derived files. ONC is upstream of VTUAD.[24] Under the user's no-login rule, VTUAD is the practical route to ONC audio.

## 4. Modelling approaches (ranked)

The evidence below is methodological, from published work and the organisers' target definition. No participant statements are used.

1. **Per-cell ratio-mask estimation with energy-weighted aggregation.** The target equals Σ(mask·E)/ΣE over observed cells, where E is the observed linear energy, so a network (a small 2-D CNN or U-Net over the 15×25 grid) can predict an ideal ratio mask per cell and sum it. Ratio-mask targets outperform direct spectral targets in supervised separation (wang2014). The aggregation makes any common gain offset cancel, which matters because the data are uncalibrated. Per-band gain offsets do not fully cancel, so randomise them during training.
2. **Robust background estimation as features.** Per-band low percentiles and minimum statistics across minutes (martin2001), low-rank plus sparse decomposition (candes2011) or NMF (lee1999nmf) separate the stationary background from transients. One limitation: large-ship passages can fill the whole 15-min window (Section 1), and then within-window minima are biased. So also learn per-site spectral priors from the 1.7 M real training records, which the rules allow (zindi2026).[19][14]
3. **Domain randomisation over every prior in Section 1** (tobin2017). Randomise CPA geometry, N, channel tilt and roll-off, SNR, per-band gain and VTUAD class mix, and add SpecAugment-style masking of minutes and bands to mimic NaN cells (park2019). This is the main defence against simulator mismatch.
4. **Physics-informed features.** These include cross-band temporal coherence (a vessel raises many bands together along a CPA-shaped curve, while wind varies slowly and shrimp affect only bands above 2 kHz), the fit of a CPA template (Section 1), spectral slope and low/high-band ratios. They suit gradient-boosted trees, which also give fast ablations for the write-up.
5. **Output head for a bounded, zero-inflated target.** Use a hurdle head, P(addition) × E[s | addition], trained with MSE on the product. That product is the conditional mean, which is what RMSE rewards. Zero-or-one-inflated beta likelihoods (ospina2012; ferrari2004) suit auxiliary training or uncertainty estimates. Do not threshold the outputs, which the rules also discourage (zindi2026).[14]
6. **Deep ensembles across simulator settings** (lakshminarayanan2017). Train members under different prior widths and seeds and average them. Disagreement between members gives the uncertainty the write-up needs.
7. **Post-hoc calibration and shrinkage.** Fit isotonic regression (zadrozny2002) on held-out simulated windows built from held-out stations, or on real held-out periods. The rules forbid fitting or calibrating on test inputs (zindi2026).[37][14]
8. **Pretrained audio backbones (PANNs, AST).** These fit poorly because the input is 15 min × 25 decidecades rather than log-mel frames (kong2020; gong2021). Use them only to embed VTUAD/HearMyShip audio for clustering or to stratify vessel types in the simulator.

**Validation.** Hold out whole stations and periods (leave-one-station-out), as the write-up rules require, and also hold out VTUAD hulls.[14]

## 5. Write-up context

**Research at or near the stations.**
- **Algoa Bay (Bird Island, St Croix Island, Cape Recife).** The first soundscape baseline for two Eastern Cape bays found vessel noise a major contributor and warned that the busier Durban and Cape Town waters are likely worse (chatter2022).[38] Pichegru et al. (2022) found that noise rose significantly by 2 dB SPL after ship-to-ship bunkering began in 2016, corresponding to double the noise intensity, and that this coincided with an 85% decline in penguin numbers on St Croix Island (pichegru2022).
- **False Bay (Fish Hoek).** Moored recorders at Smitswinkel Bay, Fish Hoek, Strandfontein and Rooi-Els were used to track humpback whale song (falsebay_humpback), and mooring and flow noise dominates below 150 Hz there (falsebay_arxiv).[39][17]
- **West coast (near Saldanha Bay).** Vessel traffic drove noise below 500 Hz (westcoast2022).[40]
- **Richards Bay.** The Richards Bay Humpback Dolphin Project redeployed a hydrophone in August 2026 (richardsbay2026; news source).[41]
- **Who runs the hydrophones.** The organisers name SAEON, SANBI and the SA URN Consortium as data suppliers (zindi2026).[42][14] Per-station operators: not found in public sources (searched the Zindi pages and news results).

**Shipping-density sources.**
- **World Bank/IMF Global Shipping Traffic Density.** Global, so it covers South Africa; hourly AIS from Jan 2015 to Feb 2021 on a 0.005° grid; CC BY 4.0 (worldbank_gstd).[43][44]
- **Global Fishing Watch.** AIS presence and fishing effort; CC BY-NC 4.0, non-commercial only; bulk download needs registration (gfw_effort).[45][46][47]
- **EMODnet vessel density.** Europe-only, so not useful for South Africa (not checked this session).
- **Caveat for all three.** AIS misses most small craft: in Hermannsen et al. (2019), only 34 of 198 vessels (17%) transmitted AIS (hermannsen2019).

**Pressure maps from uncalibrated data.** The organisers require relative units unless calibration is verified, plus coverage, time alignment, uncertainty and validated interpolation (zindi2026).[14] Recommended conventions:
- Express levels as dB relative to a per-recorder reference, such as the long-term median per band.
- Report percentile levels (L5/L50/L95) and spectral probability density (merchant2013).
- Follow the processing chain of Merchant et al. (merchant2015) and the ADEON band and metadata conventions (adeon2018).
- Map "median predicted vessel share" and "hours above threshold" per site with CIs, and label the result a "relative acoustic activity proxy". Never present it as Pa or dB re 1 µPa.

**Uncertainty with repeated measurements.** Minutes and windows are autocorrelated, so use a moving-block (kunsch1989) or stationary (politis1994) bootstrap with day-length blocks, nested within station. The VTUAD authors used a clip-clustered paired bootstrap, which is a comparable design (yuan2026vtuad).[24]

**Interpretability for 15×25 inputs.**
- Integrated gradients (sundararajan2017) give cell-level attributions.
- SHAP/TreeSHAP (lundberg2017) explains the feature models.
- Grad-CAM (selvaraju2017) suits the CNNs.
- Systematic band or minute occlusion (zeiler2014) is the most direct check.
- Report attribution mass per band group (<100 Hz, 0.1–1 kHz, 1–8 kHz) against known confounders such as shrimp and mooring noise.

## 6. References

1. zindi2026 — Zindi. Underwater Vessel Noise Challenge by the French Embassy in South Africa (Info, Data, Rules). https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge
2. yuan2026vtuad — Yuan H. et al. (2026) VTUAD … Reconstructed from ONC Archives, v1.3.2. Zenodo. https://doi.org/10.5281/zenodo.23037895
3. yuan2026vtuad133 — same, v1.3.3. https://doi.org/10.5281/zenodo.23773305
4. vtuad_ieee — VTUAD: Vessel Type Underwater Acoustic Data (original). IEEE DataPort. https://doi.org/10.21227/msg0-ag12 [48]
5. shipton2025hearmyship — Shipton M. et al. (2025) Sci. Data 12:289. https://doi.org/10.1038/s41597-025-04584-x
6. obradovic2024rawdata — Obradović J., Shipton M. (2024) Raw data for the hearmyship data repository. https://doi.org/10.57760/sciencedb.13099 [27]
7. shipton2025mpb — Shipton M. et al. (2025) Mar. Pollut. Bull. 216:117903. https://doi.org/10.1016/j.marpolbul.2025.117903 [49]
8. shipton2026frontiers — Shipton M., Diamant R. (2026) Front. Mar. Sci. 13:1759355. https://doi.org/10.3389/fmars.2026.1759355
9. onc_policy — Ocean Networks Canada. Data Policy. https://www.oceannetworks.ca/data/data-policy/
10. onc_deployment — ONC Society (2017) Fraser River Delta Lower Slope Hydrophone Deployed 2017-06-24. https://doi.org/10.34943/b521061b-43e8-49d7-8831-e34d4612521d
11. macgillivray2021 — MacGillivray A., de Jong C. (2021) JMSE 9:369. https://doi.org/10.3390/jmse9040369
12. mckenna2012 — McKenna M.F. et al. (2012) JASA 131:92–103. https://doi.org/10.1121/1.3664100
13. mckenna2011abs — McKenna M.F. et al. (2011) JASA 129(4 Suppl.):2368 (abstract). https://pubs.aip.org/asa/jasa/article/129/4_Supplement/2368/671302/
14. veirs2016 — Veirs S., Veirs V., Wood J.D. (2016) PeerJ 4:e1657. https://doi.org/10.7717/peerj.1657
15. hermannsen2019 — Hermannsen L. et al. (2019) Sci. Rep. 9:15477. https://doi.org/10.1038/s41598-019-51222-9
16. gassmann2017 — Gassmann M., Wiggins S.M., Hildebrand J.A. (2017) JASA 142:1563–1574. https://pmc.ncbi.nlm.nih.gov/articles/PMC5612799/
17. jmse2021meta — A Review and Meta-Analysis of Underwater Noise Radiated by Small (<25 m Length) Vessels (2021) JMSE 9(8):827. https://www.mdpi.com/2077-1312/9/8/827
18. hildebrand2009 — Hildebrand J.A. (2009) MEPS 395:5–20. https://doi.org/10.3354/meps08353
19. hildebrand2021 — Hildebrand J.A. et al. (2021) An empirical model for wind-generated ocean noise. JASA 149(6):4516. https://pubs.aip.org/asa/jasa/article/149/6/4516/1059383
20. hildebrand_mmc — Hildebrand J.A. Sources of Anthropogenic Sound in the Marine Environment (Marine Mammal Commission). https://www.mmc.gov/wp-content/uploads/hildebrand.pdf
21. wenz1962 — Wenz G.M. (1962) JASA 34:1936–1956. https://doi.org/10.1121/1.1909155
22. ma2005rain — Ma B.B., Nystuen J.A., Lien R.-C. (2005) JASA 117(6):3555–3565. https://doi.org/10.1121/1.1910283
23. erbe_sources — "Sources of Underwater Noise" (book chapter, Springer). https://link.springer.com/chapter/10.1007/978-3-031-77022-7_2
24. bohnenstiehl2016 — Bohnenstiehl D.R. et al. (2016) The curious acoustic behavior of estuarine snapping shrimp. PLoS ONE. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4711987/
25. ainslie2010 — Ainslie M.A. (2010) Principles of Sonar Performance Modelling. Springer. https://doi.org/10.1007/978-3-540-87662-5
26. jensen2011 — Jensen F.B., Kuperman W.A., Porter M.B., Schmidt H. (2011) Computational Ocean Acoustics, 2nd ed. Springer. https://doi.org/10.1007/978-1-4419-8678-8
27. dtic_ada091375 — A Simple Formula to Calculate Shallow-Water Transmission Loss (DTIC ADA091375). https://apps.dtic.mil/sti/tr/pdf/ADA091375.pdf
28. ccs2024 — China Classification Society (2024) Guidance Notes GD022-2024. https://www.ccs.org.cn/ccswzen/file/download?fileid=202412261018620432
29. isoterm — Ainslie M.A. et al. A Terminology Standard for Underwater Acoustics (ISO 18405) (NPL eprint). https://eprintspublications.npl.co.uk/9633/1/eid9633.pdf
30. adeon2018 — ADEON Underwater Soundscape and Modeling Metadata Standard v1.0. https://adeon.unh.edu/sites/default/files/user-uploads/ADEON%20Soundscape%20Specification%20Deliverable%20v1.0%20FINAL%20Submission.pdf
31. jomopans_terms — JOMOPANS WP3 Standard terminology (2018). https://northsearegion.eu/media/17741/jomopans_wp3-standard-terminology_final.pdf
32. boem2020 — BOEM 2020-011 report. https://espis.boem.gov/final%20reports/BOEM_2020-011.pdf
33. merchant2015 — Merchant N.D. et al. (2015) Methods Ecol. Evol. 6:257–265. https://doi.org/10.1111/2041-210X.12330
34. merchant2013 — Merchant N.D. et al. (2013) Spectral probability density as a tool for ambient noise analysis. JASA 133(4):EL262–EL267. https://doi.org/10.1121/1.4794934
35. pichegru2022 — Pichegru L. et al. (2022) Maritime traffic trends around the southern tip of Africa. Sci. Total Environ. https://www.sciencedirect.com/science/article/abs/pii/S0048969722049774
36. chatter2022 — Underwater Chatter for the Win: A First Assessment of Underwater Soundscapes in Two Bays along the Eastern Cape Coast of South Africa (2022) JMSE 10(6):746. https://doi.org/10.3390/jmse10060746
37. westcoast2022 — Acoustic detectability of whales amidst underwater noise off the west coast of South Africa. https://repository.up.ac.za/server/api/core/bitstreams/4e1e47e1-52ee-4a9a-b56e-921eeada8064/content
38. falsebay_humpback — Singing in South Africa: Monitoring the occurrence of humpback whale song (False Bay). https://repository.up.ac.za/server/api/core/bitstreams/cd9e9cfe-4514-41cd-96d6-b42a411fe829/content
39. falsebay_arxiv — Soft-Output Signal Detection for Cetacean Vocalizations… (2022). https://arxiv.org/abs/2211.01065
40. richardsbay2026 — Zululand Observer/Citizen (12 Aug 2026) Underwater Richards Bay dolphin research is back in tune. https://www.citizen.co.za/zululand-observer/news-headlines/local-news/2026/08/12/underwater-richards-bay-dolphin-research-is-back-in-tune/
41. worldbank_gstd — World Bank (2023) Global Shipping Traffic Density. https://datacatalog.worldbank.org/search/dataset/0037580/global-shipping-traffic-density
42. gfw_effort — Global Fishing Watch (2025) Global AIS-based Apparent Fishing Effort Dataset v3.0. https://doi.org/10.5281/zenodo.14982712
43. wang2014 — Wang Y., Narayanan A., Wang D. (2014) IEEE/ACM TASLP 22(12):1849–1858. https://doi.org/10.1109/TASLP.2014.2352935
44. martin2001 — Martin R. (2001) IEEE TSAP 9(5):504–512. https://doi.org/10.1109/89.928915
45. candes2011 — Candès E.J. et al. (2011) J. ACM 58(3):11. https://doi.org/10.1145/1970392.1970395
46. lee1999nmf — Lee D.D., Seung H.S. (1999) Nature 401:788–791. https://doi.org/10.1038/44565
47. tobin2017 — Tobin J. et al. (2017) Domain randomization… arXiv:1703.06907. https://arxiv.org/abs/1703.06907
48. park2019 — Park D.S. et al. (2019) SpecAugment. arXiv:1904.08779. https://arxiv.org/abs/1904.08779
49. ferrari2004 — Ferrari S., Cribari-Neto F. (2004) J. Appl. Stat. 31(7):799–815. https://doi.org/10.1080/0266476042000214501
50. ospina2012 — Ospina R., Ferrari S.L.P. (2012) CSDA 56(6):1609–1623. https://doi.org/10.1016/j.csda.2011.10.005
51. lakshminarayanan2017 — Lakshminarayanan B. et al. (2017) Deep ensembles. arXiv:1612.01474. https://arxiv.org/abs/1612.01474
52. zadrozny2002 — Zadrozny B., Elkan C. (2002) KDD. https://doi.org/10.1145/775047.775151
53. kong2020 — Kong Q. et al. (2020) PANNs. IEEE/ACM TASLP 28:2880–2894. https://doi.org/10.1109/TASLP.2020.3030497
54. gong2021 — Gong Y., Chung Y.-A., Glass J. (2021) AST. arXiv:2104.01778. https://arxiv.org/abs/2104.01778
55. kunsch1989 — Künsch H.R. (1989) Ann. Stat. 17(3):1217–1241. https://doi.org/10.1214/aos/1176347265
56. politis1994 — Politis D.N., Romano J.P. (1994) JASA 89(428):1303–1313. https://doi.org/10.1080/01621459.1994.10476870
57. sundararajan2017 — Sundararajan M. et al. (2017) Integrated gradients. arXiv:1703.01365. https://arxiv.org/abs/1703.01365
58. lundberg2017 — Lundberg S.M., Lee S.-I. (2017) SHAP. arXiv:1705.07874. https://arxiv.org/abs/1705.07874
59. selvaraju2017 — Selvaraju R.R. et al. (2017) Grad-CAM. arXiv:1610.02391. https://arxiv.org/abs/1610.02391
60. zeiler2014 — Zeiler M.D., Fergus R. (2014) Visualizing and understanding CNNs. arXiv:1311.2901. https://arxiv.org/abs/1311.2901

```bibtex
@misc{zindi2026, title={Underwater Vessel Noise Challenge by the French Embassy in South Africa}, author={{Zindi}}, year={2026}, howpublished={\url{https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge}}}
@dataset{yuan2026vtuad, author={Yuan, Hao and Wang, Wenbo and Li, Tian and Chen, Guici and Zeng, Lingjiang and Liu, Sixian}, title={VTUAD: An AIS-Auto-Labeled Vessel-Type Underwater Acoustic Dataset Reconstructed from Ocean Networks Canada Archives}, version={1.3.2}, publisher={Zenodo}, year={2026}, doi={10.5281/zenodo.23037895}}
@dataset{yuan2026vtuad133, author={Yuan, Hao and Wang, Wenbo and Li, Tian and Chen, Guici and Zeng, Lingjiang and Liu, Sixian}, title={VTUAD: An AIS-Auto-Labeled Vessel-Type Underwater Acoustic Dataset Reconstructed from Ocean Networks Canada Archives}, version={1.3.3}, publisher={Zenodo}, year={2026}, doi={10.5281/zenodo.23773305}}
@misc{vtuad_ieee, title={VTUAD: Vessel Type Underwater Acoustic Data}, author={{Authors not verified}}, publisher={IEEE DataPort}, doi={10.21227/msg0-ag12}}
@article{shipton2025hearmyship, author={Shipton, Mark and Obradovi{\'c}, Juraj and Ferreira, Fausto and Mi{\v{s}}kovi{\'c}, Nikola and Bulat, Tomislav and Cukrov, Neven and Diamant, Roee}, title={A Database of Underwater Radiated Noise from Small Vessels in the Coastal Area}, journal={Scientific Data}, volume={12}, pages={289}, year={2025}, doi={10.1038/s41597-025-04584-x}}
@dataset{obradovic2024rawdata, author={Obradovi{\'c}, Juraj and Shipton, Mark}, title={Raw data for the hearmyship data repository: optical and acoustic files of vessels}, publisher={Science Data Bank}, year={2024}, doi={10.57760/sciencedb.13099}}
@article{shipton2025mpb, author={Shipton, Mark and Obradovi{\'c}, Juraj and Mi{\v{s}}kovi{\'c}, Nikola and Diamant, Roee}, title={Underwater radiated noise characteristics of small vessels -- An analysis of the HearMyShip database}, journal={Marine Pollution Bulletin}, volume={216}, pages={117903}, year={2025}, doi={10.1016/j.marpolbul.2025.117903}}
@article{shipton2026frontiers, author={Shipton, Mark and Diamant, Roee}, title={Regularized log-linear models for predicting underwater radiated noise spectra of small vessels}, journal={Frontiers in Marine Science}, volume={13}, pages={1759355}, year={2026}, doi={10.3389/fmars.2026.1759355}}
@misc{onc_policy, author={{Ocean Networks Canada}}, title={Data Policy}, howpublished={\url{https://www.oceannetworks.ca/data/data-policy/}}}
@dataset{onc_deployment, author={{Ocean Networks Canada Society}}, title={Fraser River Delta Lower Slope Hydrophone Deployed 2017-06-24}, year={2017}, doi={10.34943/b521061b-43e8-49d7-8831-e34d4612521d}}
@article{macgillivray2021, author={MacGillivray, Alexander and de Jong, Christ}, title={A Reference Spectrum Model for Estimating Source Levels of Marine Shipping Based on Automated Identification System Data}, journal={Journal of Marine Science and Engineering}, volume={9}, number={4}, pages={369}, year={2021}, doi={10.3390/jmse9040369}}
@article{mckenna2012, author={McKenna, Megan F. and Ross, Donald and Wiggins, Sean M. and Hildebrand, John A.}, title={Underwater radiated noise from modern commercial ships}, journal={Journal of the Acoustical Society of America}, volume={131}, number={1}, pages={92--103}, year={2012}, doi={10.1121/1.3664100}}
@misc{mckenna2011abs, author={McKenna, Megan F. and Ross, Donald and Wiggins, Sean M. and Hildebrand, John A.}, title={Measurements of radiated underwater noise from modern merchant ships relevant to noise impacts on marine mammals}, howpublished={J. Acoust. Soc. Am. 129(4 Suppl.):2368, \url{https://pubs.aip.org/asa/jasa/article/129/4_Supplement/2368/671302/}}, year={2011}}
@article{veirs2016, author={Veirs, Scott and Veirs, Val and Wood, Jason D.}, title={Ship noise extends to frequencies used for echolocation by endangered killer whales}, journal={PeerJ}, volume={4}, pages={e1657}, year={2016}, doi={10.7717/peerj.1657}}
@article{hermannsen2019, author={Hermannsen, Line and Mikkelsen, Lonnie and Tougaard, Jakob and Beedholm, Kristian and Johnson, Mark and Madsen, Peter T.}, title={Recreational vessels without Automatic Identification System (AIS) dominate anthropogenic noise contributions to a shallow water soundscape}, journal={Scientific Reports}, volume={9}, pages={15477}, year={2019}, doi={10.1038/s41598-019-51222-9}}
@article{gassmann2017, author={Gassmann, Martin and Wiggins, Sean M. and Hildebrand, John A.}, title={Deep-water measurements of container ship radiated noise signatures and directionality}, journal={Journal of the Acoustical Society of America}, volume={142}, number={3}, pages={1563--1574}, year={2017}, url={https://pmc.ncbi.nlm.nih.gov/articles/PMC5612799/}}
@article{jmse2021meta, author={{Authors not verified}}, title={A Review and Meta-Analysis of Underwater Noise Radiated by Small (<25 m Length) Vessels}, journal={Journal of Marine Science and Engineering}, volume={9}, number={8}, pages={827}, year={2021}, url={https://www.mdpi.com/2077-1312/9/8/827}}
@article{hildebrand2009, author={Hildebrand, John A.}, title={Anthropogenic and natural sources of ambient noise in the ocean}, journal={Marine Ecology Progress Series}, volume={395}, pages={5--20}, year={2009}, doi={10.3354/meps08353}}
@article{hildebrand2021, author={Hildebrand, John A. and others}, title={An empirical model for wind-generated ocean noise}, journal={Journal of the Acoustical Society of America}, volume={149}, number={6}, pages={4516}, year={2021}, url={https://pubs.aip.org/asa/jasa/article/149/6/4516/1059383}}
@misc{hildebrand_mmc, author={Hildebrand, John A.}, title={Sources of Anthropogenic Sound in the Marine Environment}, howpublished={Marine Mammal Commission, \url{https://www.mmc.gov/wp-content/uploads/hildebrand.pdf}}}
@article{wenz1962, author={Wenz, Gordon M.}, title={Acoustic ambient noise in the ocean: Spectra and sources}, journal={Journal of the Acoustical Society of America}, volume={34}, pages={1936--1956}, year={1962}, doi={10.1121/1.1909155}}
@article{ma2005rain, author={Ma, Barry B. and Nystuen, Jeffrey A. and Lien, Ren-Chieh}, title={Prediction of underwater sound levels from rain and wind}, journal={Journal of the Acoustical Society of America}, volume={117}, number={6}, pages={3555--3565}, year={2005}, doi={10.1121/1.1910283}}
@incollection{erbe_sources, author={{Authors not verified}}, title={Sources of Underwater Noise}, publisher={Springer}, url={https://link.springer.com/chapter/10.1007/978-3-031-77022-7_2}}
@article{bohnenstiehl2016, author={Bohnenstiehl, DelWayne R. and others}, title={The Curious Acoustic Behavior of Estuarine Snapping Shrimp: Temporal Patterns of Snapping Shrimp Sound in Sub-Tidal Oyster Reef Habitat}, journal={PLoS ONE}, year={2016}, url={https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4711987/}}
@book{ainslie2010, author={Ainslie, Michael A.}, title={Principles of Sonar Performance Modelling}, publisher={Springer}, year={2010}, doi={10.1007/978-3-540-87662-5}}
@book{jensen2011, author={Jensen, Finn B. and Kuperman, William A. and Porter, Michael B. and Schmidt, Henrik}, title={Computational Ocean Acoustics}, edition={2}, publisher={Springer}, year={2011}, doi={10.1007/978-1-4419-8678-8}}
@techreport{dtic_ada091375, author={{Authors not verified}}, title={A Simple Formula to Calculate Shallow-Water Transmission Loss}, institution={DTIC ADA091375}, url={https://apps.dtic.mil/sti/tr/pdf/ADA091375.pdf}}
@misc{ccs2024, author={{China Classification Society}}, title={Guidance Notes GD022-2024}, year={2024}, howpublished={\url{https://www.ccs.org.cn/ccswzen/file/download?fileid=202412261018620432}}}
@misc{isoterm, author={Ainslie, Michael A. and others}, title={A Terminology Standard for Underwater Acoustics and the Benefits of International Standardization}, howpublished={\url{https://eprintspublications.npl.co.uk/9633/1/eid9633.pdf}}}
@techreport{adeon2018, author={{ADEON project}}, title={Underwater Soundscape and Modeling Metadata Standard, Version 1.0}, url={https://adeon.unh.edu/sites/default/files/user-uploads/ADEON%20Soundscape%20Specification%20Deliverable%20v1.0%20FINAL%20Submission.pdf}}
@techreport{jomopans_terms, author={{JOMOPANS}}, title={WP3 Standard Terminology}, year={2018}, url={https://northsearegion.eu/media/17741/jomopans_wp3-standard-terminology_final.pdf}}
@techreport{boem2020, author={{BOEM}}, title={A Parametric Analysis and Sensitivity Study of the Acoustic Propagation (BOEM 2020-011)}, year={2020}, url={https://espis.boem.gov/final%20reports/BOEM_2020-011.pdf}}
@article{merchant2015, author={Merchant, Nathan D. and Fristrup, Kurt M. and Johnson, Mark P. and Tyack, Peter L. and Witt, Matthew J. and Blondel, Philippe and Parks, Susan E.}, title={Measuring acoustic habitats}, journal={Methods in Ecology and Evolution}, volume={6}, number={3}, pages={257--265}, year={2015}, doi={10.1111/2041-210X.12330}}
@article{merchant2013, author={Merchant, Nathan D. and others}, title={Spectral probability density as a tool for ambient noise analysis}, journal={Journal of the Acoustical Society of America}, volume={133}, number={4}, pages={EL262--EL267}, year={2013}, doi={10.1121/1.4794934}}
@article{pichegru2022, author={Pichegru, Lorien and others}, title={Maritime traffic trends around the southern tip of Africa -- Did marine noise pollution contribute to the local penguins' collapse?}, journal={Science of the Total Environment}, year={2022}, url={https://www.sciencedirect.com/science/article/abs/pii/S0048969722049774}}
@article{chatter2022, author={{Authors not verified}}, title={Underwater Chatter for the Win: A First Assessment of Underwater Soundscapes in Two Bays along the Eastern Cape Coast of South Africa}, journal={Journal of Marine Science and Engineering}, volume={10}, number={6}, pages={746}, year={2022}, doi={10.3390/jmse10060746}}
@misc{westcoast2022, author={{Authors not verified}}, title={Acoustic detectability of whales amidst underwater noise off the west coast of South Africa}, howpublished={\url{https://repository.up.ac.za/server/api/core/bitstreams/4e1e47e1-52ee-4a9a-b56e-921eeada8064/content}}}
@misc{falsebay_humpback, author={{Authors not verified}}, title={Singing in South Africa: Monitoring the occurrence of humpback whale song}, howpublished={\url{https://repository.up.ac.za/server/api/core/bitstreams/cd9e9cfe-4514-41cd-96d6-b42a411fe829/content}}}
@misc{falsebay_arxiv, author={{Authors not verified}}, title={Soft-Output Signal Detection for Cetacean Vocalizations Using Spectral Entropy, K-Means Clustering and the Continuous Wavelet Transform}, year={2022}, eprint={2211.01065}, archivePrefix={arXiv}}
@misc{richardsbay2026, author={{Zululand Observer}}, title={Underwater Richards Bay dolphin research is back in tune}, year={2026}, howpublished={\url{https://www.citizen.co.za/zululand-observer/news-headlines/local-news/2026/08/12/underwater-richards-bay-dolphin-research-is-back-in-tune/}}}
@misc{worldbank_gstd, author={{World Bank Group}}, title={Global Shipping Traffic Density}, year={2023}, howpublished={\url{https://datacatalog.worldbank.org/search/dataset/0037580/global-shipping-traffic-density}}}
@dataset{gfw_effort, author={{Global Fishing Watch}}, title={Global AIS-based Apparent Fishing Effort Dataset}, version={3.0.0}, year={2025}, doi={10.5281/zenodo.14982712}}
@article{wang2014, author={Wang, Yuxuan and Narayanan, Arun and Wang, DeLiang}, title={On Training Targets for Supervised Speech Separation}, journal={IEEE/ACM Transactions on Audio, Speech, and Language Processing}, volume={22}, number={12}, pages={1849--1858}, year={2014}, doi={10.1109/TASLP.2014.2352935}}
@article{martin2001, author={Martin, Rainer}, title={Noise power spectral density estimation based on optimal smoothing and minimum statistics}, journal={IEEE Transactions on Speech and Audio Processing}, volume={9}, number={5}, pages={504--512}, year={2001}, doi={10.1109/89.928915}}
@article{candes2011, author={Cand{\`e}s, Emmanuel J. and Li, Xiaodong and Ma, Yi and Wright, John}, title={Robust principal component analysis?}, journal={Journal of the ACM}, volume={58}, number={3}, pages={11}, year={2011}, doi={10.1145/1970392.1970395}}
@article{lee1999nmf, author={Lee, Daniel D. and Seung, H. Sebastian}, title={Learning the parts of objects by non-negative matrix factorization}, journal={Nature}, volume={401}, pages={788--791}, year={1999}, doi={10.1038/44565}}
@misc{tobin2017, author={Tobin, Josh and others}, title={Domain Randomization for Transferring Deep Neural Networks from Simulation to the Real World}, year={2017}, eprint={1703.06907}, archivePrefix={arXiv}}
@misc{park2019, author={Park, Daniel S. and others}, title={SpecAugment: A Simple Data Augmentation Method for Automatic Speech Recognition}, year={2019}, eprint={1904.08779}, archivePrefix={arXiv}}
@article{ferrari2004, author={Ferrari, Silvia and Cribari-Neto, Francisco}, title={Beta Regression for Modelling Rates and Proportions}, journal={Journal of Applied Statistics}, volume={31}, number={7}, pages={799--815}, year={2004}, doi={10.1080/0266476042000214501}}
@article{ospina2012, author={Ospina, Raydonal and Ferrari, Silvia L. P.}, title={A general class of zero-or-one inflated beta regression models}, journal={Computational Statistics \& Data Analysis}, volume={56}, number={6}, pages={1609--1623}, year={2012}, doi={10.1016/j.csda.2011.10.005}}
@misc{lakshminarayanan2017, author={Lakshminarayanan, Balaji and Pritzel, Alexander and Blundell, Charles}, title={Simple and Scalable Predictive Uncertainty Estimation using Deep Ensembles}, year={2017}, eprint={1612.01474}, archivePrefix={arXiv}}
@inproceedings{zadrozny2002, author={Zadrozny, Bianca and Elkan, Charles}, title={Transforming classifier scores into accurate multiclass probability estimates}, booktitle={Proc. KDD}, year={2002}, doi={10.1145/775047.775151}}
@article{kong2020, author={Kong, Qiuqiang and others}, title={PANNs: Large-Scale Pretrained Audio Neural Networks for Audio Pattern Recognition}, journal={IEEE/ACM Transactions on Audio, Speech, and Language Processing}, volume={28}, pages={2880--2894}, year={2020}, doi={10.1109/TASLP.2020.3030497}}
@misc{gong2021, author={Gong, Yuan and Chung, Yu-An and Glass, James}, title={AST: Audio Spectrogram Transformer}, year={2021}, eprint={2104.01778}, archivePrefix={arXiv}}
@article{kunsch1989, author={K{\"u}nsch, Hans R.}, title={The Jackknife and the Bootstrap for General Stationary Observations}, journal={Annals of Statistics}, volume={17}, number={3}, pages={1217--1241}, year={1989}, doi={10.1214/aos/1176347265}}
@article{politis1994, author={Politis, Dimitris N. and Romano, Joseph P.}, title={The Stationary Bootstrap}, journal={Journal of the American Statistical Association}, volume={89}, number={428}, pages={1303--1313}, year={1994}, doi={10.1080/01621459.1994.10476870}}
@misc{sundararajan2017, author={Sundararajan, Mukund and Taly, Ankur and Yan, Qiqi}, title={Axiomatic Attribution for Deep Networks}, year={2017}, eprint={1703.01365}, archivePrefix={arXiv}}
@misc{lundberg2017, author={Lundberg, Scott M. and Lee, Su-In}, title={A Unified Approach to Interpreting Model Predictions}, year={2017}, eprint={1705.07874}, archivePrefix={arXiv}}
@misc{selvaraju2017, author={Selvaraju, Ramprasaath R. and others}, title={Grad-CAM: Visual Explanations from Deep Networks via Gradient-based Localization}, year={2017}, eprint={1610.02391}, archivePrefix={arXiv}}
@misc{zeiler2014, author={Zeiler, Matthew D. and Fergus, Rob}, title={Visualizing and Understanding Convolutional Networks}, year={2014}, eprint={1311.2901}, archivePrefix={arXiv}}
```

**Source links for the bracketed marks.** A mark such as [14] in the text points to the web page in the table below. These marks are separate from the numbered reference list above, so [27] means the page listed here, not reference 27.

| mark | URL |
|---|---|
| [1] | https://pubs.aip.org/asa/jasa/article/129/4_Supplement/2368/671302/Measurements-of-radiated-underwater-noise-from |
| [2] | https://www.preprints.org/frontend/manuscript/adc3f63e1f3b845b0dd0a1cda0b33583/download_pub |
| [3] | https://www.ccs.org.cn/ccswzen/file/download?fileid=202412261018620432 |
| [4] | https://apps.dtic.mil/sti/tr/pdf/ADA091375.pdf |
| [5] | https://arxiv.org/pdf/2609.18824 |
| [6] | https://www.researchgate.net/publication/350509841_A_Reference_Spectrum_Model_for_Estimating_Source_Levels_of_Marine_Shipping_Based_on_Automated_Identification_System_Data |
| [7] | https://pubs.aip.org/asa/jasa/article-abstract/131/1/92/822905/Underwater-radiated-noise-from-modern-commercial?redirectedFrom=fulltext |
| [8] | https://www.researchgate.net/publication/308896529_Ship_noise_in_an_urban_estuary_extends_to_frequencies_used_for_echolocation_by_endangered_killer_whales |
| [9] | https://www.sciencedirect.com/science/article/pii/S0025326X25003789 |
| [10] | https://nature.com/articles/s41597-025-04584-x |
| [11] | https://dosits.org/animals/effects-of-sound/anthropogenic-sources/small-vessels/ |
| [12] | https://www.researchgate.net/publication/363761699_Acoustic_detectability_of_whales_amidst_underwater_noise_off_the_west_coast_of_South_Africa |
| [13] | https://peerj.com/preprints/955.pdf |
| [14] | https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge |
| [15] | https://www.int-res.com/abstracts/meps/v395/p5-20/ |
| [16] | https://pubs.aip.org/asa/jasa/article/149/6/4516/1059383/An-empirical-model-for-wind-generated-ocean-noise |
| [17] | https://arxiv.org/pdf/2211.01065 |
| [18] | https://link.springer.com/chapter/10.1007/978-3-031-77022-7_2 |
| [19] | https://zindi.world/competitions/french-embassy-underwater-vessel-noise-challenge/data |
| [20] | https://adeon.unh.edu/sites/default/files/user-uploads/ADEON%20Soundscape%20Specification%20Deliverable%20v1.0%20FINAL%20Submission.pdf |
| [21] | https://eprintspublications.npl.co.uk/9633/1/eid9633.pdf |
| [22] | https://www.nature.com/articles/s41597-025-04584-x.pdf |
| [23] | https://espis.boem.gov/final%20reports/BOEM_2020-011.pdf |
| [24] | https://zenodo.org/records/23037895 |
| [25] | https://zenodo.org/records/23773305 |
| [26] | https://zenodo.org/records/22274550 |
| [27] | https://www.nature.com/articles/s41597-025-04584-x |
| [28] | https://europepmc.org/api/getPdf?pmcid=PMC11836452 |
| [29] | https://pmc.ncbi.nlm.nih.gov/articles/PMC11836452/ |
| [30] | https://data.oceannetworks.ca/DatasetLandingPage?doidataset=10.34943%2Fb521061b-43e8-49d7-8831-e34d4612521d |
| [31] | https://www.researchgate.net/publication/389100988_A_Database_of_Underwater_Radiated_Noise_from_Small_Vessels_in_the_Coastal_Area |
| [32] | https://www.oceannetworks.ca/data/data-policy/ |
| [33] | https://www.scidb.cn/en/detail?dataSetId=f5608af8b4074b7f90201b111187a3a6 |
| [34] | https://borealisdata.ca/dataset.xhtml?persistentId=doi%3A10.5683%2FSP3%2FDK80XW |
| [35] | https://data.oceannetworks.ca/DatasetLandingPage?doidataset=10.34943%2F7ae9c91a-edd9-441a-8490-3981c423b542 |
| [36] | https://casrai.org/guides/ocean-networks-canada |
| [37] | https://zindi.world/discussions |
| [38] | https://doi.org/10.3390/jmse10060746 |
| [39] | https://repository.up.ac.za/server/api/core/bitstreams/cd9e9cfe-4514-41cd-96d6-b42a411fe829/content |
| [40] | https://repository.up.ac.za/server/api/core/bitstreams/4e1e47e1-52ee-4a9a-b56e-921eeada8064/content |
| [41] | https://www.citizen.co.za/zululand-observer/news-headlines/local-news/2026/08/12/underwater-richards-bay-dolphin-research-is-back-in-tune/ |
| [42] | https://atomgrants.com/grant/zindi-underwater-vessel-noise-challenge-french-embassy-south-africa |
| [43] | https://github.com/krishnabatabyal/risk-terminal-data/releases/tag/ship-density-2021 |
| [44] | https://data.opendata.am/dataset/dcwb0037580 |
| [45] | https://www.eca.europa.eu/ECAPublications/SR-2026-25/SR-2026-25_EN.pdf |
| [46] | https://globalfishingwatch.org/detailed-apparent-fishing-activity/ |
| [47] | https://zenodo.org/records/14982712 |
| [48] | https://arxiv.org/pdf/2505.23964 |
| [49] | https://marsci.haifa.ac.il/en/roee-diamant/ |
| [50] | https://ieee-dataport.org/keywords/underwater-acoustic |
| [51] | https://doi.org/10.3390/jmse13081455 |

## 7. Unverified, conflicting or suspicious items

**Competition facts and official pages**

1. **Competition domain.** zindi.world loaded and is the official page: © Zindi 2026, @ZindiAfrica, links to status.zindi.africa; the page reported 6 days left with closing on 13 Dec 2026.[14] No redirect or content mismatch was seen (zindi2026).
2. **VTUAD v1.3.2 as the test source.** This is not stated on the public Info or Data pages. They say only "controlled additions derived from recorded vessel passages", including "smaller craft and larger ships".[19] The user's statement (and participant repos) attribute it to the starter notebook, which sits behind a login and was not read. Status: unverified by me, and treated as the user's context.
3. **Reference conversion.** The Hann 2-s periodogram, 25-band summation and 30-segment linear mean were not verifiable on the public pages (status: notebook not read).
4. **Rule limiting Section 4.** The rules forbid fitting, calibrating or pseudo-labelling on test inputs.[37] This constrains approach 7 (zindi2026).

**VTUAD records**

5. **Newer version.** v1.3.2 is not the latest; v1.3.3 exists (30 Oct 2026) with no data-layer change.[25] Use v1.3.2 to match the organisers' statement.
6. **Creator conflict.** The Zenodo record lists 6 creators, while the preprint citation lists 2 (Yuan & Wang) and v1.2.0.[24][2] I trust the Zenodo record because it is the versioned primary metadata.
7. **Missing citation text.** CITATION.cff and dataset_card.md could not be fetched. The cut rules come from the v1.2.0 preprint as reported by my subagent.
8. **Two different datasets named "VTUAD".** The original IEEE DataPort VTUAD (vtuad_ieee) has 5 classes, about 1-s clips and 2–3/3–4/4–6 km strata. The Zenodo "VTUAD (rebuilt)" has 12 classes and 4 km strata.[25][50][51] Do not mix their facts.
9. **Possible deployment mismatch.** ONC's landing page dates the deployment of ICLISTENAF2523 at Fraser River Delta Lower Slope to 2017-06-24, whereas VTUAD covers May 2016–May 2017 in the "Strait of Georgia". The device may have had an earlier deployment there; this is unresolved.[2]

**Licences and access**

10. **ONC licence conflict.** The UK Acoustics Network lists ONC as CC-BY-ND, while ONC's own policy says CC BY 4.0 for ONC-owned data. I trust ONC, the primary source. The account requirement comes from a secondary page (CASRAI).
11. **HearMyShip.** The ScienceDB record (10.57760/sciencedb.13099) could not be opened (scidb.cn was blocked; searches failed), so its version and data licence are not found. The tool also rejected hearmyship.fer.hr. The CC BY-NC-ND 4.0 tag belongs to the article metadata and may not apply to the data. The 48 kHz figure comes from the paper and is written there as "48 kbps".[22]
12. **Global Fishing Watch.** Bulk download and the API need registration, which conflicts with the no-login rule. CC BY-NC is also non-commercial.

**Conflicting or secondary values**

13. **Algoa Bay numbers conflict.** The SSRN preprint gives ">105 dB re 1 µPa @1 m" and "+4 to 5 dB", while the published article gives "ca 140 dB re 1 µPa" and "+2 dB". I trust the peer-reviewed version.
14. **Hermannsen figures, now confirmed.** The +55/47/51 dB figures appear in the primary paper (Hermannsen et al. 2019, Sci. Rep. 9:15477): "elevations in ambient noise in third-octave bands at 0.125, 2 and 16 kHz of up to 55, 47 and 51 dB, respectively". The Richards Bay item is a news report.
15. **Wind-noise mapping.** I did not confirm how Hildebrand et al.'s wind-dependence parameter n maps to dB per wind-speed decade; check the equation before converting it to a dB range.
16. **References from memory.** Bibliographic details for wenz1962, merchant2013, the textbooks and all modelling and statistics references (refs 43–60) are from memory and were not fetched this session. Several author lists are marked "Authors not verified".

**Sources excluded and integrity checks**

17. **Excluded participant material.** Several participant GitHub repos appeared in results. Some contained leaderboard scores, "recalibrate --mean" constants and comments on test-set properties. None was used, under the competition rules and the user's scope.
18. **Prompt injection.** No instruction-like text addressed to AI systems was found in any fetched page.
