# Auxiliary series

This directory stores external macroeconomic inputs used to convert source monetary values into nominal U.S. dollars and 2025 U.S. dollars.

- `bcb_sgs_3694_usd_exchange_annual.csv`: Banco Central do Brasil annual period-average U.S. dollar selling rate.
- `bcb_sgs_3692_usd_exchange_end_period_annual.csv`: annual end-of-period rate retained as a documented fallback.
- `bcb_sgs_3690_usd_exchange_mil_reis_end_period_annual.csv`: historical mil-reis-per-dollar series through 1941.
- `fred_cpiaucsl_monthly.csv`: seasonally adjusted U.S. Consumer Price Index.
- `fred_cpiaucns_monthly.csv`: non-seasonally adjusted U.S. Consumer Price Index with earlier coverage.

Refresh the persisted inputs and rebuild their factors with:

```bash
python src/build_adjusted_usd_tables.py --refresh-macro
```

These files are auxiliary inputs, not IRPF observations.
