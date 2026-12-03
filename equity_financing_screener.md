# Equity Financing Screener

## 1. Purpose

Measure physical stock financing costs, reconcile actual charges against market-based expectations, and screen for potential physical-to-synthetic replacement opportunities. The three analytical methods answer different questions and should be retained separately.

| Method | Recommended metric | Question answered |
|---|---|---|
| 1 | Excess Funding Rate / Total Benefit | Are actual physical holding costs better or worse than expected? |
| 2 | Realized Borrow (Implied) | What borrow rate is implied by actual financing charges under the internal funding model? |
| 3 | All-in Effective Borrow | What borrow rate is economically equivalent to the all-in physical holding cost? |

## 2. Financing components

| Component | Economic purpose | Long stock | Short stock |
|---|---|---|---|
| Net Financing (NF) | Internal funding of haircut-adjusted stock exposure, including borrow adjustment | Generally pays funding | Generally receives funding |
| Net Interest (NI) | Interest on the financed stock or cash collateral balance | Pays interest | Receives interest |
| Capital Charge (CC) | Internal cost of allocated capital | Pays charge | Pays charge |
| Borrow adjustment | Embedded in NF; not an additional charge | Positive borrow improves carry | Positive borrow reduces carry |

These directions assume positive applicable rates and the borrow convention below; rates can change sign.

**Controller reporting:** the controller's Net Financing includes both NF and NI. Rename this field **Actual Combined Financing P&L** in the analytical layer, retaining the original source field for traceability. Capital Charge is reported separately. Never add Net Interest again to controller actual financing.

## 3. Inputs and conventions

| Symbol | Definition |
|---|---|
| $Q$ | Signed stock quantity |
| $S$ | Stock price in local currency |
| $FX$ | Reporting currency per unit of local currency |
| $N=Q\\times S\\times FX$ | Signed stock market value in reporting currency |
| $h$ | Financing and capital haircut |
| $w$ | Interest notional weighting |
| $r_o$ | OBFR (Overnight Bank Funding Rate) |
| $r_l$ | Local financing benchmark (e.g. €STR) |
| $r_s$ | Benchmark used in synthetic pricing, matched to the relevant tenor |
| $b_m$ | Market Borrow, using the internal positive-borrow convention |
| $A$ | Actual Combined Financing P&L (controller NF, including NI) |
| $C$ | Actual Capital Charge P&L |
| $d$ | Number of accrual days represented by the P&L |
| $D$ | Annualisation basis, 360 |

| Parameter | Long | Short |
|---|---:|---:|
| Signed notional | Positive | Negative |
| Financing/capital haircut $h$ | 10% | 5% |
| Net Interest weighting $w$ | 90% | 105% |
| Capital reference rate | 7% | 7% |
| OBFR deduction | 50 bps | 50 bps |

**Signs and units:** P&L is signed (positive = income, negative = expense). Rates in equations are annualised decimals; multiply by 10,000 to display bps. Funding cost rates use absolute notional so positive rates indicate cost and negative rates indicate income. Borrow inversion uses signed notional. The equations assume a constant exposure and rate over the accrual period; for varying exposures calculate daily amounts and aggregate. Do not calculate rates when the relevant notional is zero.

## 4. Expected financing formulas

### 4.1 Expected Net Financing P&L

$$
NF_{exp}=-Nh(r_o-0.005-b_m)\\frac{d}{360}
$$

Use Market Borrow for Method 1. Zero borrow is only an optional diagnostic baseline, not a more accurate expectation. Market Borrow may be an options pricing mark rather than the actual internal stock loan rate, so this expectation is conditional on that mark.

### 4.2 Expected Net Interest P&L

$$
NI_{exp}=-Nwr_l\\frac{d}{360}
$$

| Direction | Formula using absolute notional |
|---|---|
| Long | $-|N|\\times0.90\\times r_l\\times d/360$ |
| Short | $+|N|\\times1.05\\times r_l\\times d/360$ |

The supplied short interest formula is interpreted as using absolute notional, consistent with receiving interest on short collateral at positive rates. Confirm this against the source implementation if its notional is signed.

### 4.3 Expected Capital Charge P&L

$$
CC_{exp}=-|N|h(0.07-r_o-0.005)\\frac{d}{360}
$$

Equivalently, the capital charge rate is $0.065-r_o$. The same 10%/5% haircuts apply. The supplied rule is used without imposing an unconfirmed zero floor; if OBFR exceeds 6.5%, the formula produces a credit. Confirm whether a floor exists.

### 4.4 Combined and total financing P&L

$$
A_{exp}=NF_{exp}+NI_{exp}
$$

$$
TF_{exp}=A_{exp}+CC_{exp}
$$

$$
TF_{actual}=A+C
$$

