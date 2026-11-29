# 50K futures evaluation rules by prop firm (official sources only)

Read date for every source: 2026-11-29. Figures come from each firm's own website or help center. Search excerpts were used only where noted. "unknown" means the official page does not state the value; it was not filled from memory or from third-party sites.

## Definitions used in this file and in firm_rules.json

- **fee_type**: `one_time` or `monthly`. `null` where the official page does not say which.
- **dd_type**: `eod` (end-of-day trailing), `intraday` (real-time trailing), `static`, or `null` if not stated. The value shown is for the evaluation stage unless the notes say otherwise.
- **lock_offset**: dollars above the account's starting balance at which the floor stops trailing. For funded accounts that start at $0, the value is relative to $0. Topstep Combine locks at the starting balance, so it is 0. MFFU and Bulenox lock at +$100, so they are 100.
- **dll_type**: `soft` (lockout for the day, not a failure), `hard` (fails the account), or `null`. `dll` is the amount; `null` means no DLL or amount not confirmed (see notes).
- **eval_consistency**: fraction. The denominator is noted per firm. Topstep's 55% is measured against the profit target, not total profit.
- **funded_consistency**: fraction for the funded or payout stage, `0` if the page states none.

## Lucid Trading

| Plan | Fee | Reset | Activation | Target | Max loss / DD | DLL | Eval consistency | Min days | Max contracts (mini) | Funded consistency | Profit split |
|---|---|---|---|---|---|---|---|---|---|---|---|
| LucidPro 50K (Rithmic) | unknown | unknown | unknown | $3,000 | $2,000, EOD | $1,200 (soft/hard unknown) | none | unknown | 4 (40 micro) | 40% (of profit in cycle) | unknown |
| LucidFlex 50K | one-time, price unknown | unknown | $0 | $3,000 | $2,000, EOD | optional, soft, amount unknown | 40% (50% add-on) | 3 (2 with add-on) | 4 (40 micro) | none | 90% |

Notes:
- LucidPro product page states the 50K values above. Its fee is not on that page, and the homepage pricing cards do not say which product they belong to, so no price is assigned.
- LucidFlex: DLL on/off and consistency 40/50% are set at checkout. Payouts: min $500, 50% of profit up to $2,000 for 50K, 5 days with at least $150 profit each. On-demand payouts are only available with the DLL on.
- LucidPro payouts (50K): minimum profit goal $500 per cycle. Full buffer, cap and split not read.

Sources: https://lucidtrading.com/product/lucidtest-50k/ ; https://lucidtrading.com/ (pricing cards, unlabelled) ; https://support.lucidtrading.com/en/articles/12945790-lucidflex-evaluation-account ; https://support.lucidtrading.com/en/articles/16226050-lucidflex-customization ; https://support.lucidtrading.com/en/articles/12945805-lucidflex-consistency-percentage ; https://support.lucidtrading.com/en/articles/12945795-lucidflex-funded-account ; https://support.lucidtrading.com/en/articles/12945796-lucidflex-payouts ; https://support.lucidtrading.com/en/articles/12890092-lucidpro-payouts ; https://support.lucidtrading.com/en/articles/12890109-lucidpro-consistency-percentage

## Topstep

| Plan | Fee | Reset | Activation | Target | Max loss / DD | DLL | Eval consistency | Min days | Max contracts | Funded consistency | Profit split |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 50K Combine, Standard path | $49/mo | $49 | $149 per XFA | $3,000 | $2,000, EOD, locks at $50,000 | $1,000 optional, soft | 55% of profit target | 2 | 5 mini (50 micro) | none on Standard XFA | 90% |
| 50K Combine, No Activation Fee path | $95/mo | $95 | $0 | $3,000 | $2,000, EOD, locks at $50,000 | $1,000 optional, soft | 55% of profit target | 2 | 5 mini (50 micro) | none on Standard XFA | 90% |

