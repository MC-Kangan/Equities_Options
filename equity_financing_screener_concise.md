# Equity Financing Screener — Calculation Specification

## 1. Purpose and conventions

Reconcile physical stock financing against market-based expectations, infer realized borrow, and screen for physical-to-synthetic replacement opportunities. These are internal analytical definitions, not standardized market metrics.

- `N = Quantity × Price × FX`: signed full stock market value in reporting currency (long positive, short negative; FX converts local to reporting currency).
- `h = 10%` long / `5%` short; interest weighting `w = 90%` long / `105%` short.
- `r_o`: OBFR; `r_l`: local interest benchmark; `r_s`: synthetic pricing benchmark for relevant tenor; `b_m`: option market/mark borrow; `d`: accrual days; `k = d/360`.
- All rates are annualized decimals; multiply by 10,000 for bps. P&L is signed: positive income, negative expense. Cost rates use absolute notional. Borrow inversions use signed notional. Return N/A for zero exposure.
- `A`: Actual Combined Financing P&L (controller Net Financing, already including Net Interest); `C`: Actual Capital Charge P&L. Actual Total Financing P&L `T_a = A + C`.

## 2. Expected financing

| Component | Formula | Long / short economics |
|---|---|---|
| Expected Net Financing P&L (`NF`) | `-N × h × (r_o - 0.005 - b_m) × k` | Funding debit / credit if adjusted rate is positive; positive borrow improves long carry and worsens short carry |
| Expected Net Interest P&L (`NI`) | `-N × w × r_l × k` | Interest debit / credit if benchmark is positive |
| Expected Capital Charge P&L (`CC`) | `-abs(N) × h × (0.065 - r_o) × k` | Cost for both directions if OBFR < 6.5% |

`T_e = NF + NI + CC` (Expected Total Financing P&L).

Use Market Borrow for the expected funding scenario; zero borrow is only an optional diagnostic baseline. The expected result is conditional on this borrow assumption, not a prediction of a verified physical stock-loan rate. Do not add Net Interest again to controller actuals.

## 3. Method 1 — Funding benefit / excess cost

```text
Actual Funding Cost Rate   = -T_a / (abs(N) × k)
Expected Funding Cost Rate = -T_e / (abs(N) × k)
Total Benefit              = T_a - T_e
Funding Benefit Rate       = Total Benefit / (abs(N) × k)
Excess Funding Rate        = -Funding Benefit Rate
```

Total Benefit is in reporting currency; rates are annualized. Positive benefit means actual financing is better than expected, for either stock direction. Positive excess means actual costs are higher. Display only Funding Benefit Rate as the primary rate to avoid duplicate opposite-sign columns. This method reconciles physical costs, not synthetic savings.

## 4. Method 2 — Implied Realized Borrow

Assume actual Net Interest equals expected `NI` and that the residual is explained by the internal borrow adjustment.

```text
Implied Net Financing P&L = A - NI
Implied Realized Borrow   = r_o - 0.005 + (A - NI) / (N × h × k)
Realized Borrow Benefit Rate = sign(N) × h × (Implied Realized Borrow - b_m)
```

The last metric is the full-notional equivalent benefit versus the market-based physical expectation, positive when physical borrow is favorable. Capital is excluded. The raw borrow parameter is haircut-scaled in the internal model; it is not necessarily an observed stock-loan rate or directly comparable to full-notional synthetic borrow.

Diagnostic identity: `Funding Benefit Rate = Realized Borrow Benefit Rate + (C - CC)/(abs(N) × k)` under the specified formulas. A 1 bp full-notional unexplained financing discrepancy produces 10 bp (long) or 20 bp (short) of implied borrow error in magnitude.

## 5. Method 3 — All-in Effective Borrow

Use the simplified synthetic carry convention `r_s - b_m`, with dividends and cash flows on a matched basis. Assume controller charges are attributable to the stock being replaced.

```text
All-in Effective Borrow = r_s + T_a / (N × k)
Gross Synthetic Advantage Rate = sign(N) × (b_m - All-in Effective Borrow)
```

Positive advantage indicates potential synthetic savings for either direction. Equivalently, compare actual physical cost rate with `sign(N) × (r_s - b_m)`. This is an indicative gross comparison only; incorporate executable side/tenor quotes, residual synthetic capital, margin/premium funding, dividend and execution/roll costs before trading.

## 6. Naming and display

| Display name | Unit | Meaning of positive |
|---|---|---|
| Actual / Expected Total Financing P&L | Currency | Income |
| Total Benefit | Currency | Better than expected |
| Actual / Expected Funding Cost Rate | Annualized bps | Cost |
| Funding Benefit Rate | Annualized bps | Better than expected |
| Market Borrow (Pricing Mark) | Annualized bps | Positive borrow convention |
| Implied Realized Borrow | Annualized bps | Internal borrow parameter, not a benefit sign |
| Realized Borrow Benefit Rate | Annualized bps | Physical borrow better than expected |
| All-in Effective Borrow | Annualized bps | Borrow-equivalent physical carry, not a benefit sign |
| Gross Synthetic Advantage Rate | Annualized bps | Synthetic potentially preferable |

Keep actual/expected NF, NI and CC breakdowns as diagnostic fields; retain original controller field names for lineage.

## 7. Internal validation required

- **Short cash funding:** The supplied NF rule credits 5% on short stock while NI credits interest on 105%. A conventional cash-collateral short requires funding the additional 5%; verify whether the NF credit is intentional FTP or a sign error. Do not change the supplied formula without confirmation. The short NI formula is interpreted using absolute notional for positive income at positive rates.
- **Borrow basis:** Confirm that the option market borrow input is intended for the haircut-scaled NF formula. A 100 bp borrow move changes full-notional physical cost by only 10 bp long / 5 bp short. Check for other borrow fees, rebate spreads or ledger entries.
- **Capital:** Confirm `7% - OBFR - 0.5%` (not `7% - (OBFR - 0.5%)`), and whether the charge is floored at zero. Under the supplied formula, long NF plus CC cancels OBFR; short NF plus CC retains two OBFR terms. Verify this asymmetry is intentional.
- **Data:** Align settlement/snapshot dates, accrual days, benchmark, currency, and aggregation level. Use daily exposure-weighted aggregation for changing positions; split long and short periods. Confirm charges are incremental/avoidable when physical stock is unwound.
- **Synthetic:** Confirm borrow sign, benchmark and tenor; distinguish pricing marks from executable quotes. Effective Borrow is not a complete trade recommendation.

All formulas reproduce the supplied internal rules subject to the explicit short-interest sign interpretation. Internal accounting and FTP treatment remain unverified.
