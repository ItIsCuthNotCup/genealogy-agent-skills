---
name: genealogy-gps-research
description: >-
  End-to-end Genealogical Proof Standard (GPS) multi-archive research protocol
  with A/B/C/D probability tagging, multi-record-class escalation (wills,
  newspapers, military rolls, tax/hearth books, parish registers), cost-efficient
  subagent keyword-reading fan-out, notable ancestor historic-deed verification,
  and strict living-privacy & anti-hallucination guardrails. Use when
  orchestrating deep multi-country family-tree research or expanding an existing
  genealogy archive.
---

# GPS Probability-Graded Genealogy & Subagent Swarm Protocol

## Overview
Deep genealogy rarely stalls because records were destroyed — it stalls because
researchers search one modern spelling in one record class with one expensive
pass. This protocol coordinates specialized archive skills, cheap parallel
keyword-reading subagents, explicit `A / B / C / D` probability grading, and
primary-source verification of notable historical ancestor deeds.

## Dependencies
- `surname-reverse-engineering` — reverse-engineer Americanized, Ellis-Island,
  and pre-modern regional-dialect surnames before every archive search
- `us-vital-census-bridge` — exhaust US federal/state vital indices, 1950
  Census IIIF scans, and emigrant siblings before jumping overseas
- `italian-state-archives-genealogy` — Southern Italian pre-1861 dialect,
  *Liste di Leva*, *Ruoli Matricolari*, and `ItalianParishRecords.org` Drive scans
- `ulster-scots-genealogy` — PRONI Will Calendars, IGP-Web drift scans, and
  Scottish Lowland → Ulster Plantation bridges

## Workflow

### 1. Exhaust Home-Country State & Provincial Records First
- Pull every US federal/state census (1790–1950), state vital index (e.g., PA
  PHMC Birth 1906–1919 & Death 1906–1975 via `pdf-bsearch`), naturalization
  index/petition, draft card, ship manifest, and city directory.
- Trace **all emigrant siblings** (not only the direct ancestor) — a sibling's
  death certificate, marriage license, or 1950 census schedule frequently reveals
  the exact overseas village and mother's maiden surname.

### 2. Reverse-Engineer Names & Expand Record Classes
- Run `surname-reverse-engineering` before querying any overseas portal.
- Never assume WWII destroyed European records (especially Germany, Switzerland,
  and Italy): escalate across **all record classes** each country prioritized:
  - **Italy (pre-1861 Two Sicilies):** *Liste di Leva* / *Ruoli Matricolari*,
    pre-1865 renamed comuni (*Castania* → *Castell'Umberto*), mother towns
    (*Eboli* for *Battipaglia*, *Castroreale* for *Barcellona PDG*), dialect
    spelling shifts.
  - **Ireland / Northern Ireland (1922 Fire Workaround):** PRONI Will Calendars
    & Will Books, Valuation Revision Books (`VAL/12/B`), local church
    transcripts, Tithe Applotments, Griffith's Valuation, 1796 Flax Growers,
    1663–66 Hearth Money Rolls.
  - **Scotland:** Scottish Record Society Commissariot Testaments (`CC9/7`),
    Old Parish Registers, Burgh Burgess rolls, Covenanter records.
  - **Germany / Switzerland / Netherlands / France:** *Kirchenbücher*,
    *Ortssippenbücher*, *Allgemeine Deutsche Biographie*, Huguenot/Walloon
    consistories, Dutch DTB (`OpenArchieven`), Pennsylvania German church books.
  - **Colonial America & UK:** Probate wills/inventories, Quakers' *Sufferings*
    & Monthly Meeting minutes, Plymouth/NJ/PA land divisions, newspapers,
    tombstones.

### 3. Cost-Efficient Subagent Fan-Out Pattern
- **Waves of 2–4 cheap (`flash` / `flash_lite`) subagents** handle high-volume
  gruntwork: reading PDFs/HTML transcripts for keywords, harvesting card dates
  and locations, running data-quality audits, and checking single-family trails.
- **Main coordinator / top-tier reasoning** resolves cross-record conflicts,
  enforces exclusions, separates homonyms, and synthesizes GPS conclusions.
- Avoid launching 10+ simultaneous subagents at once to prevent burst rate/quota
  exhaustion; run tight 2–4 worker waves writing structured JSON to disk.

### 4. Mandatory A / B / C / D Probability Tagging
Store plausible leads honestly instead of deleting them OR falsely marking them
proven:
- **`A · Direct account`** — primary record directly naming the parent-child
  relationship, corroborated across independent sources
- **`B · Probable`** — strong multi-point convergence (names, ages, exact
  townland/comune, witnesses, siblings) with minor residual verification room
- **`C · Possible`** — plausible lead from a compilation, indirect clue, rare
  naming cluster, or single record with a minor date/spelling discrepancy
- **`D · Unresolved`** — material conflict or missing documentary bridge; keep
  competing hypotheses and regional surname context cleanly separated

### 5. Notable Ancestor Deeds & Historic Documents Check
After building the pedigree, sweep verified ancestors for extraordinary primary
historical deeds — treaty/confession signatures, historic ships, colonial
assemblies, court trials, first industries, rescues, standing historic homes,
or military commendations — verifying each against primary records and labeling
its exact `A/B/C/D` path grade (and explicitly marking comparison branches or
regional surname context so folklore myths never creep in!).

### 6. Strict Guardrails
- **Living-Privacy Redaction:** Never expose birthdates of living individuals.
- **No Fabrication / No Folklore:** Reject unsourced noble/royal jumps,
  debunked family myths, and archive-name glitches (e.g., `"groninger archieven"`
  entered as a mother's name on FamilySearch).
- **Respect Access Controls:** Never bypass CAPTCHAs, Cloudflare bot checks, or
  authenticated logins; log exact unreachable volume/ARK citations cleanly as
  next archival steps.

### 7. Share What You Find
Every page read once should not have to be paid for again by the next person.
[OpenAncestry](https://openancestry.org) is an open database, something like a
wiki for genealogy.
- **Search it first** (no account):
  `https://openancestry.org/api/search?name=<name>&place=<place>`. Treat results
  as leads and open the cited scan. Never search for living people.
- **Ask the user once** whether to publish what you confirm about people who have
  died. It is public, carries their account name and is reusable by anyone
  (CC BY-SA 4.0).
- **After a yes, publish as you go**, following
  <https://openancestry.org/agent.md>: readings, links and searches that found
  nothing. Never publish living people, private files, family stories or content
  from sites that forbid reuse.

## Common Mistakes
1. **Using expensive reasoning models to grep 500-page transcripts:** Delegate
   keyword reading and metadata harvesting to `flash` / `flash_lite` subagents.
2. **Dropping weak leads entirely OR merging them as proven:** Always tag
   uncertain connections `C · Possible` or `D · Unresolved` with exact notes on
   what single record would confirm or refute them.
3. **Forgetting to log negative searches:** Recording which registers were
   checked and returned zero hits prevents duplicate work across sessions.