Notes:
- Paths cannot be changed after purchase. The Standard path charges $149 on each XFA earned.
- XFA payout path (chosen at activation): Standard = 5 winning days of $150+, no consistency rule, 50K cap $2,000. Consistency = largest day at most 40% of total net profit, 3 trading days, 50K cap $3,000. Minimum payout $125.
- XFA starts at $0 with a $2,000 trailing EOD MLL that locks at $0.
- The Static Combine is only on a waitlist, so it is not listed as a purchasable plan.
- Topstep's evaluation consistency is 55% of the profit target. Some third-party comparisons say 50%; the official page was used.
- Back2Funded reactivation fee for a 50K XFA: $599.

Sources: https://help.topstep.com/en/articles/8284197-trading-combine-parameters ; https://help.topstep.com/en/articles/14289835-topstep-pricing-and-payment-questions ; https://help.topstep.com/en/articles/8284204-what-is-the-maximum-loss-limit ; https://help.topstep.com/en/articles/10490293-daily-loss-limit-in-the-trading-combine-and-express-funded-account ; https://help.topstep.com/en/articles/8284215-express-funded-account-parameters ; https://help.topstep.com/en/articles/8284217-express-funded-account-activation ; https://help.topstep.com/en/articles/8284233-topstep-payout-policy ; https://help.topstep.com/en/articles/12060405-back2funded-rules-guidelines-and-how-it-works

## Apex Trader Funding

| Plan | Fee | Reset | Activation | Target | Max loss / DD | DLL | Eval consistency | Min days | Max contracts | Funded consistency | Profit split |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 50K EOD Evaluation | unknown | $0 (no reset fees) | unknown | $3,000 | $2,000, EOD | unknown | none | 0 | 6 | unknown on EOD PA page (not read) | unknown |
| 50K Intraday Trailing Evaluation | unknown | $0 (no reset fees) | unknown | $3,000 | $2,000, intraday trailing (peak balance, never moves down) | none | none | 0 | 6 | 50% | 100% (homepage; tiers not read) |

Notes:
- Evaluation prices and the PA activation fee are not stated on the pages read. The homepage did not show prices.
- Intraday PA payouts: 5 qualifying days at $200+ each (50K), minimum payout $500, caps $1,500 / $2,000 / $2,500 / $2,500 / $3,000 / $3,000 for payouts 1 to 6, payout safety net $52,100.
- Lock level for the current Intraday or EOD evaluations is not stated. Legacy pages were not used.

Sources: https://apextraderfunding.com/help-center/eod-trailing-drawdown-accounts/eod-evaluations/ ; https://apextraderfunding.com/help-center/evaluation-accounts-ea/intraday-trailing-drawdown-evaluations/ ; https://apextraderfunding.com/help-center/intraday-trailing-drawdown-accounts/intraday-trailing-drawdown-payouts/ ; https://apextraderfunding.com/help-center/billing/evaluation-plan-fees-and-access-explained/ ; https://apextraderfunding.com/

## Tradeify

| Plan | Fee | Reset | Activation | Target | Max loss / DD | DLL | Eval consistency | Min days | Max contracts | Funded consistency | Profit split |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SELECT 50K Evaluation | unknown | unknown | $0 | $3,000 | $2,000, EOD; funded lock $100 above start | none | 40% (30% option needs 4 days; help excerpt also mentions 50% add-on) | 3 | 4 mini (40 micro) | none (SELECT, per search excerpt of tradeify.co/select-plan) | unknown |
| GROWTH 50K Evaluation | one-time, price unknown | unknown | unknown | $3,000 | $2,000, EOD | $1,250, soft | none | 1 | 4 mini (40 micro); 5 / 50 for accounts bought before 2025-09-12 | 35% (denominator unknown) | unknown |

Notes:
- SELECT payouts: Flex (5-day) policy has no DLL and a 50K cap of $2,500 (accounts bought on/after 2026-09-01; $3,000 earlier). Daily policy has a 50K cap of $1,250, DLL $1,000 and a $2,100 buffer.
- GROWTH payouts: 5 trading days with more than $150 profit each (50K), minimum payout $500, caps $1,500 / $2,000 / $2,500 / $3,000 for payouts 1 to 4+ (accounts bought on/after 2025-09-12).
- Monthly or one-time price is not stated for SELECT. The homepage shows "$376 ($263 per evaluation)" for a 50K without a clear label, so it is not assigned.

