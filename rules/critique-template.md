# KMI-Style VAR Audit Report Template & Search Playbook

Use this exact structure for every single-incident audit. When auditing multiple decisions from a matchweek, open with a **Matchweek Summary Table**, then provide a full report for each incident.

---

## 1. Required Output Template

```markdown
### VAR Audit: [Home Team] vs [Away Team] — [Minute]' ([Season], [Matchweek / Competition])

- **Incident Type**: [Goal / Offside / Handball / Penalty Foul / Red Card / 2nd Yellow / Mistaken Identity / GK Restart / Other]
- **Date & Venue**: [Verified date] | [Competition]
- **Officials**: Referee: [Name] | VAR: [Name] | AVAR: [Name if known]
- **On-Field Call**: [Exact call & restart]
- **VAR Action**: [Check complete — confirmed / Silent check / OFR — overturned / OFR — upheld / Outside VAR scope]
- **Official / KMI Status**: [Match Centre note / Pro Ref statement / KMI Panel vote X–Y (Ref) & X–Y (VAR), or "Not yet published"]

#### 1. Law & Guidance Applied
- **IFAB Law**: [Exact Law #, section, and active season wording]
- **Review Class**: `[Factual / Subjective / Out of Scope]` | **APP Status**: [Start point & any reset check]
- **PL / Pro Ref Guidance**: [Relevant Football Principle, Point of Emphasis, or Circular]
- **EPL vs UEFA Delta**: [Same standard OR exact difference — e.g., UEFA stricter handball silhouette, wrong-corner VAR, pre-restart attacking offence, 4-step monitor process]

#### 2. Two-Stage KMI-Style Assessment
| Stage | Assessment | Verdict | Reasoning |
| :--- | :--- | :--- | :--- |
| **Stage 1: On-Field Call** | Was the referee's original call correct under the Law? | `[Correct / Incorrect / Subjective — Defensible]` | [Concise factor-by-factor analysis citing exact evidence] |
| **Stage 2: VAR Action** | Did it clear the "Referee's Call" / clear & obvious error bar (or factual test)? | `[Correct / Incorrect — Missed Intervention / Incorrect — Over-Intervention / N/A]` | [Why VAR should/shouldn't have intervened under protocol] |

#### 3. Comparable Historical Precedents (2019/20–Present)
| Incident (Match, Season, Min) | Comp / Law Era | Key Similarity & Difference | Actual Outcome (Ref / VAR / KMI) | Law-Then vs Law-Now Alignment |
| :--- | :--- | :--- | :--- | :--- |
| [Team A v Team B, YYYY/YY, XX']([source]) | EPL (YYYY/YY) | [Mechanism match + key distinguishing factor] | [Decision + KMI vote if known] | [Matches / Differs because...] |
| ... | ... | ... | ... | ... |
| *(Optional UEFA benchmark)* | UEFA (YYYY/YY) | [Shows competition variance] | [Decision] | [UEFA variant note] |

#### 4. Consistency Verdict & Confidence
- **Consistency Classification**: `[Consistent | Inconsistent — Same Law Era | Divergent — Law Changed Since Precedent | Divergent — Competition Variant (EPL vs UEFA) | Grey Area / High-Bar Variance]`
- **Summary Ruling**: [2–3 crisp sentences synthesizing whether the decision stands up to scrutiny and why it aligns or clashes with precedents]
- **Letter-of-the-Law vs Spirit-of-the-Game Note** *(if applicable)*: [Flag only when the Law itself creates a controversial outcome despite correct application]
- **Audit Confidence**: `[High / Medium / Low]` — [One-line reason: e.g., confirmed by KMI + Match Centre vs limited public angles/kick-point frame]
- **Sources**: [Markdown links to match report, Match Centre / Pro Ref / KMI / UEFA source, and each precedent]
```

---

## 2. Consistency Classification Taxonomy

| Label | When to Use |
| :--- | :--- |
| **Consistent** | Matches majority of comparable same-era EPL precedents on both Law application and VAR intervention threshold. |
| **Inconsistent — Same Law Era** | Materially diverges from comparable EPL precedents decided under the **same** Law wording and Pro Ref/PGMOL guidance (especially if KMI Panel also split or flipped). |
| **Divergent — Law Changed Since Precedent** | Differs from an older precedent (e.g., 2019/20 handball or pre-2025 double touch), but **correctly** reflects the amended 2026/27 Law. |
| **Divergent — Competition Variant (EPL vs UEFA)** | Differs from a UEFA benchmark specifically due to documented competition interpretation/optional-law divergence (e.g., handball silhouette, wrong corner VAR). |
| **Grey Area / High-Bar Variance** | Incident sits genuinely in the subjective 50/50 band where differing on-field calls are both upheld under **"Referee's Call"** (consistent *process*, even if opposite *outcomes*). |

---

## 3. Audit Confidence Rubric
- **High**: Verified broadcast evidence / factual data (e.g., SAOT graphic, clear replay), official Match Centre / Pro Ref / KMI Panel explanation confirmed, and 3+ strong same-era precedents.
- **Medium**: Verified match facts and clear incident mechanism, but subjective 50/50 call, pending KMI vote, or partially distinguishing precedents.
- **Low**: Missing critical camera angle / kick-point frame / audio, conflicting reports, or fewer than 2 comparable verified precedents.

---

## 4. Live Web-Search Playbook

Always run **two waves** of targeted searches (never rely on memory):

### Wave 1 — Current Incident Verification
1. `"[Team A]" "[Team B]" VAR "[minute or player]" "[month year or season]"`
2. `"PLMatchCentre" OR "Match Centre" "[Team A]" "[Team B]" "[player or incident]"`
3. `"Key Match Incidents" OR "KMI" "[Team A]" "[Team B]" "[player or incident]"`
4. `"Match Officials Mic'd Up" OR "Pro Ref" OR "Howard Webb" "[player or incident]"`

### Wave 2 — Precedent Hunting (3–5 Comparable Cases)
Search by **specific physical/legal mechanism**, not vague keywords:
- *Handball*: `"Premier League" "KMI" handball "[supporting arm | deflection | close range | jumping | arm above shoulder]" VAR`
- *Subjective Offside*: `"Premier League" offside "line of sight" OR "interfering with an opponent" VAR KMI`
- *Deliberate Play Offside*: `"Premier League" offside "deliberate play" deflection reset VAR`
- *GK Blocking*: `"Premier League" "blocking the goalkeeper" OR "impeding goalkeeper" corner VAR KMI`
- *Holding / Grappling*: `"Premier League" penalty holding corner VAR "KMI panel"`
- *Red Card / SFP*: `"Premier League" red card "studs" OR "serious foul play" "KMI panel" overturned`
- *Violent Conduct*: `"Premier League" "violent conduct" "excessive force" OR "hair" OR "head" VAR KMI`
- *2nd Yellow*: `"Premier League" OR "Champions League" "second yellow" VAR overturned 2026`
- *UEFA Delta*: `"Champions League" VAR "[same mechanism]" UEFA handball OR offside OR penalty`

> **Tip**: Good independent journalism archives (e.g., *ESPN / Dale Johnson VAR Review*, *The Athletic*, *Sky Sports Ref Watch*, *Premier League official KMI reports*, *UEFA Clear Line*) are the richest sources for verified historical EPL & UEFA precedents — always cross-verify the actual outcome and season before citing!
