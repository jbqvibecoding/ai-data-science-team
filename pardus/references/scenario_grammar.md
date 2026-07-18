# Pardus Scenario Grammar — Chapter 7 Style Guide

> "Scenarios are not predictions. They are decision frames."
>
> Chapter 7 of every Pardus report is six scenarios, ordered from most optimistic to most extreme. This file exists for one reason: **to prevent Chapter 7 from sounding like a McKinsey deck.** If a senior decision-maker can read your scenario and not know what they're being asked to decide, you've failed.

---

## 0. The two diseases this file cures

Every consultant-style scenario chapter has one of two diseases:

**Disease A — Boilerplate.** Every scenario reads the same. "In a downside case, various headwinds may pressure margins." No one cares. No one acts.

**Disease B — Symmetry trap.** Six scenarios, each given equal weight, each phrased identically, each ending with "implications for stakeholders." This is a chapter written by someone who did not want to commit.

Pardus rejects both. Six scenarios are six **different stances**, named differently, written differently, weighted differently. Exactly one is the inflection scenario — the one where the system regime shifts. The reader's eye must find it without help.

---

## 1. The 6-slot template (fixed)

```
Slot 1 — The Tailwind  ……… optimistic, lower bound of plausible upside
Slot 2 — The Base Case  ……… status quo extrapolation
Slot 3 — The Soft Patch  …… modest deterioration, recoverable
Slot 4 — The Inflection  …… ★ where the system tips ★
Slot 5 — The Stress Test  … materially adverse but contained
Slot 6 — The Tail Risk  …… extreme; reference-class is a historical crisis
```

The slots are fixed. The **labels are not** — Slot 4 might be "10% Drop", "Margin Compression", "Drug Resistance Threshold", or "Q4 Stockout Cascade" depending on domain. But the structural role of each slot never changes.

### The Inflection Slot — non-negotiable rule

Slot 4 is **always** the slot where the system's behavior changes regime. It is the slot the entire report points to. In the Goldman example, it was -10% home prices. In a healthcare report it might be the ROC cutoff where false negatives cross 1 per 1,000 screens. In e-commerce it might be the discount level where LTV inverts.

If your data does not contain a regime change, you are missing the analysis, not picking a worse Slot 4. Run more clustering. Run more threshold scans. Find the inflection — it is almost always there.

---

## 2. Naming scenarios

**Don't number them. Name them.**

A numbered scenario ("情景 4 / Scenario 4") forces the reader to scroll back to the table to remember which one this is. A named scenario ("**关键阈值** / The Inflection") survives standalone.

Naming patterns that work:

| Pattern | Example |
|---|---|
| Stance label | "The Tailwind", "The Stress" |
| Quantitative anchor | "10% Drop", "Cutoff = 0.7", "Margin -200bps" |
| Historical analogy | "2008 Replay", "1991 Tokyo" |
| Trigger condition | "Tier-2 Layoffs", "PBOC Pause", "Drug Resistance Hits 8%" |

Mix these freely. Use whichever name makes the scenario instantly recognizable. The Goldman six were named purely by quantitative anchor (上涨2% / 稳定0% / 下跌5% / …) and that's fine — but only because price-change percentage was the universally understood axis. If your domain has no such single axis, use stance + anchor: "The Inflection · -10% Drop".

---

## 3. The 4-line scenario block (the canonical entry)

Every scenario in Chapter 7 is rendered as exactly four lines, in this order:

```
[Name]                                                   [probability tag]
[One-sentence trigger condition.]
[Quantitative outcome line — at least 3 numbers.]
[Decision line — what the reader is being asked to do.]
```

That's it. No "implications." No "downstream effects." No "various factors." Four lines.

### Worked example — real estate

> **The Inflection · 10% Drop**                          *Probability: 25%*
> Prices fall 10% in 2026. Threshold breached.
> Negative-equity share tips from 2.8% to 8.5%. Affected borrowers: 720K. Tier-2 cities lead.
> PBOC must cut mortgage rates ≥75bps within 60 days, or accept the spillover into bank earnings.

### Worked example — healthcare diagnostic

> **The Tailwind · Cutoff = 0.35**                       *Probability: 20%*
> The new biomarker panel achieves the trial-validated AUC of 0.94.
> Sensitivity 96.1%, specificity 88.4%, NNH 12. False negatives drop from 41 to 9 per 1,000 screens.
> Clinical guidelines should be updated to Tier-1 recommendation by Q3.

