# IRPF Inequality Indices

This module reports inequality measures derived from the IRPF Lorenz curves.

## Files

- `irpf_inequality_indices_series.pdf`: five-panel time-series figure and a separate methodological-endnotes page.
- `irpf_inequality_indices_series.svg`: scalable version of the five-panel figure.
- `irpf_inequality_indices_all_available_income_concepts.pdf`: five-panel extended-coverage figure and methodological endnotes.
- `irpf_inequality_indices_all_available_income_concepts_one_page.pdf`: one-page comparison figure with enlarged typography and the series key only.
- `irpf_inequality_indices_all_available_income_concepts.svg`: scalable version of the extended-coverage figure.

The numerical index series are stored in `assets/tables_analysis_trusted/inequality/`.

## Definitions

Let `p` denote the cumulative population share and `L(p)` the corresponding cumulative income share.

- **Gini coefficient:** `G = 1 - 2B`, where `B` is the area below the Lorenz curve.
- **Zanardi index:** a signed measure of Lorenz-curve asymmetry. The discriminant point `(p_d, q_d)` satisfies `p_d + q_d = 1`. Under the Gini transformation `x = p + L(p)` and `y = p - L(p)`, let `A_0p` and `A_0r` be the poor- and rich-side areas net of their inner triangles. With `K_D = p_d q_d / 2`, `G_p = A_0p / K_D`, `G_r = A_0r / K_D`, and `Z = 2 K_D (G_r - G_p) / G`.
- **Kolkata index:** the value `k` satisfying `L(k) = 1 - k`. The normalized version reported in the CSV is `K = 2k - 1`.
- **Pietra index:** `P = max_p[p - L(p)]`.
- **Area B:** `B = integral_0^1 L(p) dp = (1 - G) / 2`.

The notation is fixed throughout this repository: `A` is the area between the equality line and the Lorenz curve, while `B` is the area below the Lorenz curve. Therefore, `A + B = 0.5`.

## Estimation

The primary estimates connect the cumulative points published in each source table with straight segments. This grouped piecewise-linear estimator remains as close as possible to the source tables and is used in the figures.

The CSV files also contain sensitivity estimates derived from the shape-preserving PCHIP-style interpolation used in the Lorenz-curve module. Neither estimator reconstructs inequality within a published income bracket.

The comparable series uses only the strict net-income subset. The all-available series changes among net, gross, taxable, and total-income concepts and should be interpreted as a coverage series, not as a single homogeneous historical trend.

## References

- Clementi, F., Gallegati, M., Gianmoena, L., Landini, S., and Stiglitz, J. E. (2019). *Mis-measurement of inequality: a critical reflection and new insights*. Journal of Economic Interaction and Coordination. https://doi.org/10.1007/s11403-019-00257-2
- Banerjee, S., Chakrabarti, B. K., Mitra, M., and Mutuswami, S. (2020). *Inequality Measures: The Kolkata Index in Comparison With Other Measures*. Frontiers in Physics, 8, 562182. https://doi.org/10.3389/fphy.2020.562182
- Ribeiro, M. B. (2020). *Income Distribution Dynamics of Economic Systems*. Cambridge University Press.
