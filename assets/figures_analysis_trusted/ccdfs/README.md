# IRPF CCDF figures

This directory contains complementary cumulative distribution figures for the strict liquid-income-compatible subset. Coordinates use the natural logarithm of the lower bracket threshold in 2024 U.S. dollars and the natural logarithm of the complementary cumulative frequency share.

Zero lower bounds remain zero in the numerical table and receive a documented small positive plotting value. Point data and the generation manifest are stored in `assets/tables_analysis_trusted/ccdfs/`.

```bash
python src/build_irpf_ccdfs.py
```