### Worked example — e-commerce

> **The Stress · 30% Coupon Saturation**                 *Probability: 15%*
> Coupon redemption rate doubles to 48% within two quarters.
> Gross margin compresses from 34% to 21%. LTV/CAC inverts at the 7-month mark. Churn unchanged.
> Suspend the universal coupon program; gate to lapsed cohorts only.

Notice the discipline: every block has a name, a trigger, three or more numbers, and a verb-led decision line. "Should consider" is banned. "Must", "suspend", "raise", "exit", "delay" — these are the allowed verbs.

---

## 4. Phrasing patterns — DO / DON'T

### Trigger conditions

**DON'T**: "In this scenario, various headwinds may pressure prices."
**DO**: "Two preconditions: continued PBOC tightening, and a Tier-2 employment shock."

**DON'T**: "If conditions worsen…"
**DO**: "If hospital admissions exceed 4 per 1,000 in any single week…"

A trigger that cannot be detected from data is not a trigger. It's a wish.

### Quantitative outcomes

**DON'T**: "Negative equity could rise meaningfully."
**DO**: "Negative equity rises from 2.8% to 8.5% (3× in absolute terms; 6× in affected borrower count)."

**DON'T**: "Margins are pressured."
**DO**: "Gross margin compresses 13 percentage points to 21%."

Every outcome line has at least three numbers. If you only have one, the scenario is undercooked — go back to the worker that produced this scenario and demand second-order effects.

### Decision lines

**DON'T**: "It is recommended that policymakers consider monitoring the situation."
**DO**: "PBOC cuts mortgage rates ≥75bps within 60 days."

**DON'T**: "This scenario has implications for capital allocation."
**DO**: "Suspend the universal coupon; gate to lapsed cohorts only."

The decision line must be:
- **Subject** = the actor (PBOC / FDA / CMO / banks / ops team)
- **Verb** = imperative or near-imperative (cut, suspend, raise, file, exit, delay, hire)
- **Object + bound** = what changes, by how much, by when

If you cannot identify a single actor and a single action, the scenario is decorative. Cut it and run a different one.

---

## 5. The probability ritual

The chapter's last rendered element is a single horizontal probability ribbon. It is the only place in the entire report where probabilities appear.

```
Tailwind   Base Case   Soft Patch   Inflection ★   Stress    Tail Risk
   15%        30%          20%          25%          7%         3%
[━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━]
```

### Probability rules

1. **Probabilities sum to 100%.** No "approximately." No "roughly." Sum to 100, exactly.
2. **The Tail Risk gets ≥3%, ≤8%.** Below 3% it isn't worth printing; above 8% it isn't a tail.
3. **The Base Case is rarely above 40%.** A higher number signals you didn't take the alternatives seriously. The Goldman example assigned 50% to base, which is the high end of acceptable; 60%+ is reckless.
4. **The Inflection often dominates the Soft Patch.** This is the report's editorial stance — the analysis says the system is more likely to tip than to muddle.
5. **Probabilities are reproducible.** Anywhere the report quotes a probability, the same number must appear here. Don't say "high likelihood" in Chapter 1 if Chapter 7 says 25%. Use the number both places.

### Where do the numbers come from?

Probabilities are **derived from data**, not opinion:

- **Base rate** from historical analogs (how often did a similar regime change in comparable contexts?)
- **Conditional adjustment** from current observable triggers (are the preconditions present?)
- **Epistemic discount** for known uncertainty (small sample → wider distribution)

The synthesizer (not the workers) does this calculation. Each worker assigns probabilities **only to its own task's scenarios**; the synthesizer combines them into the final ribbon.

If you cannot derive probabilities from data, do not invent them. Output the scenario block without probability tags and write at the bottom: "Probabilities deferred — insufficient historical analog data." This is honest. Inventing 30/40/30 because it "feels right" is not.

---

## 6. Domain-specific scenario sets

The 6-slot structure is fixed. The dimension that varies across slots is domain-specific. Use these defaults as a starting point — adapt aggressively to whatever the data actually says.

### Real estate
**Variable axis.** Price change in the next period.
**Inflection candidate.** The price drop at which median cohort equity becomes negative — usually -10% to -15%.
**Tail risk reference.** 1991 Japan, 2008 US.