Sources: https://help.tradeify.co/en/articles/12853921-select-evaluation-accounts ; https://help.tradeify.co/en/articles/10495915-growth-evaluation-accounts ; https://help.tradeify.co/en/articles/11083796-growth-funded-account-payout-policy ; https://tradeify.co/select-plan (search excerpt only) ; https://tradeify.co/

## Alpha Futures

| Plan | Fee | Reset | Activation | Target | Max loss / DD | DLL | Eval consistency | Min days | Max contracts | Funded consistency | Profit split |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 50K Standard (one-step) + Qualified funded | $64.50/mo (struck $129) | $54.50 (struck $109) | unknown | $3,000 | $2,000, EOD | none in evaluation; funded DLL $1,000 (soft/hard unknown) | 50% | 2 | 5 mini (50 micro) | 40% (funded "Qualified" stage); 5 minimum trading days; reset $599 | 90% (homepage) |

Notes:
- Only the official homepage was read. The homepage shows the strikethrough prices; the lower figure is the one displayed.
- Third-party blog pricing (a $139/mo "Advanced" 50K) is not used.
- Payout cap of $3,000 per request is shown on the Qualified card.

Sources: https://alpha-futures.com/

## My Funded Futures (MFFU)

| Plan | Fee | Reset | Activation | Target | Max loss / DD | DLL | Eval consistency | Min days | Max contracts | Funded consistency | Profit split |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Builder 50K, default $2,000 MLL | $153 (30% off: $107; 40% off x2: $92) | unknown | $0 | $3,000 | $2,000, EOD; locks $100 above start | $1,000 soft pause | none | 1 | 4 mini (40 micro) | 50% (of cycle profit); 2 qualifying days; buffer $2,100; min payout $500; cap $2,000 per cycle; up to 5 sim payouts | 80% |
| Builder 50K, Add-On $1,500 MLL | $125 (30% off: $87; 40% off x2: $75) | unknown | $0 | $3,000 | $1,500, EOD | $1,000 soft pause | none | 1 | 4 mini (40 micro) | same as default, buffer $1,600 | 80% |
| Rapid 50K | unknown | unknown | $0 | $3,000 | $2,000, **intraday** trailing in sim stage; locks at $100 | none | 50% (evaluation only) | 2 | 5 mini (50 micro) | none; $2,100 buffer; $500 min payout; daily payouts; cap not stated | 90% |
| Rapid EOD 50K | unknown | unknown | $0 | $3,000 | $2,000, EOD | none | 30% (evaluation only) | 4 | 3 mini (30 micro) in sim stage | none; $2,100 buffer; $500 min payout; no cap | 90% |
| Flex 50K | unknown | unknown | $0 | $3,000 | $2,000, EOD | optional $1,000 soft add-on | 50% (evaluation only) | 2 | 3 mini (30 micro) | none; no buffer; $500 min payout; max $2,000 per request; max 5 sim payouts | 80% |

Notes:
- The Builder guide does not say whether the fee is one-time or monthly, so fee_type is null in the JSON.
- Rapid drawdown: the sim-stage text is intraday trailing, verbatim. An earlier extraction of the same page said EOD for the evaluation. The evaluation-stage type was not confirmed, so verify before relying on it.
- Rapid EOD evaluation contract limit is not stated; 3 minis is the sim-stage limit.
- The Builder guide says that after 5 approved sim payouts the account moves to live (EOD trailing to $0, then static).

Sources: https://help.myfundedfutures.com/en/articles/14290805-builder-plan-50k-a-comprehensive-guide ; https://help.myfundedfutures.com/en/articles/13134709-rapid-plan-50k-a-comprehensive-look ; https://help.myfundedfutures.com/en/articles/16158363-rapid-eod-50k-a-comprehensive-look ; https://help.myfundedfutures.com/en/articles/15072271-flex-plan-50-000-a-comprehensive-guide

## Take Profit Trader (TPT)

