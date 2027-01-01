# Satellite Index Pricing & Calculation Methodology

## 1. Price Verification Standards

Every pricing entry in `data/starlink-pricing-snapshots.json` records:

1. **Exact verification date (`checked_date`):** ISO `YYYY-MM-DD` date the quote was checked on the official provider page or regulatory disclosure.
2. **Source classification (`source_type`):**
   - `checkout_sample`: Localized provider public checkout quote before a service address is entered. Shipping may vary; quote currency and selected hardware/plan are recorded separately. Not guaranteed address-specific.
   - `marketing_page`: Public plan/hardware quote on regional `starlink.com/<cc>/` pages.
   - `broadband_facts_label`: Official FCC Broadband Facts label on `starlink.com/us/*/order`. When a marketing page and Broadband Facts label disagree, both rows are preserved side by side rather than silently averaged.
   - `support_article` / `promotion_terms`: Official support documentation and time-boxed promo terms (`effective_from` / `effective_to`, marked `expired` once ended).
3. **Tax & shipping transparency (`tax_included`, `shipping_price`):**
   - Tax-inclusive or tax-exclusive status is recorded only when established for the price observation. Newly checked public checkout due-today tax wording does not establish recurring tax treatment; the full-year tax flag remains null.
   - Unknown fees or taxes remain null; an observed zero delivery charge is distinct from unknown delivery. Additional mandatory monthly fee is separate from the base recurring plan quote. In the Bahamas BSD18/month was observed on entry Roam, not verified for Unlimited.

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


## 4. Global inventory and evidence boundaries

- Provider map statuses are recorded verbatim from the official public map endpoint, with admin0 codes and opaque admin1 region IDs. Map coverage, checkout orderability and referral eligibility are distinct.
- A public checkout result is classified as priced, no quote, unavailable or HTTP 404. The source URL and checked date are recorded for attempted markets; untested future/unsupported markets are not marked as checked.
- Published checkout rows are separately observed kit/plan choices and are not an address-specific final quote. A single plan's mandatory fee is not inferred for another plan. Promotional prices without stated expiry do not receive invented expiry dates.
- The four separate US-territory Unlimited Broadband Facts label records (AS, GU, PR, VI) preserve monthly labels alongside conflicting checkout prices; hardware/delivery were not established from those label observations.
- Public checkout restrictions observed in this run included temporary Korean-issued payment-card requirement (KR), local +880 phone requirement (BD), and terrestrial in-motion not available (JO). These conditions may change; consult the provider.
- Currency-only cross-check: SatNetFacts Starlink Price Index (CC BY 4.0), checked 2027-01-01, as described in the README. Prices and amounts are from our independently inspected official provider checkout sources.
- Never infer prices of another country or parent territory in place of a missing local quote. Do not silently replace historical observations; append new dated observations and preserve confirmed expiration/supersession.
