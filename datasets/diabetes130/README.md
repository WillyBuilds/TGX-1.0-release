# Diabetes 130-US Hospitals, 1999-2008 (open, real, de-identified)

| | |
|---|---|
| Source | UCI Machine Learning Repository, dataset 296: https://archive.ics.uci.edu/dataset/296 |
| Licence | Creative Commons Attribution 4.0 (CC BY 4.0), checked on the UCI page 17 Nov 2026 |
| Size | 101,766 hospital encounters x 50 columns (`diabetic_data.csv`), plus `IDS_mapping.csv` (code meanings) |
| Origin | Extract of the Cerner Health Facts database, 130 US hospitals, de-identified under HIPAA |
| Cite | Strack B, DeShazo JP, Gennings C, et al. Impact of HbA1c measurement on hospital readmission rates: analysis of 70,000 clinical database patient records. BioMed Research International 2014;2014:781670. https://doi.org/10.1155/2014/781670 |

How the files got here: `python datasets/diabetes130/fetch.py` downloads the official zip from UCI and
checks the shape. `prepare.py` calls it for you the first time. The raw file is not stored in this repository.
`CHECKSUMS.txt` records the sha256 of each file so anyone can confirm they have the same data.

CC BY 4.0 lets us share and adapt the data with credit. Any report, brief or paper that uses it must
name the source and the Strack 2014 paper.

Columns worth knowing: `readmitted` (`<30`, `>30`, `NO`) is the outcome; `encounter_id` and
`patient_nbr` are IDs and must stay out of the tests; `weight` is about 97% missing.