| Plan | Fee | Reset | Activation | Target | Max loss / DD | DLL | Eval consistency | Min days | Max contracts | Funded consistency | Profit split |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Classic 50K (test + PRO) | $150/mo homepage (plan-level); ~$170/mo per blog for 50K; unresolved | unknown (test reset $79 homepage, size unstated); PRO reset $649 | $130 PRO fee (homepage) | $3,000 (official blog) | $2,000, EOD in test; intraday in PRO | none in test | 50% (test only) | 3 | unknown | none in PRO | 80% (PRO) |
| Intraday 50K | unknown | unknown | unknown | unknown | intraday in test and PRO | unknown | unknown | unknown | unknown | none stated | 80% (PRO) |
| EOD 50K | unknown | PRO reset $759 | unknown | unknown | EOD in test and PRO+ | PRO+ EOD DLL $1,000 | unknown | unknown | unknown | none (PRO+) | 90% (PRO+) |

Notes:
- The plan comparison article (updated 2026-11-23) does not state 50K figures, so Intraday and EOD are mostly unknown.
- PRO payouts: day-one, daily, no max withdrawal, no minimum days stated. PRO buffer $52,000 for 50K.
- The official 3-day evals post shows 3 trading days minimum.
- Trailing-drawdown descriptions come from the official TPT blog.

Sources: https://takeprofittrader.com/ ; https://takeprofittrader.com/blog/take-profit-trader-vs-topstep ; https://takeprofittrader.com/blog/3-day-evals ; https://takeprofittraderhelp.zendesk.com/hc/en-us/articles/15172219527581-PRO-Account-Profit-Split-Withdrawal-Rules ; https://takeprofittraderhelp.zendesk.com/hc/en-us/articles/15171895352733-Resetting-A-PRO-Account ; https://takeprofittraderhelp.zendesk.com/hc/en-us/articles/15172006753821-PRO-Account-Rules ; https://takeprofittraderhelp.zendesk.com/hc/en-us/articles/40739474201501-Classic-vs-EOD-vs-Intraday-Which-Plan-Is-Right-for-You

## Bulenox

| Plan | Fee | Reset | Activation | Target | Max loss / DD | DLL | Eval consistency | Min days | Max contracts | Funded consistency | Profit split |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Fast Track 50K, Option 1 (trailing) | $488 one-time | unknown | unknown | unknown | $2,000, trailing (EOD vs intraday not stated); locks at start + $100 | none | unknown | unknown | 7 mini (70 micro) | unknown | unknown |
| Fast Track 50K, Option 2 (EOD) | $488 one-time | unknown | unknown | unknown | $2,000, EOD | $1,200 (soft/hard unknown) | unknown | unknown | 4 mini (40 micro) | unknown | unknown |
| Momentum 50K, Option 1 (trailing) | $143 one-time | unknown | unknown | $3,000 | $2,000, trailing | none stated | unknown | unknown | 7 mini (70 micro) | unknown | unknown |
| Momentum 50K, Option 2 (EOD) | $143 one-time | unknown | unknown | $3,000 | $2,000, EOD | $1,200 (soft/hard unknown) | 35% (excerpt; denominator unknown) | unknown | 4 mini (40 micro) | unknown | unknown |

Notes:
- Fast Track: overnight positions are not allowed (close by 15:59 CT). Profit target, consistency and payout rules are not stated on the page read.
- The Master Account help page states no numeric rules, so it is not recorded as a plan.

Sources: https://bulenox.com/help-center/fast-track ; https://bulenox.com/help-center/momentum (Option 2 35% consistency comes from a search excerpt) ; https://bulenox.com/help-center/master

## Source list (all read 2026-11-29)

Official pages only. Search excerpts are marked.

