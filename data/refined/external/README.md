# External comparison series

`pnad_household_gini_1976_2024.csv` reproduces the annual validation table reported by Queiroz-Santos et al. in *Household Income Microdata for Brazil, 1976-2025*. It contains the authors' record-weighted household per-capita income Gini series and the IPEA and World Bank reference values used in their comparison. The source dataset is archived at [Zenodo](https://doi.org/10.5281/zenodo.22836608), version 1.0.0. The external references are the IPEA series *Coeficiente de Gini da renda domiciliar per capita de todas as fontes (PNADS-GINI)* and the World Bank indicator *Gini index - Brazil* (SI.POV.GINI).

The local comparison is deliberately restricted to 1976-2024, the intersection of the external table and the IRPF dataset period. Calendar years without a PNAD survey remain explicit rows with missing values. The 2015-2016 transition from PNAD to PNAD-C and every gap in the IPEA and World Bank columns are preserved.

These values are used only for external descriptive validation. Household per-capita income in a survey population and declared income among covered tax filers are different statistical objects; weighting, income definitions, and data treatment also differ across the external series.
