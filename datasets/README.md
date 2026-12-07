# Where the data comes from, and its licence

TGX uses open, public, de-identified data only. No data in this repository or in its results was collected
for TGX, and none of it can be traced to a person by TGX: every report holds totals and rates, and a number for
a group of fewer than 10 patients is hidden.

## Downloaded on first run

| Folder | Source | Licence | Size |
| --- | --- | --- | --- |
| `diabetes130/` | Diabetes 130-US Hospitals 1999-2008 (Strack et al., BioMed Research International 2014, doi:10.1155/2014/781670), UCI dataset 296, https://archive.ics.uci.edu/dataset/296. Real hospital encounters, de-identified before release | CC BY 4.0: free to share and adapt with credit to the source and the paper | 101,766 x 50 |

`diabetes130/fetch.py` downloads it from UCI (`prepare.py` runs it on first use) and refuses a file whose SHA-256 fingerprint (a short code
that changes if one byte of the file changes) differs from the recorded one. See `diabetes130/README.md`.

## Downloaded on demand, never committed

`open_sets.py` downloads each of these from its official page into `datasets/_cache/` (ignored by git), checks
its fingerprint and builds the analysis table: `python datasets/open_sets.py --list`, `--all`.
"Development" sets were used while TGX was built. "Hold-out" sets were kept aside for the final check.

| Name | Data | Licence | Source | Paper | Use |
| --- | --- | --- | --- | --- | --- |
| `ist` | International Stroke Trial (19,435 patients, 36 countries, 1991 to 1996) | ODC-By 1.0 | https://datashare.ed.ac.uk/handle/10283/124 | Sandercock et al., Trials 2011, doi:10.1186/1745-6215-12-101 | development |
| `crash2` | CRASH-2 trauma trial (20,207 patients, 40 countries, 2005 to 2010) | Free use ("permission is granted to anyone wishing to use the data sets", hbiostat.org/data) | https://hbiostat.org/data/repo/crash2.html | CRASH-2 Collaborators, Lancet 2010, doi:10.1016/S0140-6736(10)60835-5 | development |
| `rhc` | Right heart catheterization in intensive care (5,735 patients, SUPPORT, 1989 to 1994) | Free use ("permission is granted to anyone wishing to use the data sets", hbiostat.org/data) | https://hbiostat.org/data/repo/rhc.html | Connors et al., JAMA 1996;276:889-897 | development |
| `support2` | SUPPORT2, seriously ill hospital patients (9,105 patients) | Free use ("permission is granted to anyone wishing to use the data sets", hbiostat.org/data) | https://hbiostat.org/data/ | Knaus et al., Ann Intern Med 1995 | hold-out |
| `ed_electrolytes` | Emergency department visits with electrolytes, Norway (62,991 visits of 31,966 patients) | CC0 1.0 | https://zenodo.org/records/4960856 | Tazmini et al., PLoS ONE 2019, doi:10.1371/journal.pone.0215673 | development |
| `lucerne_readmission` | Unplanned readmission, Lucerne Cantonal Hospital (23,116 stays, 2018 to 2019) | CC0 1.0 | https://zenodo.org/records/5730503 | Hwang et al., PLoS ONE 2021, doi:10.1371/journal.pone.0258338 | hold-out |
| `maternity_ke_ug` | Maternity registers, 23 facilities in Kenya and Uganda (2016 to 2018) | CC0 1.0 | https://zenodo.org/records/3998098 | Waiswa et al., PLoS ONE 2020, doi:10.1371/journal.pone.0233845 | development |
| `cares_surgery` | Surgical risk cohort, Singapore General Hospital (about 90,000 operations, 2012 to 2016) | CC0 1.0 | https://zenodo.org/records/5014974 | Chan et al., BMJ Open 2018, doi:10.1136/bmjopen-2017-019427 | development |
| `china_diabetes` | Health-check cohort, China (211,833 adults, 2010 to 2016) | CC0 1.0 | https://zenodo.org/records/4997196 | Chen et al., BMJ Open 2018, doi:10.1136/bmjopen-2018-021768 | hold-out |
| `danish_acute` | Acute admissions, Nordsjaelland Hospital, Denmark (6,249 admissions, 2010) | CC0 1.0 | https://zenodo.org/records/4995034 | Kristensen et al., Scand J Trauma Resusc Emerg Med 2017, doi:10.1186/s13049-017-0458-x | development |
| `mi_complications` | Heart attack complications, Krasnoyarsk (1,700 patients, 1992 to 1995) | CC BY 4.0 | https://archive.ics.uci.edu/dataset/579 | Golovenkin et al., GigaScience 2020, doi:10.1093/gigascience/giaa128 | development |
| `icu2012` | Intensive care stays, PhysioNet Challenge 2012 (8,000 stays) | ODC-By 1.0 | https://physionet.org/content/challenge-2012/1.0.0/ | Silva et al., Computing in Cardiology 2012 | hold-out |
| `aarau_frailty` | Hospital Frailty Risk Score cohort, Aarau, Switzerland (4,957 inpatients aged 75 and over) | CC0 1.0 | https://zenodo.org/records/4985109 | BMJ Open, doi:10.1136/bmjopen-2018-026923 (authors and year not checked) | hold-out |
| `nhanes_glyco` | NHANES 2009 to 2010, glycohaemoglobin extract (6,795 respondents) | Free use ("permission is granted to anyone wishing to use the data sets", hbiostat.org/data) | https://hbiostat.org/data/repo/nhgh.html | no paper (public survey extract) | hold-out |
| `istanbul_ed` | Orthopaedic consultations in an emergency department, Istanbul (27,199 encounters, 2023 to 2024) | CC BY 4.0 | https://zenodo.org/records/20828993 | no paper linked on the record | hold-out |
| `tracheostomy` | Intensive care patients, 21 units in France and Belgium (1,614 patients) | CC0 1.0 | https://zenodo.org/records/4989226 | Cinotti et al., PLoS ONE 2019, doi:10.1371/journal.pone.0220399 | hold-out |

Licence terms checked on each source page when the set was added (17 to 19 Nov 2026). CC0 places the data in
the public domain. CC BY 4.0 and ODC-By 1.0 allow any use with credit to the source. The Vanderbilt
Biostatistics data sets (hbiostat.org/data) are offered with permission for anyone to use them. Anyone who
publishes results made from a set should cite its source and its paper.

## Made-up data

The tables in `tests/hidden_kit/` are made up by code from fixed seeds, for testing only. They never appear in
the app, a demo or a brief, and are never presented as real results. A paper may report how TGX scores on them,
clearly labelled as made-up.