Compare $A$ with $A_{exp}$ for financing reconciliation, and $C$ with $CC_{exp}$ for capital reconciliation.

## 5. Method 1 — Funding rate and total benefit

### Actual and expected funding cost rates

$$
r_{actual}=-\\frac{TF_{actual}}{|N|}\\frac{360}{d}
$$

$$
r_{expected}=-\\frac{TF_{exp}}{|N|}\\frac{360}{d}
$$

### Total Benefit (reporting currency)

$$
B=TF_{actual}-TF_{exp}
$$

Positive benefit means actual income is higher or actual cost is lower than expected, regardless of position direction. For example, expected P&L of −$500 and actual P&L of −$400 produce a Total Benefit of +$100. If the inputs are positive cost amounts instead of signed P&L, the equivalent calculation is expected cost minus actual cost.

### Funding Benefit Rate (annualised)

$$
r_{benefit}=\\frac{B}{|N|}\\frac{360}{d}=r_{expected}-r_{actual}
$$

### Excess Funding Rate (annualised)

$$
r_{excess}=r_{actual}-r_{expected}=-r_{benefit}
$$

Excess Funding Cost in reporting currency, if required, is $-B$. **Total Benefit and Funding Benefit Rate have the same sign; Excess Funding Rate has the opposite sign.** Prefer the benefit convention for the main dashboard and retain Excess Funding Rate as a diagnostic or legacy field rather than displaying both as independent signals.

| Result | Total Benefit / Funding Benefit Rate | Excess Funding Rate |
|---|---|---|
| Actual better than expected | Positive | Negative |
| In line | Zero | Zero |
| Actual worse than expected | Negative | Positive |

Optional attribution: Financing Benefit = $A-A_{exp}$; Capital Benefit = $C-CC_{exp}$. Their sum equals Total Benefit.

This is a physical-versus-expected-physical reconciliation, not a direct synthetic trade saving.

## 6. Method 2 — Realized Borrow (Implied)

Assume actual Net Interest equals Expected Net Interest. Isolate the internal Net Financing component:

$$
NF_{realized}=A-NI_{exp}
$$

Rearrange the internal NF equation:

$$
\\boxed{b_{realized}=r_o-0.005+\\frac{(A-NI_{exp})360}{Nhd}}
$$

This is the borrow parameter implied by the controller charges under the haircut-based model. It excludes Capital Charge. It is not an independently observed stock loan execution rate: errors in interest, timing or other unmodelled adjustments will be absorbed into the result.

Recommended display label: **Realized Borrow (Implied)**; internal field: `realized_borrow_implied_bps`.

$$
\\text{Realized Borrow Advantage}=\\operatorname{sign}(N)(b_{realized}-b_m)
$$

A positive result means physical borrow is more favourable than the market-based physical funding assumption. A negative result means it is less favourable. This direction-adjusted measure is not a standalone synthetic signal.

The full-notional funding benefit attributable to borrow is:

$$
h\\operatorname{sign}(N)(b_{realized}-b_m)
$$

Under the model assumptions, this equals the annualised Financing Benefit Rate (excluding capital). A haircut-based borrow spread is not the same as a full-notional funding spread.

## 7. Method 3 — All-in Effective Borrow

Convert actual total physical financing P&L into the borrow-equivalent rate on full signed notional. Under the simplified synthetic carry convention $r_{synthetic}=r_s-b_m$ (dividends handled consistently):

$$
\\boxed{b_{effective}=r_s+\\frac{(A+C)360}{Nd}}
$$

This includes actual NF, NI and Capital Charge. The denominator is full signed notional, not haircut-adjusted notional, because the synthetic borrow convention applies to the full stock exposure. This is a desk-defined economic metric, not an observed securities lending rate.

Recommended label: **All-in Effective Borrow**; field: `all_in_effective_borrow_bps`.

$$
\\text{Gross Synthetic Advantage}=\\operatorname{sign}(N)(b_m-b_{effective})
$$

| Position | Market Borrow > Effective Borrow | Market Borrow < Effective Borrow |
|---|---|---|
| Long | Synthetic favoured on gross carry | Physical favoured on gross carry |
| Short | Physical favoured on gross carry | Synthetic favoured on gross carry |

Positive Gross Synthetic Advantage indicates potential synthetic carry savings for either direction. The gross annualised amount is $|N|\\times\\text{Gross Synthetic Advantage}$ (using decimal rates).

This comparison requires a common benchmark, borrow sign convention, tenor and dividend/cash-flow treatment. An executable synthetic quote is needed to validate the opportunity. Deduct incremental synthetic capital, margin/premium funding, execution and roll costs before determining net savings. For the existing book, use incremental capital savings rather than assuming every allocated charge disappears. American exercise/assignment and hedge expiry mismatch may also matter.