### Healthcare diagnostic
**Variable axis.** ROC cutoff, OR disease prevalence, OR test sensitivity in deployment vs. trial.
**Inflection candidate.** The cutoff at which NNH crosses an actionable threshold (typically 10 or 100 depending on intervention severity).
**Tail risk reference.** Drug-resistance emergence; assay drift in real-world deployment.

### Healthcare lab values
**Variable axis.** Reference-range drift over time, OR new sub-population enrollment.
**Inflection candidate.** The drift level at which a previously normal panel starts mis-classifying patients.
**Tail risk reference.** Pre-analytic contamination outbreak.

### Finance / markets
**Variable axis.** Volatility regime, OR factor-loading shift, OR correlation breakdown.
**Inflection candidate.** The volatility level at which a strategy's Sharpe goes negative.
**Tail risk reference.** 2008, 2020-Q1, 1998 LTCM, 1987 Black Monday.

### Box office / streaming
**Variable axis.** Marketing spend tier, OR release window quality, OR star-power decline.
**Inflection candidate.** The marketing-to-budget ratio at which expected ROI inverts.
**Tail risk reference.** Genre death (e.g., westerns 1960s, big-budget romantic comedies 2010s).

### E-commerce
**Variable axis.** Discount depth, OR acquisition channel CPC, OR repeat-purchase rate decay.
**Inflection candidate.** The CAC level at which LTV/CAC drops below 3×.
**Tail risk reference.** Ad-platform algorithm change wiping out a primary channel.

### Sports / competitive
**Variable axis.** Roster age, OR opponent quality, OR injury load.
**Inflection candidate.** The competitive-level at which expected wins drop below playoff threshold.
**Tail risk reference.** Star-player career-ending injury.

### Generic fallback
When domain is unknown, the variable axis is the **most predictable column** identified in `D_GEN_01_target_hunt`. Scenarios are six values of that column from low to high, anchored on the median for Slot 2.

---

## 7. The "single anchor" rule

Across all six slots, **one variable changes**. Not two. Not three.

In real estate: only the price change varies. Mortgage rate, employment, demographics — all held at base-case levels.

In healthcare: only the cutoff varies. Prevalence, biomarker assay quality — held constant.

If you find yourself wanting to vary multiple things, you are running multiple analyses and should split them into separate chapters or appendices. Chapter 7 is **uni-dimensional by construction**. It is the chart that supports Chapter 6's threshold curve. The two chapters are joined at the hip — Chapter 6 shows the curve, Chapter 7 walks the reader along it scenario by scenario.

This is the architectural reason Chapter 6 is usually Exhibit A and Chapter 7 is usually the report's most-quoted paragraph. They are the same finding rendered twice — once visually, once narratively.

---

## 8. Length and density

Each scenario block is exactly four lines. The full Chapter 7 has six blocks plus the probability ribbon plus a one-paragraph header. That's it.

| Element | Length |
|---|---|
| Chapter header | 1–2 sentences setting up the variable axis |
| Each scenario block | exactly 4 lines |
| Probability ribbon | one row, 6 cells |
| Closing line | 1 sentence pointing to Chapter 8 |

**Total chapter length: 30–45 lines of body text.** No more.

If you wrote 80 lines, you wrote prose, not scenarios. Cut.

---

## 9. Self-check before shipping Chapter 7

- [ ] Six scenarios, named (not numbered)
- [ ] Exactly one labeled as the Inflection, marked with ★
- [ ] Each scenario has trigger / outcome / decision lines
- [ ] Each outcome line contains ≥3 numbers
- [ ] Each decision line has subject + verb + object-with-bound
- [ ] No instances of: "may", "could", "various", "implications", "stakeholders", "consider"
- [ ] Probabilities sum to 100% exactly
- [ ] Tail risk probability is between 3% and 8%
- [ ] Single anchor variable across all six slots
- [ ] Probability ribbon present at the end
- [ ] Probabilities reproducible — Chapter 1's quoted likelihoods match this ribbon

If a scenario block fails any check, rewrite it. If it still fails after rewrite, **delete the scenario and run a different one** from the worker pool. A missing scenario is fine. A bad scenario is not.

---

## 10. Final principle

Strategy memos are read at airports, in elevators, in five-minute breaks between meetings. They survive only if every line earns its place by changing what the reader does next.

Chapter 7 of a Pardus report is the chapter most likely to be screenshotted and forwarded. Write it like that screenshot is the only thing the recipient will ever see.

The boss does not read prose. The boss reads scenarios.
