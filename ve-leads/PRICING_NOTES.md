# Pricing notes

For discussion with Kyle, and later as background for sales. **Prices are proposals, not
decisions.** Competitor figures were collected on 2026-12-10 from public pages and
third-party guides. Many vendors don't publish prices, so treat these as rough and
re-check before quoting them to a customer.

## How comparable tools charge

| Tool | What it sells | How it charges | Published price |
|---|---|---|---|
| ConstructConnect | Bid and project leads | Per market (metro area) per user, monthly or yearly | Starter about **$129/mo per market**; Professional from **$199/mo per market**, yearly contract ([guide](https://bidfinds.com/blog/constructconnect-pricing-guide-2025), [vendor](https://www.constructconnect.com/pricing)) |
| Dodge Construction Network | Project leads, big coverage | Quote only, by area, users and modules | Not published; one guide estimates about **$300 per user/mo** ([guide](https://www.velocitybids.ai/insights/dodge-construction-network-alternatives)) |
| Construction Monitor | Building-permit leads | Per county (jurisdiction) and permit type; one county monthly online, more through sales | Not published ([vendor](https://shop.constructionmonitor.com/)) |
| BuildZoom | Permit data (enterprise) | Contracts | Not published; said to be **$500–$2,000+/mo**, yearly ([guide](https://scoutdata.com/guides/buildzoom-alternatives)) |
| Shovels | Raw permit data / API | By number of records | Reported **$599/mo for 25,000 records** ([guide](https://scoutdata.com/guides/shovels-pricing)) |
| BidNet Direct | Public bids | Per state, yearly | State coverage from about **$599/yr** ([guide](https://planyard.com/blog/construction-bidding-sites)) |
| Pay-per-lead scrapers | Permit lead feeds | Per lead | e.g. about $50 per 1,000 leads ([example](https://apify.com/marielise.dev/us-construction-permit-intelligence/pricing)) |

Most of the guides above are written by competitors of these vendors, so the numbers
conflict in places.

**Takeaways**
- Selling **a monthly subscription by area** (market, county or state) is the norm for
  construction leads. Per-lead credits are common for contact-data tools, and we have no
  contact data.
- A state is bigger than one "market", but our data is narrower: only FAA filings for tall
  structures (cranes, towers, tall buildings). That is roughly 100 a month in the busiest
  state, so our prices should sit near a single-market subscription, not above it.
- **Our pitch against them:** advance notice of tall projects, often before they appear in bid
  databases, on a map, at a lower price than a single ConstructConnect market.

## Our proposal (placeholders in the prototype)

| Plan | State slots | Price | Users included |
|---|---|---|---|
| Starter | 5 | $149/mo | 1 |
| Regional | 25 | $399/mo | 3 |
| National | all states | $799/mo | 10 |

- Extra user: $29/mo. Paying yearly: 2 months free.
- No free tier (decided 2026-12-10).
- **Price changes:** new customers pay the new price at once; existing customers keep their
  price until renewal (decided 2026-12-10).

### Slots: busier states cost more

A **slot** is one unit of a plan's state allowance. Each state uses 1, 2 or 3 slots,
based on how many projects it had in the **last 3 months**:

| Projects in the last 3 months | Slots |
|---|---|
| 0–30 | 1 |
| 31–60 | 2 |
| 61 and above | 3 |

VE admins can change these limits and override any single state on the admin page.

**What this rule does with today's data** (estimated from 27 days of sample data):
26 states use 1 slot, 10 use 2, and 15 use 3. So a Starter plan (5 slots) fits, for
example, one busy state plus one mid-size state, or five quiet ones.
**For discussion:** is that too tight? Raising the limits (say 0–90 = 1, 91–270 = 2,
above = 3) would leave only the 7 busiest states at 3 slots.

### When volumes change (for later)

Volumes move over time, so a state's slot count will change. Suggested rules:
1. **Recalculate every quarter**, not daily, so prices don't jump around.
2. **Use a buffer zone:** a state only moves up or down a tier if it stays past the limit
   for two quarters in a row.
3. **Existing customers keep the slot count they bought at** until renewal. The prototype
   already stores this with each subscription.
4. **Tell customers 30 days before renewal** if one of their states changes tier, and
   suggest a plan that fits.

## Backend tables to build later

So that pricing can change without breaking existing customers:
- `plans`: plan definitions, **versioned** (a price change creates a new version instead of
  editing the old one).
- `slot_rules`: tier limits, versioned, with the date they took effect.
- `state_volumes`: projects per state per quarter, plus the slot count given out.
- `companies`, `company_domains`, `users` (with role: company admin or member).
- `subscriptions`: company, plan version, billing period, states, **slot count per state at
  purchase**, extra seats, status, renewal date, Stripe IDs.
- `admins`: VE staff with admin access. Owners: pavan.iiml@gmail.com, kpgreen3@gmail.com.
- `audit_log`: every admin change (who, what, when).
