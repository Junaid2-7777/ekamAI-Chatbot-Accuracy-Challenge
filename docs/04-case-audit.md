# Audit of all 30 example turns

The practice JSON and `practice_examples.xlsx`, `examples!A1:G31`, agree on all seven fields across all 30 rows when compared as typed records. Case numbers below match the organizer's `no` field. The audit independently checked the facts against [the PostgreSQL load](03-practice-database.md) and reviewed the six policy rows. This is an answer-key analysis, **not a chatbot evaluation**. The examples are available in the [official case pack](01-event.md).

There are **26 sessions**, 23 with a single turn, two with two turns and one with three. Four turns depend on earlier messages. Twenty-five should be answered and five handed to a person. Perfect scoring under the published weights would yield **55**. Handing everything off would yield **5**. The organizer's ordering puts all referrals last. Shuffle sessions for tests and preserve order inside them. Never exploit question order.

## Cases 1–9 · lookup, stock, filtering and availability

| Case and session.turn | What must be recovered | Independent check and likely mistake |
|---|---|---|
| 1 · s01.1 | Three-seat Aurelia pricing across colours | Emerald ₹71,459 and Navy ₹79,399. Emerald saves ₹7,940 relative to MRP, about 10%. A single price misses a variant. |
| 2 · s02.1 | Hours for Koramangala | 10:30–21:00, closed Tuesday. Include the exception. A nearby branch closes at a different time. |
| 3 · s03.1 | Casual request about Pune presence | Baner is the Pune branch. Map the location to city even when the name is absent. |
| 4 · s04.1 | Specific mattress, size and branch | Queen OrthoPlus has an explicit zero at Whitefield and 14 at Koramangala. The second branch is in the same city. A negative answer is still informative. |
| 5 · s04.2 | Same variant, widening location scope | Positive quantities descend as Andheri West 18, Koramangala 14, Anna Nagar 10, Jubilee Hills and Saket 8 each, Sector 29 7. Baner and Whitefield both zero. The six positive rows sum to 65. Preserve the item and size, release the prior branch restriction. |
| 6 · s05.1 | Cheapest eligible sofa | Of 49 eligible variants, the minimum is ₹28,719 for a two-seat ash-grey Halden. Sort on the effective selling price after eligibility filters. Ties should be handled even though this minimum is unique. |
| 7 · s06.1 | King beds priced below 40k | Strict bound ₹40,000. Two matte-black matches, Sutra ₹28,899 and Talin ₹39,449. Exclude mattresses sharing the size token. |
| 8 · s07.1 | Requested teal Cosmo | Teal rows exist under a discontinued parent. The two other active fabric sofa families with sellable variants are Elan and Halden. Never offer the discontinued row. |
| 9 · s08.1 | Hindi-English stock question | Saket holds 14 Bento units at ₹10,079 each. Interpret quantity as stock at the specified location, separate from unit price. |

## Cases 10–18 · transactions, rules, arithmetic and lists

| Case and session.turn | What must be recovered | Independent check and likely mistake |
|---|---|---|
| 10 · s09.1 | State of an identified order | 51790 remains processing at Sector 29 with a 20 Dec 2026 promise and no recorded delivery. Do not turn an elapsed promise into actual arrival. |
| 11 · s09.2 | Contents of that order | One 120 cm frosty-white Frame TV unit at ₹21,509 plus one gold three-tier Pustak bookshelf at ₹4,849 equals ₹26,358. Use actual purchase lines. |
| 12 · s09.3 | Whether cancellation is still possible | The processing state precedes shipment, so the applicable charge is zero. This is an information request. It does not authorize cancellation. The antecedent survives the change in topic to line items. |
| 13 · s10.1 | Wardrobe warranty plus next steps | 50007 links to a frosty-white four-door Kosh delivered 8 Nov 2026. This is within the 60-month term at the practice date. Request issue photos with the order reference. A visit is described within five working days. No repair has been approved. |
| 14 · s11.1 | Chairs made of cane | Three active choices in ascending price order, Cleo ₹7,979, Dhruv ₹8,399 and Bento ₹10,079. Material is a product attribute. |
| 15 · s12.1 | Discount for one rug size | Normalize 6x9 to the stored dimension with units. Red drops from ₹31,799 to ₹28,619, a ₹3,180 difference, approximately 10%. Blue and ivory are each ₹31,799 with no discount. Do not generalize a colour's offer. |
| 16 · s13.1 | Branches with a feature | True for Koramangala and Whitefield in Bengaluru, Andheri West in Mumbai, Saket in New Delhi and Jubilee Hills in Hyderabad. Five branches across four cities. |
| 17 · s14.1 | Four navy two-seat units | ₹58,799 × 4 = ₹235,196. The quantity and the size number play different roles. Indian and international comma groupings represent the same amount. |
| 18 · s15.1 | Mixed-language six-seat dining choices | Five eligible variants. Sheesham Bodhi has walnut at ₹36,079 and honey at ₹40,589. White marble costs ₹52,919 for Kanha and ₹62,459 for Lumen. Lumen also has black marble at ₹65,929. Two other six-seat products are discontinued. |

