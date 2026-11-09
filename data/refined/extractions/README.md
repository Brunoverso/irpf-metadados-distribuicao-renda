# Extracted Source Tables

This folder stores sanitized copies of the extracted `irpf_*.csv` source tables used to build the combined data package.

The files preserve the source-specific columns produced during transcription, validation, and harmonization. They are not a single analytical schema. Use the combined files in `../../trusted/` for ordinary analysis, and return to these files when auditing a specific publication or extraction decision.

`irpf_aeb1946_1943_four_states_brackets.csv` and `irpf_aeb1946_1943_four_states_totals.csv` transcribe the 1944 tax-return table (calendar year 1943) for Sao Paulo, the Federal District, Rio Grande do Sul, and Minas Gerais. They contain 52 published state-bracket observations and four published state totals and remain separate from the derived national estimate.

Regenerate this folder from the local research workspace with:

```powershell
python src/build_data_package.py
```
