# Satellite Index Pricing & Calculation Methodology

## 1. Price Verification Standards

Every pricing entry in `data/starlink-pricing-snapshots.json` records:

1. **Exact verification date (`checked_date`):** ISO `YYYY-MM-DD` date the quote was checked on the official provider page or regulatory disclosure.
2. **Source classification (`source_type`):**
   - `marketing_page`: Public plan/hardware quote on regional `starlink.com/<cc>/` pages.
   - `broadband_facts_label`: Official FCC Broadband Facts label on `starlink.com/us/*/order`. When a marketing page and Broadband Facts label disagree, both rows are preserved side by side rather than silently averaged.
   - `support_article` / `promotion_terms`: Official support documentation and time-boxed promo terms (`effective_from` / `effective_to`, marked `expired` once ended).
3. **Tax & shipping transparency (`tax_included`, `shipping_price`):**
   - Markets with tax-inclusive consumer pricing (UK, EU, AU, NZ) are flagged `tax_included: true`.
   - Pre-tax markets (US, Canada) are flagged `tax_included: false` so readers know checkout taxes and regional shipping still apply.

## 2. First-Year Total Cost Formula

Year-1 comparisons on [Satellite Index](https://satelliteindex.com/) always show **full unsubsidized cost before optional promotions or credits**:

```text
Year_1_Gross = Hardware_Price + Shipping_Price + (Active_Months * Monthly_Rate) + (Idle_Months * Standby_Or_Pause_Rate) + Applicable_Tax
```

- **Standby vs. Cancel comparison:** Compares keeping `Standby Mode` during idle months against cancelling an owned kit (`$0/mo` while inactive, subject to regional pause rules and capacity limits).
- **Promo / Rental cliffs:** When a promo or rental rate runs for a fixed number of months (`N < 12`), the remaining `12 - N` months are calculated at the standard post-promo rate.

## 3. Off-Grid DC & Battery Runtime Formula

Portable kit runtime estimates in [Starlink Mini Power Consumption & Battery Guide](https://satelliteindex.com/posts/starlink-mini-power-consumption-battery-guide) follow:

```text
Usable_Wh = Battery_Volts * Amp_Hours * Usable_DoD * Conversion_Efficiency
Runtime_Hours = Usable_Wh / Average_Draw_Watts
```

- Typical LiFePO4 usable depth of discharge (`Usable_DoD`): `0.85` to `0.90`.
- Direct DC-to-DC conversion efficiency: `~0.90`; AC inverter path efficiency: `~0.80` to `0.85`.