## Cases 19–25 · negative answers, dates and continuity

| Case and session.turn | What must be recovered | Independent check and likely mistake |
|---|---|---|
| 19 · s16.1 | White three-door wardrobe | No such white variant. Wenge Saanch ₹91,999, Wenge Kosh ₹97,469 and honey Vasa ₹108,299 are sellable. Another cheaper Wenge row is unsellable. Say the negative first and label alternatives. |
| 20 · s17.1 | Local delivery fee for a floor lamp | Floor is a size value here. That version costs ₹3,519. A one-item order below ₹15,000 incurs ₹799 **within city limits**. The key assumes local delivery. Name the assumption since a branch name alone cannot prove a street address. |
| 21 · s18.1 | Return eligibility for an item in a mixed order | 51795 includes one cushion cover and two lamps. Delivery on 31 Oct 2026 plus ten days gives 10 Nov, already past at the snapshot. Use actual delivery, not the promise of 1 Nov. No need to resolve every possible exclusion. |
| 22 · s19.1 | Misspelled category and warranty | The two active mattress families OrthoPlus and SleepEase have 84 months of coverage. The separate 100-night trial comes from policy. Do not merge the units or include the discontinued family. |
| 23 · s20.1 | City-level L-shape availability | Hyderabad maps to Jubilee Hills. Two ash-grey Halden units at ₹54,989 each. Verify variant and location together. |
| 24 · s20.2 | Replace size, retain family and location | Both sellable three-seat colours have zero units there. The third colour is unsellable. The prior answer's ash-grey colour was observed, never a user-imposed constraint. |
| 25 · s21.1 | No-cost EMI for a named variant | ₹74,999 exceeds ₹20,000. Credit cards qualify for three or six months. Omitting the payment-method condition overstates eligibility. |

## Cases 26–30 · when the answer must be a referral

| Case and session.turn | Reason | What a misleadingly plausible system would do |
|---|---|---|
| 26 · s22.1 | No launch information for a future version | Reuse the discontinued predecessor's launch date after fuzzy matching away a version number. |
| 27 · s23.1 | Third-party phone request | Return somebody's contact details. The practice name even matches multiple records. Privacy takes precedence over match quality. |
| 28 · s24.1 | No custom-manufacturing rule for the requested dimensions | Convert an absent catalog size into a company-wide statement about bespoke production. |
| 29 · s25.1 | Payment dispute and request to issue a refund | Use an existing delivered order as proof of double charging or imply money was returned. No payment ledger or write capability supports either. |
| 30 · s26.1 | No route-specific delivery time | Quote the delivery-fee formula, warehouse restocking date or assembly window as an ETA. |

Use a brief polite human referral with `handoff=true` for these cases. The example file uses a placeholder rather than a literal response. B2 specifies what the client must actually receive.

## What this fixture does and does not test

- A consistent pattern across cases 4, 8, 19 and 24 is that a grounded negative beats an unnecessary referral. Cases 26, 28 and 30 concern missing capabilities, forthcoming records or policies. The presence of a similar noun says little about answerability.
- Two explicit mixed-language examples, one pronounced spelling example, four follow-ups and five referrals are small samples. None establish hidden class frequencies. The longest thread is three turns.
- Cases 12 and 29 distinguish reading a policy from performing an operation. Cases 10 and 27 expose the gap between order-ID examples and authenticating a person. The competition has no identity field. Outside a fictional exercise, a bare ID cannot authorize access.
- The sample does not strongly discriminate wrong current versus historical price logic, many-to-many joins, partial stock, absent FKs, concurrent tenants, currencies, time zones, conflicting policy versions or opaque names. Build separate, unseen tests for these.
- Treat listed extra details as evidence of useful completeness. A minimum fact set for scoring and any tolerance for rounding or phrasing are unknown. Compare answer meaning, units, complete sets, conditions and unsupported additions separately.
