# Return assumptions

The inputs in `backend/data/universe.json` use J.P. Morgan Asset Management's **2026 Long-Term Capital Market Assumptions**, 30th edition, released October 20, 2025 (estimates September 30, 2025). They are nominal USD compound annual returns over 10–15 years. This intentionally freezes the previously selected 2026 edition; it is not a claim that these are the latest forecasts.

Sources: [USD matrix, report pp. 82–83](https://am.jpmorgan.com/content/dam/jpm-am-aem/americas/us/en/institutional/insights/portfolio-insights/ltcma-full-report.pdf?countryCode=us&languageCode=en&roleCode=institutional#page=82), [gold discussion, p. 60](https://am.jpmorgan.com/content/dam/jpm-am-aem/americas/us/en/institutional/insights/portfolio-insights/ltcma-full-report.pdf?countryCode=us&languageCode=en&roleCode=institutional#page=60), and [edition release](https://am.jpmorgan.com/us/en/asset-management/adv/about-us/media/press-releases/jp-morgan-releases-2026-long-term-capital-market-assumptions/). Checked December 3, 2026.

| ETF | Source asset class | Compound %/yr | Mapping limitation |
|---|---|---:|---|
| SPY | US large cap | 6.7 | Broad asset class, not an ETF forecast |
| XLK | US large cap | 6.7 | Broad-market proxy; no sector return premium assumed |
| IWM | US small cap | 6.9 | Index composition can differ |
| XLV | US large cap | 6.7 | Broad-market proxy; no health-care premium assumed |
| VEA | EAFE equity | 7.5 | Geographic and size coverage differs |
| VWO | Emerging markets equity | 7.8 | Country/index definitions differ |
| VNQ | US REITs | 8.8 | Listed property proxy; not private core real estate |
| GLD | Gold | 5.5 | Metal assumption excludes ETF fees/tracking effects |
| AGG | US aggregate bonds | 4.8 | Duration and composition can differ |
| TLT | US long Treasuries | 4.9 | Duration can differ |
| SHY | US short duration government/credit | 4.0 | Includes credit exposure absent from SHY |

These mappings are team modelling choices, not endorsements or forecasts for the ETFs. Fees, taxes and tracking differences are not separately deducted. Sector proxies and the SHY credit mismatch should be disclosed when interpreting results.

`return_type` is `geometric`. The agreed engine approximates arithmetic means by adding half the ETF's annual historical variance in each window, then blends with daily arithmetic historical means. Consequently its arithmetic inputs can differ from the source's own arithmetic column. It uses historical covariance, not the source correlation matrix. A 10–15-year assumption used in a three-year objective is also a horizon mismatch.

Historical validation uses history-only expected returns. These assumptions must never be used to reconstruct decisions before publication. The price snapshot is unchanged. Regenerated API samples and `evidence/demo_findings.json` contain the new demo values.