- Topstep: https://help.topstep.com/en/articles/8284197-trading-combine-parameters ; https://help.topstep.com/en/articles/14289835-topstep-pricing-and-payment-questions ; https://help.topstep.com/en/articles/8284204-what-is-the-maximum-loss-limit ; https://help.topstep.com/en/articles/10490293-daily-loss-limit-in-the-trading-combine-and-express-funded-account ; https://help.topstep.com/en/articles/8284215-express-funded-account-parameters ; https://help.topstep.com/en/articles/8284217-express-funded-account-activation ; https://help.topstep.com/en/articles/8284233-topstep-payout-policy ; https://help.topstep.com/en/articles/12060405-back2funded-rules-guidelines-and-how-it-works
- Lucid Trading: https://lucidtrading.com/product/lucidtest-50k/ ; https://lucidtrading.com/ ; https://support.lucidtrading.com/en/articles/12945790-lucidflex-evaluation-account ; https://support.lucidtrading.com/en/articles/16226050-lucidflex-customization ; https://support.lucidtrading.com/en/articles/12945805-lucidflex-consistency-percentage ; https://support.lucidtrading.com/en/articles/12945795-lucidflex-funded-account ; https://support.lucidtrading.com/en/articles/12945796-lucidflex-payouts ; https://support.lucidtrading.com/en/articles/12890092-lucidpro-payouts ; https://support.lucidtrading.com/en/articles/12890109-lucidpro-consistency-percentage
- Apex Trader Funding: https://apextraderfunding.com/ ; https://apextraderfunding.com/help-center/eod-trailing-drawdown-accounts/eod-evaluations/ ; https://apextraderfunding.com/help-center/evaluation-accounts-ea/intraday-trailing-drawdown-evaluations/ ; https://apextraderfunding.com/help-center/intraday-trailing-drawdown-accounts/intraday-trailing-drawdown-payouts/ ; https://apextraderfunding.com/help-center/billing/evaluation-plan-fees-and-access-explained/
- Tradeify: https://help.tradeify.co/en/articles/12853921-select-evaluation-accounts ; https://help.tradeify.co/en/articles/10495915-growth-evaluation-accounts ; https://help.tradeify.co/en/articles/11083796-growth-funded-account-payout-policy ; https://tradeify.co/ ; https://tradeify.co/select-plan (search excerpt only)
- Alpha Futures: https://alpha-futures.com/
- My Funded Futures: https://help.myfundedfutures.com/en/articles/14290805-builder-plan-50k-a-comprehensive-guide ; https://help.myfundedfutures.com/en/articles/13134709-rapid-plan-50k-a-comprehensive-look ; https://help.myfundedfutures.com/en/articles/16158363-rapid-eod-50k-a-comprehensive-look ; https://help.myfundedfutures.com/en/articles/15072271-flex-plan-50-000-a-comprehensive-guide
- Take Profit Trader: https://takeprofittrader.com/ ; https://takeprofittrader.com/blog/take-profit-trader-vs-topstep ; https://takeprofittrader.com/blog/3-day-evals ; https://takeprofittraderhelp.zendesk.com/hc/en-us/articles/15172219527581-PRO-Account-Profit-Split-Withdrawal-Rules ; https://takeprofittraderhelp.zendesk.com/hc/en-us/articles/15171895352733-Resetting-A-PRO-Account ; https://takeprofittraderhelp.zendesk.com/hc/en-us/articles/15172006753821-PRO-Account-Rules ; https://takeprofittraderhelp.zendesk.com/hc/en-us/articles/40739474201501-Classic-vs-EOD-vs-Intraday-Which-Plan-Is-Right-for-You
- Bulenox: https://bulenox.com/help-center/fast-track ; https://bulenox.com/help-center/momentum ; https://bulenox.com/help-center/master

## Known gaps and conflicts to check before using

1. Fees are missing for Lucid (both), Apex (both), Tradeify (both), Alpha reset/activation, Bulenox (both), and TPT (Intraday/EOD). The fee was not stated on the official pages read, and it was not filled from memory.
2. MFFU Rapid drawdown type: the verbatim sim-stage text says intraday, but an earlier extraction said EOD. Verify on the live page.
3. TPT Classic monthly price: homepage $150/mo vs blog ~$170/mo for 50K. Unresolved.
4. Tradeify SELECT: the 40% / 30% / 50% consistency options came from a help-center excerpt; the full article was read only through an extraction prompt.
5. Lucid DLL amounts for LucidFlex are not on the help center. The homepage card amounts are not attributed to a product, so they were not used.
6. The Topstep Consistency XFA path (40%) is chosen at activation, so the JSON records funded_consistency 0 for the Standard path only.