## 8. Naming convention and data dictionary

### Naming principles

- Use **P&L** for signed currency amounts and **Cost Rate** for annualised rates where positive means expense.
- Use **Benefit** or **Advantage** for direction-adjusted metrics where positive always means economically favourable to the stated alternative.
- Specify Actual vs Expected and Combined vs Total. Combined excludes capital; Total includes capital.
- Qualify borrow metrics: Market Borrow is the input mark; Realized Borrow (Implied) is a model residual; All-in Effective Borrow is a full-notional cost equivalent. These are desk-defined labels, not claims of universal market terminology.
- Use `_pnl` for signed reporting-currency P&L, `_bps` for annualised bps and explicit currency metadata. Avoid ambiguous names such as `funding`, `borrow_diff`, or `total_benefits` without a definition.

| Display label | Suggested field | Definition / unit |
|---|---|---|
| Signed Stock Notional | `stock_notional_signed` | Reporting currency |
| Financing Haircut | `financing_haircut` | Decimal, 0.10 / 0.05 |
| Interest Weight | `interest_weight` | Decimal, 0.90 / 1.05 |
| OBFR | `obfr_bps` | Annualised bps |
| Local Benchmark | `local_benchmark_bps` | Annualised bps |
| Synthetic Benchmark | `synthetic_benchmark_bps` | Annualised bps |
| Market Borrow | `market_borrow_bps` | Annualised bps; pricing mark unless executable status confirmed |
| Expected Net Financing P&L | `expected_net_financing_pnl` | NF including borrow, excluding NI |
| Expected Net Interest P&L | `expected_net_interest_pnl` | NI |
| Expected Combined Financing P&L | `expected_combined_financing_pnl` | NF + NI |
| Actual Combined Financing P&L | `actual_combined_financing_pnl` | Controller NF including NI |
| Expected Capital Charge P&L | `expected_capital_charge_pnl` | Signed capital P&L |
| Actual Capital Charge P&L | `actual_capital_charge_pnl` | Signed capital P&L |
| Expected Total Financing P&L | `expected_total_financing_pnl` | Combined financing + CC |
| Actual Total Financing P&L | `actual_total_financing_pnl` | Combined financing + CC |
| Total Benefit | `total_benefit_pnl` | Actual total P&L − expected total P&L |
| Actual Funding Cost Rate | `actual_funding_cost_bps` | Positive = cost |
| Expected Funding Cost Rate | `expected_funding_cost_bps` | Positive = cost |
| Funding Benefit Rate | `funding_benefit_bps` | Expected cost rate − actual cost rate |
| Excess Funding Rate | `excess_funding_bps` | Actual cost rate − expected cost rate; optional legacy/diagnostic |
| Realized Borrow (Implied) | `realized_borrow_implied_bps` | Haircut-based model residual |
| Realized Borrow Advantage | `realized_borrow_advantage_bps` | Positive = physical borrow favourable vs expected |
| All-in Effective Borrow | `all_in_effective_borrow_bps` | Full-notional borrow equivalent |
| Gross Synthetic Advantage | `gross_synthetic_advantage_bps` | Positive = synthetic favoured on gross carry |

### Recommended main dashboard

| Audience | Primary metrics |
|---|---|
| Finance / Controllers | Actual Total Financing P&L, Expected Total Financing P&L, Total Benefit |
| Desk Management | Total Benefit, Funding Benefit Rate, position notional |
| Traders | Market Borrow, Realized Borrow (Implied), All-in Effective Borrow, Gross Synthetic Advantage |

Do not sum annualised rates across underliers. Sum currency benefits; calculate portfolio rates with appropriate exposure-day weighting and separate long/short borrow inversions. Keep the original controller source names in the data lineage layer.

## 9. Validation before production

- Confirm signed/absolute notional conventions in source data, especially short NI.
- Confirm whether capital charges have a floor and whether the 360 basis applies to all benchmark accruals.
- Align position, settlement dates, FX, prices, accrual days and controller adjustments.
- Confirm Market Borrow sign, benchmark, tenor, full-notional synthetic convention, and whether the source is a mark or executable quote.
- Confirm charges are attributable to the same physical stock exposure and aggregation level; separate unrelated financing or capital allocations.
- Treat Total Benefit as reconciliation P&L, not realized trading profit; treat Gross Synthetic Advantage as a screening signal, not executable net profit.

## 10. Summary

Method 1 measures actual versus expected physical financing. Method 2 isolates a model-implied realized borrow. Method 3 converts all actual physical charges into a full-notional borrow equivalent for synthetic comparison. Keep all three until validation demonstrates which metrics are most useful for each stakeholder.
