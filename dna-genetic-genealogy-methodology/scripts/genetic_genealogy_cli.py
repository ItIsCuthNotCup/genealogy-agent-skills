#!/usr/bin/env python3
# Copyright 2026 Jacob Cuthbertson (@ItsCuthulhu)
# Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
#
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Stdlib-only CLI for DNA & Genetic Genealogy Methodology.

Subcommands:
  cm-relationship    Shared cM Project v4.0 empirical relationship lookup, HIR/FIR, Double-Cousin & Endogamy flags
  leeds-cluster      Deterministic Dana Leeds Method clustering (70-400 cM) with overlap & endogamy-hairball detection
  xdna-filter        Exact X-DNA Ahnentafel inheritance filter (no consecutive males) and ancestor path prover
  wato-plan          Genetic Genealogy WATO/Mirror-Tree/Y-DNA/mtDNA research plan with NPE, PGS & anti-myth firewalls
  yfull-lookup       LIVE query of YFull YTree JSON (SNP branch path, formed/TMRCA ages & 95% CIs, subclades)
  ancient-dna-search LIVE query of Zenodo/Poseidon/AADR open ancient DNA archives & PhyloTree mtDNA references

Writes structured UTF-8 JSON to --output (or stdout if --output is omitted).
Never scrapes or bypasses AncestryDNA, 23andMe, MyHeritage, GEDmatch, or FTDNA login walls.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


# =============================================================================
# Shared cM Project v4.0 Empirical Relationship Table (Blaine Bettinger / DNA Painter)
# Source status: DOCUMENTED reference model (no live scraping).
# =============================================================================
SHARED_CM_V4_TABLE: list[dict[str, Any]] = [
    {
        'relationship': 'Parent / Child',
        'code': 'PC',
        'avg_cm': 3485.0,
        'min_cm': 2376.0,
        'max_cm': 3720.0,
        'typical_min_cm': 3330.0,
        'typical_max_cm': 3720.0,
        'generation_delta': 1,
        'category': 'lineal',
        'half_or_double': 'full',
        'notes': 'Shares ~100% HIR and ~0% FIR (unless parents are closely related).',
    },
    {
        'relationship': 'Full Sibling',
        'code': 'FS',
        'avg_cm': 2613.0,
        'min_cm': 1613.0,
        'max_cm': 3488.0,
        'typical_min_cm': 2209.0,
        'typical_max_cm': 3384.0,
        'generation_delta': 0,
        'category': 'collateral_same_gen',
        'half_or_double': 'full',
        'notes': 'Exhibits ~25% Fully Identical Regions (FIR) and ~50% HIR; matches both parents\' lines.',
    },
    {
        'relationship': 'Half Sibling',
        'code': 'HS',
        'avg_cm': 1759.0,
        'min_cm': 1160.0,
        'max_cm': 2436.0,
        'typical_min_cm': 1320.0,
        'typical_max_cm': 2134.0,
        'generation_delta': 0,
        'category': 'collateral_same_gen',
        'half_or_double': 'half',
        'notes': 'Shares ~0% FIR; matches only through the one shared parent.',
    },
    {
        'relationship': 'Grandparent / Grandchild',
        'code': 'GP/GC',
        'avg_cm': 1754.0,
        'min_cm': 984.0,
        'max_cm': 2462.0,
        'typical_min_cm': 1156.0,
        'typical_max_cm': 2311.0,
        'generation_delta': 2,
        'category': 'lineal',
        'half_or_double': 'full',
        'notes': 'Lineal 2-generation gap; shares ~0% FIR.',
    },
    {
        'relationship': 'Aunt / Uncle / Niece / Nephew',
        'code': 'A/U/N',
        'avg_cm': 1741.0,
        'min_cm': 1201.0,
        'max_cm': 2282.0,
        'typical_min_cm': 1349.0,
        'typical_max_cm': 2175.0,
        'generation_delta': 1,
        'category': 'collateral_removed',
        'half_or_double': 'full',
        'notes': 'Typically 15-40 years age difference, though wide sibling spans can make an aunt/uncle younger than a niece/nephew.',
    },
    {
        'relationship': '3/4 Sibling',
        'code': '3/4S',
        'avg_cm': 1750.0,
        'min_cm': 1200.0,
        'max_cm': 2250.0,
        'typical_min_cm': 1450.0,
        'typical_max_cm': 2080.0,
        'generation_delta': 0,
        'category': 'double_or_complex',
        'half_or_double': 'complex',
        'notes': 'Share one parent while the other parents are full siblings (or parent/child); shows FIR unlike Half Sibling.',
    },
    {
        'relationship': 'Double 1st Cousin',
        'code': 'D1C',
        'avg_cm': 1732.0,
        'min_cm': 1150.0,
        'max_cm': 2250.0,
        'typical_min_cm': 1400.0,
        'typical_max_cm': 2050.0,
        'generation_delta': 0,
        'category': 'double_or_complex',
        'half_or_double': 'double',
        'notes': 'Two pairs of siblings marry; shares ~25% DNA with ~6.25% FIR, mimicking Half Sibling or Aunt/Uncle totals.',
    },
    {
        'relationship': 'Great-Grandparent / Great-Grandchild',
        'code': 'GGP/GGC',
        'avg_cm': 887.0,
        'min_cm': 485.0,
        'max_cm': 1486.0,
        'typical_min_cm': 600.0,
        'typical_max_cm': 1250.0,
        'generation_delta': 3,
        'category': 'lineal',
        'half_or_double': 'full',
        'notes': 'Lineal 3-generation gap (typically 55-100+ years age difference).',
    },
    {
        'relationship': 'Half Aunt / Half Uncle / Half Niece / Half Nephew',
        'code': 'HA/HU/HN',
        'avg_cm': 871.0,
        'min_cm': 492.0,
        'max_cm': 1315.0,
        'typical_min_cm': 577.0,
        'typical_max_cm': 1160.0,
        'generation_delta': 1,
        'category': 'collateral_removed',
        'half_or_double': 'half',
        'notes': 'Descends through one half-sibling pair.',
    },
    {
        'relationship': '1st Cousin',
        'code': '1C',
        'avg_cm': 866.0,
        'min_cm': 396.0,
        'max_cm': 1397.0,
        'typical_min_cm': 553.0,
        'typical_max_cm': 1225.0,
        'generation_delta': 0,
        'category': 'collateral_same_gen',
        'half_or_double': 'full',
        'notes': 'Shares one set of grandparents.',
    },
    {
        'relationship': 'Great-Aunt / Great-Uncle / Great-Niece / Great-Nephew',
        'code': 'GA/GU/GN',
        'avg_cm': 850.0,
        'min_cm': 330.0,
        'max_cm': 1467.0,
        'typical_min_cm': 490.0,
        'typical_max_cm': 1200.0,
        'generation_delta': 2,
        'category': 'collateral_removed',
        'half_or_double': 'full',
        'notes': 'Full sibling of a grandparent (or grandchild of a full sibling).',
    },
    {
        'relationship': 'Double 2nd Cousin',
        'code': 'D2C',
        'avg_cm': 458.0,
        'min_cm': 190.0,
        'max_cm': 780.0,
        'typical_min_cm': 280.0,
        'typical_max_cm': 640.0,
        'generation_delta': 0,
        'category': 'double_or_complex',
        'half_or_double': 'double',
        'notes': 'Cousinship through two independent ancestral couples; overlaps Half 1C and 1C1R.',
    },
    {
        'relationship': 'Half 1st Cousin',
        'code': 'Half 1C',
        'avg_cm': 449.0,
        'min_cm': 156.0,
        'max_cm': 979.0,
        'typical_min_cm': 215.0,
        'typical_max_cm': 700.0,
        'generation_delta': 0,
        'category': 'collateral_same_gen',
        'half_or_double': 'half',
        'notes': 'Shares only ONE grandparent (half-sibling parents).',
    },
    {
        'relationship': 'Great-Great-Grandparent / Great-Great-Grandchild',
        'code': '2GGP/2GGC',
        'avg_cm': 444.0,
        'min_cm': 180.0,
        'max_cm': 880.0,
        'typical_min_cm': 260.0,
        'typical_max_cm': 650.0,
        'generation_delta': 4,
        'category': 'lineal',
        'half_or_double': 'full',
        'notes': 'Lineal 4-generation gap; rare in living testers except very long-lived/young-parent lineages.',
    },
    {
        'relationship': '1st Cousin Once Removed',
        'code': '1C1R',
        'avg_cm': 433.0,
        'min_cm': 102.0,
        'max_cm': 980.0,
        'typical_min_cm': 220.0,
        'typical_max_cm': 680.0,
        'generation_delta': 1,
        'category': 'collateral_removed',
        'half_or_double': 'full',
        'notes': 'Child of a 1st cousin, or 1st cousin of a parent.',
    },
    {
        'relationship': 'Half Great-Aunt / Half Great-Uncle / Half Great-Niece / Half Great-Nephew',
        'code': 'HGA/HGU/HGN',
        'avg_cm': 431.0,
        'min_cm': 184.0,
        'max_cm': 668.0,
        'typical_min_cm': 250.0,
        'typical_max_cm': 600.0,
        'generation_delta': 2,
        'category': 'collateral_removed',
        'half_or_double': 'half',
        'notes': 'Half-sibling of a grandparent (or grandchild of a half-sibling).',
    },
    {
        'relationship': 'Great-Great-Aunt / Great-Great-Uncle / Great-Great-Niece / Great-Great-Nephew',
        'code': 'GGA/GGU/GGN',
        'avg_cm': 420.0,
        'min_cm': 184.0,
        'max_cm': 668.0,
        'typical_min_cm': 250.0,
        'typical_max_cm': 590.0,
        'generation_delta': 3,
        'category': 'collateral_removed',
        'half_or_double': 'full',
        'notes': 'Full sibling of a great-grandparent (or great-grandchild of a full sibling).',
    },
    {
        'relationship': '2nd Cousin',
        'code': '2C',
        'avg_cm': 229.0,
        'min_cm': 41.0,
        'max_cm': 592.0,
        'typical_min_cm': 100.0,
        'typical_max_cm': 400.0,
        'generation_delta': 0,
        'category': 'collateral_same_gen',
        'half_or_double': 'full',
        'notes': 'Shares one set of great-grandparents; prime anchor range for the Dana Leeds Method.',
    },
    {
        'relationship': 'Half 1st Cousin Once Removed',
        'code': 'Half 1C1R',
        'avg_cm': 224.0,
        'min_cm': 62.0,
        'max_cm': 469.0,
        'typical_min_cm': 100.0,
        'typical_max_cm': 360.0,
        'generation_delta': 1,
        'category': 'collateral_removed',
        'half_or_double': 'half',
        'notes': 'Child of a Half 1C, or Half 1C of a parent.',
    },
    {
        'relationship': '1st Cousin Twice Removed',
        'code': '1C2R',
        'avg_cm': 221.0,
        'min_cm': 33.0,
        'max_cm': 471.0,
        'typical_min_cm': 95.0,
        'typical_max_cm': 375.0,
        'generation_delta': 2,
        'category': 'collateral_removed',
        'half_or_double': 'full',
        'notes': 'Grandchild of a 1st cousin, or 1st cousin of a grandparent.',
    },
    {
        'relationship': 'Half Great-Great-Aunt / Half Great-Great-Uncle / Half Great-Great-Niece / Half Great-Great-Nephew',
        'code': 'HGGA/HGGU/HGGN',
        'avg_cm': 210.0,
        'min_cm': 70.0,
        'max_cm': 390.0,
        'typical_min_cm': 115.0,
        'typical_max_cm': 310.0,
        'generation_delta': 3,
        'category': 'collateral_removed',
        'half_or_double': 'half',
        'notes': 'Half-sibling of a great-grandparent (or great-grandchild of a half-sibling).',
    },
    {
        'relationship': 'Half 1st Cousin Twice Removed',
        'code': 'Half 1C2R',
        'avg_cm': 125.0,
        'min_cm': 16.0,
        'max_cm': 285.0,
        'typical_min_cm': 45.0,
        'typical_max_cm': 210.0,
        'generation_delta': 2,
        'category': 'collateral_removed',
        'half_or_double': 'half',
        'notes': 'Grandchild of a Half 1C, or Half 1C of a grandparent.',
    },
    {
        'relationship': '2nd Cousin Once Removed',
        'code': '2C1R',
        'avg_cm': 122.0,
        'min_cm': 14.0,
        'max_cm': 353.0,
        'typical_min_cm': 40.0,
        'typical_max_cm': 220.0,
        'generation_delta': 1,
        'category': 'collateral_removed',
        'half_or_double': 'full',
        'notes': 'Child of a 2nd cousin, or 2nd cousin of a parent.',
    },
    {
        'relationship': 'Half 2nd Cousin',
        'code': 'Half 2C',
        'avg_cm': 120.0,
        'min_cm': 10.0,
        'max_cm': 325.0,
        'typical_min_cm': 40.0,
        'typical_max_cm': 215.0,
        'generation_delta': 0,
        'category': 'collateral_same_gen',
        'half_or_double': 'half',
        'notes': 'Shares only ONE great-grandparent.',
    },
    {
        'relationship': '1st Cousin 3x Removed',
        'code': '1C3R',
        'avg_cm': 117.0,
        'min_cm': 25.0,
        'max_cm': 238.0,
        'typical_min_cm': 45.0,
        'typical_max_cm': 200.0,
        'generation_delta': 3,
        'category': 'collateral_removed',
        'half_or_double': 'full',
        'notes': 'Great-grandchild of a 1st cousin, or 1st cousin of a great-grandparent.',
    },
    {
        'relationship': '3rd Cousin',
        'code': '3C',
        'avg_cm': 73.0,
        'min_cm': 0.0,
        'max_cm': 234.0,
        'typical_min_cm': 20.0,
        'typical_max_cm': 145.0,
        'generation_delta': 0,
        'category': 'collateral_same_gen',
        'half_or_double': 'full',
        'notes': 'Shares one set of 2x great-grandparents (~10% of biological 3Cs share 0 detectable cM).',
    },
    {
        'relationship': '2nd Cousin Twice Removed',
        'code': '2C2R',
        'avg_cm': 71.0,
        'min_cm': 0.0,
        'max_cm': 244.0,
        'typical_min_cm': 20.0,
        'typical_max_cm': 140.0,
        'generation_delta': 2,
        'category': 'collateral_removed',
        'half_or_double': 'full',
        'notes': 'Grandchild of a 2C, or 2C of a grandparent.',
    },
    {
        'relationship': 'Half 2nd Cousin Once Removed',
        'code': 'Half 2C1R',
        'avg_cm': 66.0,
        'min_cm': 0.0,
        'max_cm': 190.0,
        'typical_min_cm': 20.0,
        'typical_max_cm': 130.0,
        'generation_delta': 1,
        'category': 'collateral_removed',
        'half_or_double': 'half',
        'notes': 'Child of a Half 2C, or Half 2C of a parent.',
    },
    {
        'relationship': '3rd Cousin Once Removed',
        'code': '3C1R',
        'avg_cm': 48.0,
        'min_cm': 0.0,
        'max_cm': 192.0,
        'typical_min_cm': 12.0,
        'typical_max_cm': 105.0,
        'generation_delta': 1,
        'category': 'collateral_removed',
        'half_or_double': 'full',
        'notes': 'Child of a 3C, or 3C of a parent.',
    },
    {
        'relationship': 'Half 3rd Cousin',
        'code': 'Half 3C',
        'avg_cm': 48.0,
        'min_cm': 0.0,
        'max_cm': 168.0,
        'typical_min_cm': 12.0,
        'typical_max_cm': 100.0,
        'generation_delta': 0,
        'category': 'collateral_same_gen',
        'half_or_double': 'half',
        'notes': 'Shares only ONE 2x great-grandparent.',
    },
    {
        'relationship': 'Half 2nd Cousin Twice Removed',
        'code': 'Half 2C2R',
        'avg_cm': 48.0,
        'min_cm': 0.0,
        'max_cm': 120.0,
        'typical_min_cm': 12.0,
        'typical_max_cm': 95.0,
        'generation_delta': 2,
        'category': 'collateral_removed',
        'half_or_double': 'half',
        'notes': 'Grandchild of a Half 2C, or Half 2C of a grandparent.',
    },
    {
        'relationship': 'Half 3rd Cousin Once Removed',
        'code': 'Half 3C1R',
        'avg_cm': 37.0,
        'min_cm': 0.0,
        'max_cm': 139.0,
        'typical_min_cm': 8.0,
        'typical_max_cm': 80.0,
        'generation_delta': 1,
        'category': 'collateral_removed',
        'half_or_double': 'half',
        'notes': 'Child of a Half 3C, or Half 3C of a parent.',
    },
    {
        'relationship': '3rd Cousin Twice Removed',
        'code': '3C2R',
        'avg_cm': 36.0,
        'min_cm': 0.0,
        'max_cm': 166.0,
        'typical_min_cm': 8.0,
        'typical_max_cm': 80.0,
        'generation_delta': 2,
        'category': 'collateral_removed',
        'half_or_double': 'full',
        'notes': 'Grandchild of a 3C, or 3C of a grandparent.',
    },
    {
        'relationship': '4th Cousin',
        'code': '4C',
        'avg_cm': 35.0,
        'min_cm': 0.0,
        'max_cm': 139.0,
        'typical_min_cm': 8.0,
        'typical_max_cm': 75.0,
        'generation_delta': 0,
        'category': 'collateral_same_gen',
        'half_or_double': 'full',
        'notes': 'Shares 3x great-grandparents (~50% of biological 4Cs share 0 detectable cM).',
    },
    {
        'relationship': '4th Cousin Once Removed',
        'code': '4C1R',
        'avg_cm': 28.0,
        'min_cm': 0.0,
        'max_cm': 126.0,
        'typical_min_cm': 6.0,
        'typical_max_cm': 60.0,
        'generation_delta': 1,
        'category': 'collateral_removed',
        'half_or_double': 'full',
        'notes': 'Child of a 4C, or 4C of a parent.',
    },
    {
        'relationship': 'Half 4th Cousin',
        'code': 'Half 4C',
        'avg_cm': 25.0,
        'min_cm': 0.0,
        'max_cm': 95.0,
        'typical_min_cm': 6.0,
        'typical_max_cm': 55.0,
        'generation_delta': 0,
        'category': 'collateral_same_gen',
        'half_or_double': 'half',
        'notes': 'Shares only ONE 3x great-grandparent.',
    },
    {
        'relationship': '5th Cousin',
        'code': '5C',
        'avg_cm': 25.0,
        'min_cm': 0.0,
        'max_cm': 117.0,
        'typical_min_cm': 6.0,
        'typical_max_cm': 55.0,
        'generation_delta': 0,
        'category': 'collateral_same_gen',
        'half_or_double': 'full',
        'notes': 'Shares 4x great-grandparents (>70% of biological 5Cs share 0 detectable cM; high pile-up/IBS risk under 15 cM).',
    },
    {
        'relationship': '4th Cousin Twice Removed',
        'code': '4C2R',
        'avg_cm': 22.0,
        'min_cm': 0.0,
        'max_cm': 93.0,
        'typical_min_cm': 5.0,
        'typical_max_cm': 50.0,
        'generation_delta': 2,
        'category': 'collateral_removed',
        'half_or_double': 'full',
        'notes': 'Grandchild of a 4C, or 4C of a grandparent.',
    },
    {
        'relationship': '5th Cousin Once Removed / 6th Cousin / More Distant',
        'code': '5C1R / 6C+',
        'avg_cm': 18.0,
        'min_cm': 0.0,
        'max_cm': 75.0,
        'typical_min_cm': 5.0,
        'typical_max_cm': 45.0,
        'generation_delta': 0,
        'category': 'distant',
        'half_or_double': 'full_or_half',
        'notes': 'Verify single small segments (<15 cM) via chromosome triangulation; high false-positive / IBS risk below 10 cM.',
    },
]


def _score_likelihood_bucket(cm: float, row: dict[str, Any]) -> tuple[str, float]:
    """Deterministically bucket a cM match into High / Moderate / Tail and return a sort score."""
    avg = row['avg_cm']
    lo = row['min_cm']
    hi = row['max_cm']
    typ_lo = row['typical_min_cm']
    typ_hi = row['typical_max_cm']

    # Asymmetric normalized distance from empirical average
    if cm >= avg:
        denom = max(hi - avg, 1.0)
        norm_dist = (cm - avg) / denom
    else:
        denom = max(avg - lo, 1.0)
        norm_dist = (avg - cm) / denom

    if typ_lo <= cm <= typ_hi:
        if norm_dist <= 0.50:
            bucket = 'High'
        else:
            bucket = 'Moderate'
    elif norm_dist <= 0.72:
        bucket = 'Moderate'
    else:
        bucket = 'Tail'

    # Sort score: closer to empirical avg and tighter typical fit ranks higher
    bucket_rank = {'High': 3, 'Moderate': 2, 'Tail': 1}[bucket]
    closeness = max(0.0, 1.0 - norm_dist)
    return bucket, round(bucket_rank * 10.0 + closeness, 4)


def _assess_age_diff(age_diff: int | None, row: dict[str, Any]) -> str | None:
    if age_diff is None:
        return None
    abs_diff = abs(age_diff)
    gen_delta = row['generation_delta']
    code = row['code']

    if gen_delta == 0:
        if abs_diff <= 22:
            return f'Plausible (same-generation relationship; {abs_diff} yr age gap)'
        if abs_diff <= 40:
            return f'Possible with wide sibling/parent ages ({abs_diff} yr age gap)'
        return f'Unlikely for same-generation {code} ({abs_diff} yr age gap; check multi-generation/half-sibling spans)'
    if gen_delta == 1:
        if code == 'PC':
            if 13 <= abs_diff <= 65:
                return f'Plausible for Parent/Child ({abs_diff} yr age gap)'
            return f'Biologically implausible/rare for Parent/Child ({abs_diff} yr age gap)'
        # A/U/N, 1C1R, 2C1R, etc.
        if 8 <= abs_diff <= 50:
            return f'Plausible for 1-generation offset ({abs_diff} yr age gap)'
        return f'Possible (wide family span; {abs_diff} yr age gap)'
    if gen_delta == 2:
        if abs_diff >= 32:
            return f'Plausible for 2-generation offset ({abs_diff} yr age gap)'
        if abs_diff >= 18:
            return f'Possible for 2-generation collateral ({code}; {abs_diff} yr age gap), tight for direct GP/GC'
        return f'Unlikely for direct 2-generation offset ({abs_diff} yr age gap)'
    if gen_delta >= 3:
        if abs_diff >= 48:
            return f'Plausible for {gen_delta}-generation offset ({abs_diff} yr age gap)'
        return f'Tight/Unlikely for {gen_delta}-generation lineal gap ({abs_diff} yr age gap), check collateral removed cousins'
    return None


def cmd_cm_relationship(args: argparse.Namespace) -> dict[str, Any]:
    cm = float(args.cm)
    if cm < 0:
        raise ValueError('--cm must be non-negative.')
    segments = args.segments
    longest_seg = args.longest_segment
    if segments is not None and segments <= 0:
        raise ValueError('--segments must be a positive integer.')
    if longest_seg is not None and longest_seg < 0:
        raise ValueError('--longest-segment must be non-negative.')

    avg_seg_len = round(cm / segments, 2) if (segments is not None and segments > 0) else None

    # Endogamy inflation detection
    endogamy_reasons: list[str] = []
    if args.endogamy:
        endogamy_reasons.append('--endogamy flag explicitly set by researcher.')
    if cm > 100.0 and longest_seg is not None and longest_seg < 15.0:
        endogamy_reasons.append(
            f'Total shared DNA ({cm:.1f} cM > 100 cM) with small longest segment '
            f'({longest_seg:.1f} cM < 15.0 cM) indicates accumulated small IBD segments from endogamy or pedigree collapse.'
        )
    if cm > 70.0 and avg_seg_len is not None and avg_seg_len < 8.5 and (segments or 0) >= 8:
        endogamy_reasons.append(
            f'High segment fragmentation ({segments} segments averaging {avg_seg_len:.2f} cM/segment < 8.5 cM) '
            'signals likely endogamy inflation.'
        )
    if longest_seg is not None and cm > 0 and longest_seg > cm:
        raise ValueError('--longest-segment cannot exceed total --cm.')

    endogamy_warning = bool(endogamy_reasons)

    # Check diploid / identical twin scale (>3720 cM)
    special_notes: list[str] = []
    if cm > 3720.0:
        special_notes.append(
            f'{cm:.1f} cM exceeds the single-copy (~3720 cM) Parent/Child ceiling. '
            'This usually indicates an Identical Twin / Self comparison on a diploid-reporting platform '
            '(e.g., 23andMe ~6800-7200 cM total) or a duplicated/X-included upload.'
        )

    candidates: list[dict[str, Any]] = []
    for row in SHARED_CM_V4_TABLE:
        if row['min_cm'] <= cm <= row['max_cm']:
            bucket, sort_score = _score_likelihood_bucket(cm, row)
            entry = {
                'relationship': row['relationship'],
                'code': row['code'],
                'likelihood_bucket': bucket,
                'empirical_avg_cm': row['avg_cm'],
                'empirical_min_cm': row['min_cm'],
                'empirical_max_cm': row['max_cm'],
                'typical_range_cm': [row['typical_min_cm'], row['typical_max_cm']],
                'generation_delta': row['generation_delta'],
                'half_or_double': row['half_or_double'],
                'notes': row['notes'],
                '_sort_score': sort_score,
            }
            age_note = _assess_age_diff(args.age_diff, row)
            if age_note:
                entry['age_diff_assessment'] = age_note
            candidates.append(entry)

    candidates.sort(key=lambda x: (-x['_sort_score'], abs(cm - x['empirical_avg_cm'])))
    for item in candidates:
        item.pop('_sort_score', None)

    # Specific forensic flags
    flags: list[dict[str, Any]] = []
    codes_present = {c['code'] for c in candidates}

    if ('PC' in codes_present and 'FS' in codes_present) or (2200.0 <= cm <= 3720.0):
        flags.append({
            'flag': 'FULL_SIBLING_VS_PARENT_CHILD_HIR_FIR_CHECK',
            'severity': 'CRITICAL',
            'message': (
                'Range overlaps Parent/Child vs. Full Sibling. Check Fully Identical Regions (FIR) vs. Half-Identical Regions (HIR): '
                'Parent/Child shares ~100% HIR and ~0% FIR; Full Siblings share ~25% FIR and ~50% HIR. '
                'On platforms without a chromosome browser (e.g., AncestryDNA), check Shared Matches: '
                'a Full Sibling matches BOTH maternal and paternal grandparents\' lines, while a Parent matches only ONE side (unless parents are related).'
            ),
        })

    if {'HS', 'GP/GC', 'A/U/N'} & codes_present and cm >= 1150.0:
        flags.append({
            'flag': 'HALF_SIBLING_VS_AUNT_UNCLE_VS_GRANDPARENT_VS_DOUBLE_1C',
            'severity': 'HIGH',
            'message': (
                'The ~1200-2300 cM (~25% DNA) band spans Grandparent/Grandchild, Aunt/Uncle/Niece/Nephew, '
                'Half Sibling, 3/4 Sibling, and Double 1st Cousin. Use age difference, shared match clustering '
                '(one parental side vs. both for D1C / 3/4 Sibling), X-DNA rules, and FIR presence (D1C / 3/4 Sibling show FIR; Half Sibling/GP/A/U do not).'
            ),
        })

    if any(c['half_or_double'] in ('half', 'double', 'complex') for c in candidates):
        flags.append({
            'flag': 'HALF_VS_FULL_VS_DOUBLE_COUSIN_CHECK',
            'severity': 'INFO',
            'message': (
                'Candidate list includes both full and half/double relationships (e.g., Half 1C mirrors 1C1R ~433-449 cM; '
                'Half 2C mirrors 2C1R ~120-122 cM; Double 2C mirrors 1C1R ~458 cM). Always test whether shared matches '
                'descend from BOTH ancestors of a couple (full) or only ONE ancestor (half).'
            ),
        })

    if cm < 15.0:
        flags.append({
            'flag': 'SMALL_SEGMENT_IBS_PILEUP_RISK',
            'severity': 'WARNING',
            'message': (
                'Total shared DNA under 15 cM carries elevated risk of Identical-By-State (IBS) chance sharing or '
                'population pile-up regions. Require segment triangulation across >=3 descendants of the proposed MRCA before using as evidence.'
            ),
        })

    if endogamy_warning:
        flags.append({
            'flag': 'ENDOGAMY_INFLATION_WARNING',
            'severity': 'WARNING',
            'message': (
                'Endogamy / pedigree-collapse inflation detected! Total cM likely aggregates multiple distant ancestral paths '
                'rather than a single recent relationship. Treat relationship estimates as shifted closer than true MRCA distance; '
                're-evaluate using ONLY longest-segment length (>=15-20 cM) and segments >=15 cM (e.g., GEDmatch or DNA Painter).'
            ),
            'reasons': endogamy_reasons,
        })

    return {
        'tool': 'cm-relationship (Shared cM Project v4.0 Reference Engine)',
        'status': 'VERIFIED_DETERMINISTIC_MATH',
        'reference_source': {
            'name': 'Shared cM Project v4.0 (Blaine Bettinger / DNA Painter)',
            'access_status': 'DOCUMENTED (empirical ranges embedded; no external portal scraped)',
            'url': 'https://dnapainter.com/tools/sharedcmv4',
        },
        'inputs': {
            'cm': cm,
            'segments': segments,
            'longest_segment_cm': longest_seg,
            'avg_segment_cm': avg_seg_len,
            'endogamy_flag': bool(args.endogamy),
            'age_diff': args.age_diff,
        },
        'endogamy_inflation_warning': endogamy_warning,
        'endogamy_reasons': endogamy_reasons,
        'special_notes': special_notes,
        'forensic_flags': flags,
        'candidate_count': len(candidates),
        'candidates': candidates,
        'gps_rule': (
            'Autosomal cM ranges generate hypotheses only. Confirm biological vs. adoptive/half/double relationships '
            'with Shared Match clustering, chromosome triangulation where available, and primary documentary records.'
        ),
    }


# =============================================================================
# 2. Dana Leeds Method Clustering (70-400 cM)
# =============================================================================
SYNTHETIC_LEEDS_DEMO: list[dict[str, Any]] = [
    # Excluded >400 cM close relatives
    {'id': 'M01', 'cm': 865.0, 'shared_with': ['M03', 'M04', 'M07', 'M08'], 'known_surname': 'Cuthbertson (1C - too close)'},
    {'id': 'M02', 'cm': 445.0, 'shared_with': ['M10', 'M11'], 'known_surname': 'Napolitano (1C1R - too close)'},
    # Cluster A: Paternal Grandfather line (Cuthbertson / Fife)
    {'id': 'M03', 'cm': 285.0, 'shared_with': ['M04', 'M05', 'M06'], 'known_surname': 'Cuthbertson'},
    {'id': 'M04', 'cm': 210.0, 'shared_with': ['M03', 'M05'], 'known_surname': 'Fife'},
    {'id': 'M05', 'cm': 142.0, 'shared_with': ['M03', 'M04', 'M06'], 'known_surname': 'Cuthbertson'},
    {'id': 'M06', 'cm': 96.0, 'shared_with': ['M03', 'M05'], 'known_surname': 'Unknown'},
    # Cluster B: Paternal Grandmother line (Barton / Graham) + bridge M09 (double cousin / sibling marriage)
    {'id': 'M07', 'cm': 248.0, 'shared_with': ['M08', 'M09'], 'known_surname': 'Barton'},
    {'id': 'M08', 'cm': 174.0, 'shared_with': ['M07', 'M09'], 'known_surname': 'Graham'},
    {'id': 'M09', 'cm': 158.0, 'shared_with': ['M03', 'M04', 'M07', 'M08'], 'known_surname': 'Barton-Fife (2-Line)'},
    # Cluster C: Maternal Grandfather line (Napolitano / Francia)
    {'id': 'M10', 'cm': 312.0, 'shared_with': ['M11', 'M12'], 'known_surname': 'Napolitano'},
    {'id': 'M11', 'cm': 195.0, 'shared_with': ['M10', 'M12'], 'known_surname': 'Francia'},
    {'id': 'M12', 'cm': 118.0, 'shared_with': ['M10', 'M11'], 'known_surname': 'Unknown'},
    # Cluster D: Maternal Grandmother line (Trapani / Calderaro)
    {'id': 'M13', 'cm': 230.0, 'shared_with': ['M14', 'M15'], 'known_surname': 'Trapani'},
    {'id': 'M14', 'cm': 134.0, 'shared_with': ['M13', 'M15'], 'known_surname': 'Calderaro'},
    {'id': 'M15', 'cm': 84.0, 'shared_with': ['M13', 'M14'], 'known_surname': 'Trapani'},
    # Excluded <70 cM distant matches
    {'id': 'M16', 'cm': 52.0, 'shared_with': ['M03'], 'known_surname': 'Cuthbertson (too distant)'},
    {'id': 'M17', 'cm': 34.0, 'shared_with': ['M13'], 'known_surname': 'Trapani (too distant)'},
]


def _col_label(idx: int) -> str:
    """Convert 0-based index to Excel-style column label: A..Z, AA.."""
    label = ''
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        label = chr(65 + rem) + label
    return label


def cmd_leeds_cluster(args: argparse.Namespace) -> dict[str, Any]:
    min_cm = float(args.min_cm)
    max_cm = float(args.max_cm)
    if min_cm < 0 or max_cm <= min_cm:
        raise ValueError('--min-cm must be >= 0 and strictly less than --max-cm.')

    if args.demo:
        raw_matches = SYNTHETIC_LEEDS_DEMO
        source_mode = 'synthetic_demo'
    else:
        with open(args.input, 'r', encoding='utf-8') as fh:
            loaded = json.load(fh)
        if isinstance(loaded, dict) and isinstance(loaded.get('matches'), list):
            raw_matches = loaded['matches']
        elif isinstance(loaded, list):
            raw_matches = loaded
        else:
            raise ValueError('Input JSON must be a list of match objects or {"matches": [...]}.')
        source_mode = f'file:{args.input}'

    # Validate & normalize
    normalized: dict[str, dict[str, Any]] = {}
    for idx, item in enumerate(raw_matches):
        if not isinstance(item, dict):
            raise ValueError(f'Match at index {idx} is not a JSON object.')
        mid = str(item.get('id', '')).strip()
        if not mid:
            raise ValueError(f'Match at index {idx} is missing required "id".')
        if mid in normalized:
            raise ValueError(f'Duplicate match id: {mid}')
        cm_val = float(item['cm'])
        shared_raw = item.get('shared_with') or []
        if not isinstance(shared_raw, list):
            raise ValueError(f'Match {mid} "shared_with" must be a list.')
        normalized[mid] = {
            'id': mid,
            'cm': cm_val,
            'shared_with_raw': [str(x).strip() for x in shared_raw if str(x).strip() and str(x).strip() != mid],
            'known_surname': str(item.get('known_surname') or '').strip(),
        }

    excluded_close: list[dict[str, Any]] = []
    excluded_distant: list[dict[str, Any]] = []
    eligible: dict[str, dict[str, Any]] = {}

    for mid, m in normalized.items():
        if m['cm'] > max_cm:
            excluded_close.append({
                'id': mid,
                'cm': m['cm'],
                'known_surname': m['known_surname'],
                'reason': f'Exceeds --max-cm ({max_cm:.1f} cM); close relatives bridge multiple grandparent clusters.',
            })
        elif m['cm'] < min_cm:
            excluded_distant.append({
                'id': mid,
                'cm': m['cm'],
                'known_surname': m['known_surname'],
                'reason': f'Below --min-cm ({min_cm:.1f} cM); stochastic shared-match dropout creates false cluster splits.',
            })
        else:
            eligible[mid] = m

    excluded_close.sort(key=lambda x: (-x['cm'], x['id']))
    excluded_distant.sort(key=lambda x: (-x['cm'], x['id']))

    # Symmetrize adjacency among eligible matches
    adj: dict[str, set[str]] = {mid: set() for mid in eligible}
    symmetrized_links = 0
    for mid, m in eligible.items():
        for other in m['shared_with_raw']:
            if other in eligible:
                if mid not in eligible[other]['shared_with_raw']:
                    symmetrized_links += 1
                adj[mid].add(other)
                adj[other].add(mid)

    # Sort eligible matches by cM descending, id ascending
    ordered_ids = sorted(eligible.keys(), key=lambda mid: (-eligible[mid]['cm'], mid))

    # Deterministic Dana Leeds iterative column assignment
    clusters: list[dict[str, Any]] = []
    match_clusters: dict[str, list[str]] = {mid: [] for mid in ordered_ids}

    for seed in ordered_ids:
        if match_clusters[seed]:
            continue
        col_name = f'Column {_col_label(len(clusters))}'
        members = [seed] + sorted(adj[seed], key=lambda x: (-eligible[x]['cm'], x))
        for member in members:
            if col_name not in match_clusters[member]:
                match_clusters[member].append(col_name)
        surnames = sorted({
            eligible[m]['known_surname']
            for m in members
            if eligible[m]['known_surname'] and 'Unknown' not in eligible[m]['known_surname']
        })
        clusters.append({
            'cluster': col_name,
            'seed_match_id': seed,
            'seed_cm': eligible[seed]['cm'],
            'member_count': len(members),
            'members': members,
            'observed_surnames': surnames,
        })

    # Overlap & Endogamy Hairball Diagnostics
    overlap_matches: list[dict[str, Any]] = []
    gt2_bridge_count = 0
    ge2_bridge_count = 0
    for mid in ordered_ids:
        cols = match_clusters[mid]
        if len(cols) >= 2:
            ge2_bridge_count += 1
            is_gt2 = len(cols) > 2
            if is_gt2:
                gt2_bridge_count += 1
            overlap_matches.append({
                'id': mid,
                'cm': eligible[mid]['cm'],
                'known_surname': eligible[mid]['known_surname'],
                'clusters': cols,
                'cluster_count': len(cols),
                'interpretation': (
                    'Bridges >2 clusters (endogamy/pedigree-collapse or shared-match noise)'
                    if is_gt2
                    else 'Bridges 2 clusters (check Double Cousin, Half-Sibling of an ancestor, or sub-cluster of same grandparent line)'
                ),
            })

    total_eligible = len(ordered_ids)
    pct_gt2 = round((gt2_bridge_count / total_eligible) * 100.0, 2) if total_eligible > 0 else 0.0
    pct_ge2 = round((ge2_bridge_count / total_eligible) * 100.0, 2) if total_eligible > 0 else 0.0
    endogamy_hairball = pct_gt2 > 40.0

    # Pairwise cluster overlap check (potential sub-clusters of the same grandparent line)
    subcluster_merges: list[dict[str, Any]] = []
    for i in range(len(clusters)):
        for j in range(i + 1, len(clusters)):
            set_i = set(clusters[i]['members'])
            set_j = set(clusters[j]['members'])
            inter = sorted(set_i & set_j)
            if inter:
                min_size = min(len(set_i), len(set_j))
                overlap_ratio = len(inter) / min_size if min_size else 0.0
                if overlap_ratio >= 0.50:
                    subcluster_merges.append({
                        'clusters': [clusters[i]['cluster'], clusters[j]['cluster']],
                        'shared_members': inter,
                        'overlap_ratio_of_smaller': round(overlap_ratio, 3),
                        'note': 'High overlap (>=50%): likely two branches of the SAME grandparent couple rather than separate grandparents.',
                    })

    # Build Markdown & ASCII cluster matrices
    col_names = [c['cluster'] for c in clusters]
    short_cols = [_col_label(i) for i in range(len(clusters))]

    md_header = '| Match ID | cM | Known Surname | ' + ' | '.join(short_cols) + ' | Notes |'
    md_sep = '|---|---:|---|' + '|'.join([':---:' for _ in short_cols]) + '|---|'
    md_rows = [md_header, md_sep]

    id_w = max([len('Match')] + [len(mid) for mid in ordered_ids])
    sur_w = max([len('Surname')] + [len(eligible[mid]['known_surname'] or '-') for mid in ordered_ids])
    sur_w = min(sur_w, 28)
    ascii_head = f"{'Match':<{id_w}}  {'cM':>6}  {'Surname':<{sur_w}}  " + ' '.join(f'{sc:^3}' for sc in short_cols) + '  Flags'
    ascii_rows = [ascii_head, '-' * len(ascii_head)]

    for mid in ordered_ids:
        m = eligible[mid]
        cols = set(match_clusters[mid])
        surname_disp = (m['known_surname'] or '-')[:28]
        marks = ['X' if cn in cols else '.' for cn in col_names]
        note = ''
        if len(cols) > 2:
            note = 'BRIDGE >2 CLUSTERS'
        elif len(cols) == 2:
            note = '2-cluster overlap'
        md_rows.append(
            f"| {mid} | {m['cm']:.1f} | {surname_disp} | " + ' | '.join(marks) + f' | {note} |'
        )
        ascii_rows.append(
            f"{mid:<{id_w}}  {m['cm']:>6.1f}  {surname_disp:<{sur_w}}  " + ' '.join(f'{mk:^3}' for mk in marks) + (f'  {note}' if note else '')
        )

    warnings: list[str] = []
    if endogamy_hairball:
        warnings.append(
            f'ENDOGAMY HAIRBALL DETECTED: {pct_gt2:.1f}% ({gt2_bridge_count}/{total_eligible}) of eligible matches '
            'bridge >2 clusters (threshold >40%). Raise --min-cm to 100-150 cM, filter by longest segment >=15 cM, '
            'or separate maternal/paternal sides first (e.g., phased parent kit or SideView).'
        )
    if len(clusters) > 4 and not endogamy_hairball:
        warnings.append(
            f'Detected {len(clusters)} clusters (>4 grandparent lines). Extra columns often represent sub-branches of a '
            'grandparent couple where distant cousins missed one seed match, OR pedigree collapse / half-grandparent lines.'
        )

    return {
        'tool': 'leeds-cluster (Dana Leeds Method Deterministic Engine)',
        'status': 'VERIFIED_DETERMINISTIC_CLUSTERING',
        'is_synthetic_demo': bool(args.demo),
        'demo_notice': (
            'SYNTHETIC DEMO DATASET — fictional anonymized matches for testing the Dana Leeds Method.'
            if args.demo else None
        ),
        'source': source_mode,
        'parameters': {
            'min_cm': min_cm,
            'max_cm': max_cm,
        },
        'summary': {
            'total_input_matches': len(normalized),
            'eligible_matches': total_eligible,
            'excluded_close_gt_max_cm': len(excluded_close),
            'excluded_distant_lt_min_cm': len(excluded_distant),
            'cluster_count': len(clusters),
            'symmetrized_links_added': symmetrized_links,
            'matches_in_ge_2_clusters': ge2_bridge_count,
            'pct_in_ge_2_clusters': pct_ge2,
            'matches_bridging_gt_2_clusters': gt2_bridge_count,
            'pct_bridging_gt_2_clusters': pct_gt2,
            'endogamy_hairball_detected': endogamy_hairball,
        },
        'warnings': warnings,
        'clusters': clusters,
        'subcluster_merge_candidates': subcluster_merges,
        'multi_cluster_overlaps': overlap_matches,
        'excluded_close_relatives': excluded_close,
        'excluded_distant_matches': excluded_distant,
        'cluster_matrix_markdown': '\n'.join(md_rows),
        'cluster_matrix_ascii': '\n'.join(ascii_rows),
    }


# =============================================================================
# 3. X-DNA Inheritance Filter (No Two Consecutive Males)
# =============================================================================
def _ahnentafel_path_info(ahn: int, tester_sex: str) -> dict[str, Any]:
    if ahn < 1:
        raise ValueError('Ahnentafel number must be >= 1.')
    chain: list[int] = []
    cur = ahn
    while cur >= 1:
        chain.append(cur)
        if cur == 1:
            break
        cur //= 2

    # chain goes from ancestor (ahn) down to tester (1)
    sexes = [
        tester_sex if num == 1 else ('M' if num % 2 == 0 else 'F')
        for num in chain
    ]

    # Build genealogical path label (e.g., M -> F -> M)
    rel_tokens: list[str] = []
    for num in reversed(chain[:-1]):
        rel_tokens.append('Father' if num % 2 == 0 else 'Mother')
    rel_desc = 'Self' if ahn == 1 else "'s ".join(rel_tokens)
    short_code = 'Self' if ahn == 1 else ''.join('F' if num % 2 == 0 else 'M' for num in reversed(chain[:-1]))

    # Check consecutive males rule from ancestor -> tester
    blocked_at: dict[str, Any] | None = None
    for idx in range(len(chain) - 1):
        parent_num, parent_sex = chain[idx], sexes[idx]
        child_num, child_sex = chain[idx + 1], sexes[idx + 1]
        if parent_sex == 'M' and child_sex == 'M':
            blocked_at = {
                'from_ahnentafel': parent_num,
                'from_sex': 'M',
                'to_ahnentafel': child_num,
                'to_sex': 'M',
                'reason': f'Male #{parent_num} passes Y chromosome (not X) to son #{child_num}.',
            }
            break

    eligible = blocked_at is None
    path_nodes = [
        {'ahnentafel': num, 'sex': sx}
        for num, sx in zip(chain, sexes)
    ]

    return {
        'ahnentafel': ahn,
        'generation': ahn.bit_length(),
        'ancestor_sex': sexes[0],
        'relationship_code': short_code,
        'relationship_description': rel_desc,
        'x_dna_eligible': eligible,
        'transmission_path_to_tester': path_nodes,
        'blocked_link': blocked_at,
    }


def cmd_xdna_filter(args: argparse.Namespace) -> dict[str, Any]:
    raw_sex = args.sex.strip().upper()
    if raw_sex in ('M', 'MALE'):
        tester_sex = 'M'
    elif raw_sex in ('F', 'FEMALE'):
        tester_sex = 'F'
    else:
        raise ValueError('--sex must be M or F.')

    generations = int(args.generations)
    if generations < 1 or generations > 12:
        raise ValueError('--generations must be between 1 and 12 (to prevent combinatorial explosion).')

    by_generation: list[dict[str, Any]] = []
    eligible_slots: list[dict[str, Any]] = []
    total_ancestors = 0
    total_eligible_ancestors = 0

    for gen in range(1, generations + 1):
        start = 1 << (gen - 1)
        end = (1 << gen) - 1
        gen_eligible: list[dict[str, Any]] = []
        gen_ineligible_ids: list[int] = []

        for ahn in range(start, end + 1):
            info = _ahnentafel_path_info(ahn, tester_sex)
            if info['x_dna_eligible']:
                gen_eligible.append(info)
                if gen >= 2:
                    eligible_slots.append(info)
            else:
                gen_ineligible_ids.append(ahn)

        slot_count = end - start + 1
        elig_count = len(gen_eligible)
        elim_pct = round(((slot_count - elig_count) / slot_count) * 100.0, 2)
        if gen >= 2:
            total_ancestors += slot_count
            total_eligible_ancestors += elig_count

        by_generation.append({
            'generation': gen,
            'ahnentafel_range': [start, end],
            'total_slots': slot_count,
            'eligible_count': elig_count,
            'eliminated_count': slot_count - elig_count,
            'elimination_pct': elim_pct,
            'eligible_ahnentafel_numbers': [x['ahnentafel'] for x in gen_eligible],
            'eligible_codes': [x['relationship_code'] for x in gen_eligible],
            'ineligible_ahnentafel_numbers': gen_ineligible_ids,
        })

    overall_elim_pct = (
        round(((total_ancestors - total_eligible_ancestors) / total_ancestors) * 100.0, 2)
        if total_ancestors > 0 else 0.0
    )

    ahn_check = None
    if args.ahnentafel is not None:
        ahn_check = _ahnentafel_path_info(int(args.ahnentafel), tester_sex)
        if ahn_check['x_dna_eligible']:
            ahn_check['verdict'] = (
                f"ELIGIBLE: Ancestor #{ahn_check['ahnentafel']} ({ahn_check['relationship_description']} / "
                f"{ahn_check['relationship_code']}) CAN pass X-DNA to a {tester_sex} tester (no consecutive males in path)."
            )
        else:
            blk = ahn_check['blocked_link']
            ahn_check['verdict'] = (
                f"IMPOSSIBLE (barring pedigree collapse): Ancestor #{ahn_check['ahnentafel']} "
                f"({ahn_check['relationship_description']} / {ahn_check['relationship_code']}) CANNOT pass X-DNA to a "
                f"{tester_sex} tester — transmission breaks at {blk['from_ahnentafel']}(M) -> {blk['to_ahnentafel']}(M)."
            )

    return {
        'tool': 'xdna-filter (Exact X-Chromosome Inheritance Engine)',
        'status': 'VERIFIED_BIOLOGICAL_INHERITANCE',
        'inputs': {
            'tester_sex': tester_sex,
            'generations': generations,
            'ahnentafel_query': args.ahnentafel,
        },
        'biological_rules': [
            'No two consecutive males can transmit an X chromosome (fathers pass Y, never X, to sons).',
            'A male tester (XY) inherits his single X chromosome exclusively from his mother (#3) — eliminating 100% of his paternal tree (#2 and all descendants of #2, barring pedigree collapse).',
            'A female tester (XX) inherits one X from her father (#2, who received his X intact from #5) and one X from her mother (#3).',
            'Caveat: Eligibility indicates POSSIBLE X-DNA contribution; because X recombination can bypass an eligible ancestor, absence of X-DNA does NOT disprove descent.',
        ],
        'overall_ancestor_summary_gen2_to_max': {
            'total_ancestor_slots': total_ancestors,
            'eligible_ancestor_slots': total_eligible_ancestors,
            'eliminated_ancestor_slots': total_ancestors - total_eligible_ancestors,
            'elimination_pct': overall_elim_pct,
        },
        'specific_ahnentafel_check': ahn_check,
        'by_generation': by_generation,
        'eligible_ancestor_details': eligible_slots,
    }


# =============================================================================
# 4. WATO & Genetic Genealogy Research Plan + Mandatory Firewalls
# =============================================================================
SCENARIO_DETAILS: dict[str, dict[str, Any]] = {
    'unknown-parent': {
        'goal': 'Identify an unknown biological father or mother (e.g., NPE, sperm donor, or single-parent birth record).',
        'priority_tests': [
            'Test at AncestryDNA first (largest database), then upload raw DNA to MyHeritage, FTDNA, and GEDmatch; test 23andMe if Ancestry yields few close matches.',
            'If unknown parent is the biological FATHER and tester is male (or has a full brother): run FTDNA Y-37 / Big Y-700 immediately to narrow paternal surname cluster.',
            'If unknown parent is the biological MOTHER: run mtDNA Full Sequence (corroborative only) and prioritize X-DNA matches for male testers.',
        ],
        'wato_setup': (
            'Isolate the unknown parent\'s two grandparent clusters via Dana Leeds (70-400 cM). Build mirror trees to locate the '
            'MRCA couple for Cluster A and Cluster B, find where a descendant of Cluster A married a descendant of Cluster B, '
            'and score their children/grandchildren in DNA Painter WATO.'
        ),
    },
    'unknown-grandparent': {
        'goal': 'Identify one unknown biological grandparent (parent was adopted, NPE, or missing father on birth certificate).',
        'priority_tests': [
            'CRITICAL: Test the tester\'s PARENT (or parent\'s full siblings) if living — each generation back doubles target cM and cuts noise by 50%!',
            'Build a 4-cluster Dana Leeds matrix (or 2-cluster matrix on the tested parent\'s kit) to isolate the exact missing grandparent line.',
        ],
        'wato_setup': (
            'Once the unknown grandparent\'s cluster yields 3+ independent matches (ideally 70-400 cM) sharing a known MRCA couple, '
            'enter them into WATO keeping parent/child/sibling dependencies un-double-counted.'
        ),
    },
    'adoptee': {
        'goal': 'Reconstruct both biological parents and four biological grandparents from zero family-tree knowledge.',
        'priority_tests': [
            'Test AncestryDNA + 23andMe, and upload raw data to GEDmatch, FamilyTreeDNA, and MyHeritage.',
            'Request non-identifying information (NII) and original birth certificate (OBC) eligibility under state/provincial open-records laws in parallel with DNA clustering.',
            'If male (or with biological brother): Y-DNA + autosomal clustering rapidly splits paternal vs. maternal sides.',
        ],
        'wato_setup': (
            'Execute Dana Leeds (70-400 cM) to separate the 4 grandparent lines (or use AncestryDNA maternal/paternal side-splitting). '
            'Build mirror trees for the two parents independently; look for a marriage uniting a Cluster A family with a Cluster B family '
            'in the birth city/year window.'
        ),
    },
    'npe': {
        'goal': 'Resolve Misattributed Parentage Event (NPE) discovered via unexpected DNA matches or missing expected surname lines.',
        'priority_tests': [
            'Confirm NPE mathematically first: check Shared cM against expected half-siblings/full-siblings/aunts/uncles, and verify whether expected ancestral surname matches appear at ALL in the match list.',
            'Check whether the NPE occurred in the tester\'s generation (parent mismatch) or a grandparent\'s generation by testing living parents/aunts/uncles.',
        ],
        'wato_setup': (
            'Quarantine the unexpected match cluster, build a private unlinked mirror tree, and run WATO on independent matches '
            'before drawing any conclusions about living individuals.'
        ),
    },
    'brick-wall': {
        'goal': 'Break a 19th- or 18th-century genealogical brick wall (4C-6C / 2nd-4th great-grandparent level) where paper records end or burned.',
        'priority_tests': [
            'Test the OLDEST living generation in the target line (great-aunts/uncles, grandparents) before they pass — every generation closer doubles autosomal survival.',
            'For direct patrilineal brick walls (e.g., burned county / Ulster-Scots / surname switch): Big Y-700 SNP testing + Y-DNA surname project matching outperforms autosomal DNA beyond 5-6 generations.',
            'Use chromosome triangulation (GEDmatch, MyHeritage, FTDNA, 23andMe) to verify small 10-30 cM segments descend from one specific ancestral couple.',
        ],
        'wato_setup': (
            'At 3rd-5th cousin distance (<70 cM), standard Leeds clustering breaks down. Group descendants of known sibling collateral lines '
            '(FAN-club / target-testing) and test competing ancestor hypotheses in WATO Plus or triangulated segment maps.'
        ),
    },
}


def cmd_wato_plan(args: argparse.Namespace) -> dict[str, Any]:
    scenario = args.scenario
    if scenario not in SCENARIO_DETAILS:
        raise ValueError(f'Unknown scenario: {scenario}')
    spec = SCENARIO_DETAILS[scenario]

    stages = [
        {
            'stage': 1,
            'name': 'Autosomal Testing & Oldest-Generation Prioritization',
            'actions': spec['priority_tests'],
        },
        {
            'stage': 2,
            'name': 'Autosomal Clustering & Segment Screening',
            'actions': [
                'Run `leeds-cluster` on 70-400 cM matches to separate grandparent clusters.',
                'Run `cm-relationship` on close/ambiguous matches to check HIR/FIR, Half vs. Full, Double Cousin, and endogamy inflation.',
                'Screenshot key matches, trees, and shared-match lists immediately (living users may privatize kits later).',
            ],
        },
        {
            'stage': 3,
            'name': 'Mirror Trees & MRCA Triangulation',
            'actions': [
                'Build PRIVATE, UNLINKED research trees for each cluster\'s highest-cM matches (4-6 generations back) using primary vital/census/probate records.',
                'Identify Most Recent Common Ancestor (MRCA) couples connecting multiple matches inside each cluster.',
            ],
        },
        {
            'stage': 4,
            'name': 'WATO (What Are The Odds?) Hypothesis Scoring',
            'actions': [
                spec['wato_setup'],
                'Include at least 3 independent match lines where possible; avoid entering closely related siblings/parent-child pairs as independent data points without WATO tree-structure adjustment.',
                'Evaluate odds ratios relative to competing siblings/cousins in the MRCA tree (never treat a single high score as proof without checking negative controls).',
            ],
        },
        {
            'stage': 5,
            'name': 'Y-DNA, mtDNA & X-DNA Tiebreakers',
            'actions': [
                'X-DNA (`xdna-filter`): Eliminates male-to-male transmission lines; use only as a positive inclusion filter when segments are >=10 cM and outside known pile-up regions.',
                'Y-DNA (STR Y-37/Y-111 vs. Big Y-700 SNP): Resolves direct patrilineal line ONLY (1 of 2^g ancestors). Y-STRs give fast surname screening (~1750-1900 CE); Big Y-700 SNPs pinpoint branching times (~100-150 years per SNP) and expose NPEs/adoptions.',
                'mtDNA (Full Sequence HVR1+HVR2+Coding): Traces direct matrilineal line ONLY (1 of 2^g ancestors). Mutates slowly — identical HVR1/full-mtDNA matches can share an ancestor 500-2,000+ years ago; use only to falsify or corroborate documented matrilineal hypotheses.',
            ],
        },
        {
            'stage': 6,
            'name': 'Documentary Genealogical Proof Standard (GPS) Verification',
            'actions': [
                'Confirm geographic and chronological overlap (birth, census, city directories, military draft, probate, obituaries) for the DNA-predicted biological parents.',
                'Cross-verify with primary civil/church records before assigning Grade A (Direct Proof); tag DNA-only inferences honestly until corroborated.',
            ],
        },
    ]

    endogamy_protocol = None
    if args.endogamy:
        endogamy_protocol = {
            'active': True,
            'populations_affected': [
                'Ashkenazi Jewish',
                'Acadian / Cajun',
                'Puerto Rican / Colonial Caribbean & Canary Islander',
                'Appalachian / Colonial Virginia & New England isolates',
                'Polynesian / Small Island / Amish & Mennonite populations',
            ],
            'critical_warnings': [
                'Standard WATO odds and Shared cM totals BREAK DOWN under endogamy because matches accumulate many small IBD segments across multiple ancient paths.',
                'Distinguish Pedigree Collapse (one recent cousin marriage inside an otherwise outbred family -> inflates a few specific lines) from Population Endogamy (centuries of shared community ancestry -> inflates total cM across almost all matches).',
            ],
            'required_mitigations': [
                'Raise Leeds clustering floor from 70 cM to 100-150+ cM, or cluster using ONLY longest segment >=15-20 cM.',
                'Use phased parent kits or AncestryDNA SideView to split maternal vs. paternal matches before clustering.',
                'Inspect chromosome browsers (GEDmatch/MyHeritage/FTDNA/23andMe) to discard matches built solely out of 7-12 cM pile-up fragments.',
                'In WATO, down-weight or exclude endogamous background matches unless backed by a single large >=20-30 cM segment.',
            ],
        }

    return {
        'tool': 'wato-plan (Genetic Genealogy Hypothesis & Privacy Protocol)',
        'status': 'VERIFIED_METHODOLOGY_PLAN',
        'inputs': {
            'scenario': scenario,
            'endogamy_mode': bool(args.endogamy),
        },
        'scenario_goal': spec['goal'],
        'research_stages': stages,
        'endogamy_and_pedigree_collapse_protocol': endogamy_protocol,
        'mandatory_firewalls': {
            'npe_and_living_match_privacy_firewall': {
                'zero_doxxing_rule': (
                    'NEVER publish, share, or export living DNA matches\' names, usernames, kit numbers, or family-tree PII '
                    'into public trees, public reports, or AI prompts.'
                ),
                'trauma_informed_contact_rules': [
                    '1. Screenshot and archive match evidence privately BEFORE sending any message (kits are often hidden or deleted after unexpected contact).',
                    '2. NEVER cold-message a living match claiming parentage, adoption, or an NPE ("I think your father is my bio dad") without documentary corroboration and careful preparation.',
                    '3. Open with neutral, non-accusatory genealogy inquiries (shared ancestral county/surname) or consult an experienced search angel / mediator for sensitive NPE outreach.',
                    '4. Respect the emotional impact on adoptees, donor-conceived individuals, birth parents, and raised families; accept declined contact gracefully.',
                ],
            },
            'ethnicity_and_tribal_enrollment_anti_myth_firewall': {
                'ethnicity_estimates_not_proof': (
                    'Commercial Ethnicity / Ancestry Composition estimates are statistical comparisons against modern reference panels — '
                    'NOT genealogical proof. They cannot prove a specific ancestor, distinguish adjacent European populations reliably '
                    '(e.g., British vs. German vs. French), or validate family lore.'
                ),
                'indigenous_sovereignty_and_enrollment_rule': (
                    'Commercial autosomal, Y-DNA, or mtDNA tests CANNOT enroll anyone into a federally recognized Tribe or sovereign Indigenous nation. '
                    'Tribal citizenship is governed exclusively by each nation\'s own laws, treaties, and documented historical rolls (e.g., Dawes Rolls, Baker Roll, BIA Indian Census Rolls) — never by DNA ethnicity percentages.'
                ),
                'polygenic_score_and_population_atlas_firewall': (
                    'NEVER cite population-level polygenic score (PGS) atlases or cross-population trait/IQ/educational-attainment PGS rankings as genealogical evidence. '
                    'Population PGS averages have the wrong unit of analysis (group aggregates != individual kinships), suffer severe cross-population portability decay from LD/allele-frequency/environmental confounding, and provide ZERO genealogical proof.'
                ),
            },
        },
        'documented_external_tools': [
            {
                'name': 'YFull YTree JSON (LIVE in yfull-lookup)',
                'url': 'https://raw.githubusercontent.com/YFullTeam/YTree/master/current_tree.json',
                'status': 'LIVE_API_VERIFIED (open JSON phylogenetic tree with formed/TMRCA ages & 95% CIs)',
            },
            {
                'name': 'Poseidon Community Archive & AADR Ancient DNA (LIVE Zenodo search in ancient-dna-search)',
                'url': 'https://github.com/poseidon-framework/community-archive',
                'status': 'LIVE_API_VERIFIED (open ancient burial coordinates & Y/mtDNA haplogroups for deep-time context only)',
            },
            {
                'name': 'PhyloTree / HaploGrep mtDNA Reference',
                'url': 'https://github.com/seppinho/haplogrep-cmd',
                'status': 'DOCUMENTED (open mtDNA phylogeny & haplogroup classifier)',
            },
            {
                'name': 'DNA Painter — Shared cM Project v4 & WATO',
                'url': 'https://dnapainter.com/',
                'status': 'DOCUMENTED (interactive web tools; no scraping/bypass)',
            },
            {
                'name': 'GEDmatch',
                'url': 'https://www.gedmatch.com/',
                'status': 'DOCUMENTED (login required; Tier 1 clustering, one-to-one HIR/FIR, chromosome browser)',
            },
            {
                'name': 'ISOGG Wiki & Y-DNA Haplogroup Tree',
                'url': 'https://isogg.org/wiki/Wiki_Welcome_Page',
                'status': 'DOCUMENTED (public genetic genealogy standards & definitions)',
            },
            {
                'name': 'AncestryDNA / 23andMe / MyHeritage / FamilyTreeDNA',
                'url': 'https://www.familytreedna.com/',
                'status': 'DOCUMENTED (authenticated testing platforms; NEVER scrape or bypass login walls)',
            },
        ],
    }


# =============================================================================
# 5. LIVE YFull YTree JSON Lookup (yfull-lookup)
# =============================================================================
YFULL_TREE_URL = 'https://raw.githubusercontent.com/YFullTeam/YTree/master/current_tree.json'
HTTP_HEADERS = {'User-Agent': 'GenealogyAgentSkills/1.0 (https://github.com/ItIsCuthNotCup/genealogy-agent-skills)'}


def _load_yfull_tree(refresh: bool = False) -> tuple[dict[str, Any], str]:
    cache_path = os.path.join(tempfile.gettempdir(), 'yfull_current_tree_cache.json')
    if not refresh and os.path.exists(cache_path) and (time.time() - os.path.getmtime(cache_path)) < 86400:
        with open(cache_path, encoding='utf-8') as fh:
            return json.load(fh), 'cache_24h'
    req = urllib.request.Request(YFULL_TREE_URL, headers=HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read().decode('utf-8', errors='replace')
    data = json.loads(raw)
    try:
        with open(cache_path, 'w', encoding='utf-8') as fh:
            fh.write(raw)
    except OSError:
        pass
    return data, 'live_github_raw'


def _ybp_to_calendar(ybp: Any) -> str | None:
    try:
        val = int(ybp)
    except (TypeError, ValueError):
        return None
    year = 1950 - val
    return f'{year} CE' if year > 0 else f'{abs(year) + 1} BCE'


def cmd_yfull_lookup(args: argparse.Namespace) -> dict[str, Any]:
    tree, source_mode = _load_yfull_tree(refresh=bool(args.refresh))
    query = (args.haplogroup or args.snp or '').strip().upper()
    if not query:
        raise ValueError('Provide --haplogroup or --snp')
    search_by = 'haplogroup' if args.haplogroup else 'snp'

    matches: list[dict[str, Any]] = []

    def walk(node: dict[str, Any], path: list[str]) -> None:
        nid = str(node.get('id') or '')
        cur_path = path + ([nid] if nid else [])
        snps_raw = str(node.get('snps') or '')
        snp_tokens = [s.strip().upper() for s in snps_raw.replace('/', ',').split(',') if s.strip()]
        hit = False
        if search_by == 'haplogroup':
            if nid.upper() == query or (query.startswith(('R-', 'I-', 'J-', 'E-', 'G-', 'N-', 'Q-', 'O-', 'C-', 'T-', 'L-', 'H-', 'D-', 'A-', 'B-')) and nid.upper() == query):
                hit = True
        else:
            if query in snp_tokens or nid.upper().endswith('-' + query):
                hit = True

        if hit:
            tmrca = node.get('tmrca')
            formed = node.get('formed')
            try:
                tmrca_int = int(tmrca) if tmrca is not None else None
            except (TypeError, ValueError):
                tmrca_int = None
            if tmrca_int is None:
                era_note = 'TMRCA not yet estimated; check downstream Big Y-700 / YFull samples.'
            elif tmrca_int <= 800:
                era_note = 'GENEALOGICAL SURNAME ERA (<=800 ybp): Directly actionable for surname-project & documentary paper-trail triangulation.'
            elif tmrca_int <= 2000:
                era_note = 'MEDIEVAL / ANTIQUITY ERA (800-2000 ybp): Defines deep clan/regional lineage; requires downstream private SNPs to resolve post-1500 ancestors.'
            else:
                era_note = 'PREHISTORIC ERA (>2000 ybp): Deep population-history clade only — CANNOT prove a historical surname or family link by itself.'

            matches.append({
                'clade_id': nid,
                'lineage_path': cur_path,
                'defining_snps_preview': snp_tokens[:25],
                'total_defining_snps': len(snp_tokens),
                'formed_ybp': formed,
                'formed_approx': _ybp_to_calendar(formed),
                'tmrca_ybp': tmrca,
                'tmrca_approx': _ybp_to_calendar(tmrca),
                'tmrca_ci95_low_ybp': node.get('tmrcalowage'),
                'tmrca_ci95_high_ybp': node.get('tmrcahighage'),
                'immediate_subclades': [c.get('id') for c in (node.get('children') or []) if c.get('id')][:20],
                'subclade_count': len(node.get('children') or []),
                'genealogical_era_interpretation': era_note,
            })
        for child in node.get('children') or []:
            if len(matches) < args.limit:
                walk(child, cur_path)

    walk(tree, [])
    return {
        'tool': 'yfull-lookup',
        'status': 'LIVE_API_VERIFIED',
        'source_url': YFULL_TREE_URL,
        'source_mode': source_mode,
        'query': query,
        'search_by': search_by,
        'match_count': len(matches),
        'matches': matches,
        'scope_warning': 'Y-DNA traces ONLY the single direct patrilineal line (1 of 2^g ancestors). Always verify post-1500 ancestry with documentary records.',
    }


# =============================================================================
# 6. LIVE Ancient DNA Open Archive Search (ancient-dna-search)
# =============================================================================
def cmd_ancient_dna_search(args: argparse.Namespace) -> dict[str, Any]:
    q = f'({args.query}) AND ("ancient DNA" OR aDNA OR Poseidon OR AADR OR haplogroup)'
    params = urllib.parse.urlencode({'q': q, 'size': str(min(max(1, args.limit), 20)), 'sort': 'bestmatch'})
    url = f'https://zenodo.org/api/records?{params}'
    req = urllib.request.Request(url, headers=HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode('utf-8', errors='replace'))

    hits = []
    for rec in (payload.get('hits') or {}).get('hits') or []:
        meta = rec.get('metadata') or {}
        hits.append({
            'record_id': rec.get('id'),
            'title': meta.get('title'),
            'publication_date': meta.get('publication_date'),
            'doi': rec.get('doi'),
            'license': (meta.get('license') or {}).get('id'),
            'url': (rec.get('links') or {}).get('self_html') or f"https://zenodo.org/records/{rec.get('id')}",
            'creators': [c.get('name') for c in (meta.get('creators') or [])[:4]],
        })

    return {
        'tool': 'ancient-dna-search',
        'status': 'LIVE_API_VERIFIED',
        'api_endpoint': url,
        'query': args.query,
        'total_hits': (payload.get('hits') or {}).get('total', len(hits)),
        'records': hits,
        'curated_open_references': [
            {
                'name': 'Poseidon Community Ancient DNA Archive (Open GitHub)',
                'url': 'https://github.com/poseidon-framework/community-archive',
                'scope': 'Standardized open packages of published ancient DNA genomes with radiocarbon dates and site coordinates.',
            },
            {
                'name': 'Ancient DNA on the Map (Zenodo 24136690, CC-BY-4.0)',
                'url': 'https://zenodo.org/records/24136690',
                'scope': 'Georeferenced open table of ancient human burials, radiocarbon dates, and published Y-DNA/mtDNA haplogroups.',
            },
            {
                'name': 'PhyloTree / HaploGrep mtDNA Classifier',
                'url': 'https://github.com/seppinho/haplogrep-cmd',
                'scope': 'Canonical open mtDNA haplogroup phylogeny for matrilineal verification.',
            },
        ],
        'genealogical_boundary_warning': (
            'Ancient DNA provides deep archaeological & Bronze/Iron Age migration context (1,000-10,000+ years ago) — '
            'NOT direct documentary proof of post-1500 CE named ancestors. Never cite population PGS atlases as genealogy.'
        ),
    }


# =============================================================================
# 7. Exact Malecot/Wright Pedigree Inbreeding, Implexe & Consanguinity Calculator
#    (pedigree-inbreeding — independent Apache-2.0 implementation inspired by
#     classic Malecot/Wright kinship algorithms and datamoc/genesearch)
# =============================================================================
DEMO_PEDIGREE_GEDCOM = """0 HEAD
1 SOUR SYNTHETIC_DEMO
1 GEDC
2 VERS 5.5.1
0 @I1@ INDI
1 NAME Henri /Lefevre/
1 SEX M
1 BIRT
2 DATE 1752
1 DEAT
2 DATE 1820
0 @I2@ INDI
1 NAME Marie /Dubois/
1 SEX F
1 BIRT
2 DATE 1756
1 DEAT
2 DATE 1825
0 @I3@ INDI
1 NAME Pierre /Lefevre/
1 SEX M
1 BIRT
2 DATE 1778
1 DEAT
2 DATE 1844
0 @I4@ INDI
1 NAME Jeanne /Lefevre/
1 SEX F
1 BIRT
2 DATE 1781
1 DEAT
2 DATE 1850
0 @I5@ INDI
1 NAME Anne /Moreau/
1 SEX F
1 BIRT
2 DATE 1780
1 DEAT
2 DATE 1848
0 @I6@ INDI
1 NAME Louis /Bernard/
1 SEX M
1 BIRT
2 DATE 1779
1 DEAT
2 DATE 1846
0 @I7@ INDI
1 NAME Charles /Lefevre/
1 SEX M
1 BIRT
2 DATE 1805
1 DEAT
2 DATE 1872
0 @I8@ INDI
1 NAME Claire /Bernard/
1 SEX F
1 BIRT
2 DATE 1808
1 DEAT
2 DATE 1879
0 @I9@ INDI
1 NAME Francois /Lefevre/
1 SEX M
1 BIRT
2 DATE 1833
1 DEAT
2 DATE 1901
0 @F1@ FAM
1 HUSB @I1@
1 WIFE @I2@
1 CHIL @I3@
1 CHIL @I4@
0 @F2@ FAM
1 HUSB @I3@
1 WIFE @I5@
1 CHIL @I7@
0 @F3@ FAM
1 HUSB @I6@
1 WIFE @I4@
1 CHIL @I8@
0 @F4@ FAM
1 HUSB @I7@
1 WIFE @I8@
1 CHIL @I9@
0 TRLR
"""


def _parse_pedigree_gedcom(raw_text: str) -> tuple[dict[str, dict[str, Any]], dict[str, list[str]]]:
    import re

    indis: dict[str, dict[str, Any]] = {}
    fams: dict[str, dict[str, Any]] = {}
    cur_kind = None
    cur_id = None
    cur_sub = None
    for line in raw_text.splitlines():
        m = re.match(r'^\s*(\d+)\s+(?:(@[^@]+@)\s+)?([A-Z0-9_]+)(?:\s+(.*))?$', line)
        if not m:
            continue
        lvl, xref, tag, val = int(m.group(1)), m.group(2), m.group(3), (m.group(4) or '').strip()
        if lvl == 0:
            cur_sub = None
            if tag == 'INDI' and xref:
                cur_kind, cur_id = 'INDI', xref
                indis[xref] = {'id': xref, 'name': '', 'sex': '', 'birth_year': None}
            elif tag == 'FAM' and xref:
                cur_kind, cur_id = 'FAM', xref
                fams[xref] = {'parents': [], 'children': []}
            else:
                cur_kind, cur_id = None, None
        elif cur_kind == 'INDI' and cur_id:
            rec = indis[cur_id]
            if lvl == 1:
                cur_sub = tag
                if tag == 'NAME' and not rec['name']:
                    rec['name'] = val.replace('/', '').strip()
                elif tag == 'SEX' and not rec['sex']:
                    rec['sex'] = val.upper()[:1]
            elif lvl == 2 and tag == 'DATE' and cur_sub in ('BIRT', 'CHR', 'BAPM') and rec['birth_year'] is None:
                ym = re.search(r'\b(1\d{3}|20\d{2})\b', val)
                if ym:
                    rec['birth_year'] = int(ym.group(1))
        elif cur_kind == 'FAM' and cur_id:
            if lvl == 1 and tag in ('HUSB', 'WIFE') and val:
                fams[cur_id]['parents'].append(val)
            elif lvl == 1 and tag == 'CHIL' and val:
                fams[cur_id]['children'].append(val)

    parents_map: dict[str, list[str]] = {iid: [] for iid in indis}
    for fam in fams.values():
        valid_pars = [p for p in fam['parents'] if p in indis]
        for ch in fam['children']:
            if ch in indis:
                for p in valid_pars:
                    if p != ch and p not in parents_map[ch] and len(parents_map[ch]) < 2:
                        parents_map[ch].append(p)
    return indis, parents_map


def cmd_pedigree_inbreeding(args: argparse.Namespace) -> dict[str, Any]:
    import math
    from collections import Counter, deque
    from fractions import Fraction

    raw_text = DEMO_PEDIGREE_GEDCOM if args.demo else open(args.file, encoding='utf-8-sig', errors='replace').read()
    indis, raw_parents = _parse_pedigree_gedcom(raw_text)
    if not indis:
        raise ValueError('No INDI records found in GEDCOM input.')

    # 1. Cycle-safe DAG sanitization & topological depth
    dag_parents: dict[str, list[str]] = {iid: [] for iid in indis}
    cycle_warnings: list[str] = []
    state: dict[str, int] = {}  # 0/absent=unvisited, 1=visiting, 2=done

    def dfs_clean(node: str) -> None:
        state[node] = 1
        for p in raw_parents.get(node, []):
            st = state.get(p, 0)
            if st == 1:
                cycle_warnings.append(f'Dropped impossible ancestor cycle edge: {node} -> {p}')
                continue
            dag_parents[node].append(p)
            if st == 0:
                dfs_clean(p)
        state[node] = 2

    for iid in indis:
        if state.get(iid, 0) == 0:
            dfs_clean(iid)

    depth: dict[str, int] = {}

    def get_depth(node: str) -> int:
        if node in depth:
            return depth[node]
        pars = dag_parents.get(node, [])
        d = 0 if not pars else 1 + max(get_depth(p) for p in pars)
        depth[node] = d
        return d

    for iid in indis:
        get_depth(iid)

    # 2. Exact Malecot/Wright recursive kinship phi(a, b) with rational Fraction arithmetic
    memo: dict[tuple[str, str], Fraction] = {}

    def phi(a: str, b: str) -> Fraction:
        if depth[a] < depth[b] or (depth[a] == depth[b] and a > b):
            a, b = b, a
        key = (a, b)
        if key in memo:
            return memo[key]
        pars = dag_parents.get(a, [])
        if a == b:
            if len(pars) == 2:
                val = Fraction(1, 2) * (1 + phi(pars[0], pars[1]))
            else:
                val = Fraction(1, 2)
        else:
            if not pars:
                val = Fraction(0)
            else:
                val = Fraction(1, 2) * sum((phi(p, b) for p in pars), Fraction(0))
        memo[key] = val
        return val

    def inbreeding_f(node: str) -> Fraction:
        pars = dag_parents.get(node, [])
        return phi(pars[0], pars[1]) if len(pars) == 2 else Fraction(0)

    def ancestor_min_depths(start: str) -> dict[str, int]:
        dist: dict[str, int] = {start: 0}
        q = deque([start])
        while q:
            cur = q.popleft()
            for p in dag_parents.get(cur, []):
                if p not in dist:
                    dist[p] = dist[cur] + 1
                    q.append(p)
        return dist

    def describe_inbred(node: str) -> dict[str, Any]:
        pars = dag_parents.get(node, [])
        f_val = inbreeding_f(node)
        p1, p2 = (pars[0], pars[1]) if len(pars) == 2 else ('', '')
        f_p1 = inbreeding_f(p1) if p1 else Fraction(0)
        f_p2 = inbreeding_f(p2) if p2 else Fraction(0)
        r_wright = (
            (2.0 * float(f_val)) / math.sqrt((1.0 + float(f_p1)) * (1.0 + float(f_p2)))
            if len(pars) == 2 and f_val > 0
            else 0.0
        )

        common_ancestors = []
        dispensation_alert = None
        if len(pars) == 2 and f_val > 0:
            a1 = ancestor_min_depths(p1)
            a2 = ancestor_min_depths(p2)
            shared = set(a1) & set(a2)
            # Keep lowest (minimal) common ancestors: those having no child also in shared
            children_of: dict[str, list[str]] = {}
            for ch, ps in dag_parents.items():
                for p in ps:
                    children_of.setdefault(p, []).append(ch)
            mrcas = [
                ca for ca in shared
                if not any(ch in shared for ch in children_of.get(ca, []))
            ]
            mrcas.sort(key=lambda ca: (a1[ca] + a2[ca], max(a1[ca], a2[ca]), ca))
            for ca in mrcas[:10]:
                d1, d2 = a1[ca], a2[ca]
                civ_deg = d1 + d2
                can_hi, can_lo = max(d1, d2), min(d1, d2)
                can_label = (
                    f'{can_hi}th canonical degree (equal)'
                    if d1 == d2
                    else f'{can_lo} to {can_hi} canonical degree (unequal)'
                )
                common_ancestors.append({
                    'ancestor_id': ca,
                    'ancestor_name': indis[ca]['name'] or ca,
                    'steps_from_parent_1': d1,
                    'steps_from_parent_2': d2,
                    'civil_roman_degree': civ_deg,
                    'catholic_canonical_degree': can_label,
                })
            if common_ancestors:
                top = common_ancestors[0]
                hi_deg = max(top['steps_from_parent_1'], top['steps_from_parent_2'])
                if hi_deg <= 4:
                    dispensation_alert = (
                        f"Parents are related at the {top['catholic_canonical_degree']} (civil degree {top['civil_roman_degree']}). "
                        "Pre-1917 Catholic Canon Law required a formal marriage dispensation through the 4th canonical degree "
                        "(post-1917 through 3rd degree): search diocesan Dispensa de Consanguinidad / Dispense de consanguinite / "
                        "Processetti files, which frequently preserve 3-to-4-generation ancestor charts!"
                    )

        return {
            'id': node,
            'name': indis[node]['name'] or node,
            'birth_year': indis[node]['birth_year'],
            'parents': [{'id': p, 'name': indis[p]['name'] or p} for p in pars],
            'inbreeding_F_fraction': f'{f_val.numerator}/{f_val.denominator}',
            'inbreeding_F_decimal': round(float(f_val), 6),
            'inbreeding_F_percent': round(float(f_val) * 100.0, 4),
            'parents_kinship_phi': round(float(f_val), 6),
            'parents_wright_relationship_r': round(r_wright, 6),
            'expected_autosomal_roh_cm': round(float(f_val) * 3400.0, 1),
            'minimal_common_ancestors': common_ancestors,
            'dispensation_alert': dispensation_alert,
        }

    inbred_list = []
    for iid in indis:
        if inbreeding_f(iid) > 0:
            inbred_list.append(describe_inbred(iid))
    inbred_list.sort(key=lambda x: (-x['inbreeding_F_decimal'], x['id']))

    # 3. Pick focal individual for generation-by-generation Implexe / Pedigree Collapse table
    focal = args.target.strip() if args.target else ''
    if focal:
        if focal not in indis:
            raise ValueError(f'Target individual {focal!r} not found in GEDCOM.')
    elif inbred_list:
        focal = inbred_list[0]['id']
    else:
        focal = max(indis.keys(), key=lambda k: (depth[k], k))

    implexe_by_gen = []
    cur_slots = [focal]
    max_gen = max(1, min(int(args.max_gen), 20))
    for g in range(1, max_gen + 1):
        next_slots: list[str] = []
        for node in cur_slots:
            next_slots.extend(dag_parents.get(node, []))
        if not next_slots:
            break
        occupied = len(next_slots)
        counts = Counter(next_slots)
        unique = len(counts)
        theoretical = 2 ** g
        implexe_pct = round((1.0 - (unique / occupied)) * 100.0, 2)
        repeated = [
            {'id': anc, 'name': indis[anc]['name'] or anc, 'occurrences': cnt}
            for anc, cnt in counts.items()
            if cnt > 1
        ]
        repeated.sort(key=lambda x: (-x['occurrences'], x['id']))
        implexe_by_gen.append({
            'generation': g,
            'theoretical_slots': theoretical,
            'recorded_slots': occupied,
            'unique_ancestors': unique,
            'completeness_percent': round((occupied / theoretical) * 100.0, 2),
            'implexe_collapse_percent': implexe_pct,
            'repeated_ancestors_in_generation': repeated[:10],
        })
        cur_slots = next_slots

    focal_detail = describe_inbred(focal)
    dna_interpretation = (
        f"Focal individual {focal_detail['name']} has F = {focal_detail['inbreeding_F_fraction']} "
        f"({focal_detail['inbreeding_F_percent']}%). Expect ~{focal_detail['expected_autosomal_roh_cm']} cM "
        "of autosomal Runs of Homozygosity (ROH) and inflated shared-cM totals across collateral matches "
        "descending through the collapsed branch (flag --endogamy in cm-relationship and leeds-cluster)."
        if focal_detail['inbreeding_F_decimal'] > 0
        else (
            f"Focal individual {focal_detail['name']} shows F = 0 across the documented pedigree "
            "(no documented consanguineous loop between parents; deeper undocumented endogamy may still exist)."
        )
    )

    return {
        'tool': 'pedigree-inbreeding',
        'status': 'DETERMINISTIC_EXACT',
        'mode': 'demo_first_cousin_marriage' if args.demo else 'gedcom_file',
        'source_file': None if args.demo else args.file,
        'total_individuals': len(indis),
        'inbred_individuals_count': len(inbred_list),
        'cycle_warnings': cycle_warnings,
        'focal_individual': focal_detail,
        'focal_implexe_by_generation': implexe_by_gen,
        'all_inbred_individuals': inbred_list[:50],
        'dna_and_archival_interpretation': dna_interpretation,
        'method_notes': (
            'Exact Malecot/Wright recursive kinship phi(x,y) via rational Fraction arithmetic with '
            'topological depth ordering and automatic (1 + F_A) inbred-ancestor propagation.'
        ),
    }


# =============================================================================
# Output Writer & CLI Parser
# =============================================================================
def write_output(data: dict[str, Any], output_path: str) -> None:
    if output_path:
        parent = os.path.dirname(os.path.abspath(output_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
        print(f'Success! Data written to: {output_path}')
    else:
        print(json.dumps(data, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description='DNA & Genetic Genealogy Methodology CLI (100% stdlib, deterministic + live YFull/Zenodo)'
    )
    sub = parser.add_subparsers(dest='command', required=True)

    # 1. cm-relationship
    p_cm = sub.add_parser(
        'cm-relationship',
        help='Lookup Shared cM Project v4.0 empirical relationships, HIR/FIR, Double-Cousin & Endogamy flags',
    )
    p_cm.add_argument('--cm', type=float, required=True, help='Total shared autosomal centiMorgans (cM)')
    p_cm.add_argument('--segments', type=int, default=None, help='Optional total number of shared segments')
    p_cm.add_argument('--longest-segment', type=float, default=None, help='Optional longest shared segment in cM')
    p_cm.add_argument('--endogamy', action='store_true', help='Flag known endogamous or pedigree-collapsed population')
    p_cm.add_argument('--age-diff', type=int, default=None, help='Optional age difference in years between tester and match')
    p_cm.add_argument('--output', default='', help='Optional UTF-8 JSON output file path (defaults to stdout)')

    # 2. leeds-cluster
    p_leeds = sub.add_parser(
        'leeds-cluster',
        help='Deterministic Dana Leeds Method clustering (70-400 cM) with overlap & endogamy-hairball detection',
    )
    grp_leeds = p_leeds.add_mutually_exclusive_group(required=True)
    grp_leeds.add_argument('--input', help='Path to anonymized match JSON file')
    grp_leeds.add_argument('--demo', action='store_true', help='Run built-in synthetic demo dataset')
    p_leeds.add_argument('--min-cm', type=float, default=70.0, help='Minimum cM threshold (default 70)')
    p_leeds.add_argument('--max-cm', type=float, default=400.0, help='Maximum cM threshold (default 400)')
    p_leeds.add_argument('--output', default='', help='Optional UTF-8 JSON output file path (defaults to stdout)')

    # 3. xdna-filter
    p_xdna = sub.add_parser(
        'xdna-filter',
        help='Exact X-DNA biological inheritance filter (no consecutive males) & Ahnentafel path prover',
    )
    p_xdna.add_argument('--sex', required=True, choices=['M', 'F', 'm', 'f'], help='Biological sex of DNA tester (M or F)')
    p_xdna.add_argument('--generations', type=int, default=5, help='Generations to enumerate (1=Self .. 5=2xGGP, default 5)')
    p_xdna.add_argument('--ahnentafel', type=int, default=None, help='Optional specific Ahnentafel ancestor # to prove/disprove')
    p_xdna.add_argument('--output', default='', help='Optional UTF-8 JSON output file path (defaults to stdout)')

    # 4. wato-plan
    p_wato = sub.add_parser(
        'wato-plan',
        help='Generate Genetic Genealogy WATO/Mirror-Tree/Y-DNA/mtDNA plan with NPE, PGS & anti-myth firewalls',
    )
    p_wato.add_argument(
        '--scenario',
        required=True,
        choices=['unknown-parent', 'unknown-grandparent', 'adoptee', 'npe', 'brick-wall'],
        help='Research scenario',
    )
    p_wato.add_argument('--endogamy', action='store_true', help='Include Endogamy & Pedigree Collapse mitigation protocol')
    p_wato.add_argument('--output', default='', help='Optional UTF-8 JSON output file path (defaults to stdout)')

    # 5. yfull-lookup (LIVE YFull YTree JSON)
    p_yf = sub.add_parser(
        'yfull-lookup',
        help='LIVE lookup of YFull YTree JSON clade lineage, defining SNPs, formed/TMRCA ages & 95%% CIs',
    )
    grp_yf = p_yf.add_mutually_exclusive_group(required=True)
    grp_yf.add_argument('--haplogroup', help='Exact YFull clade ID (e.g., R-U106, I-M253, J-M267)')
    grp_yf.add_argument('--snp', help='Defining SNP name (e.g., U106, L21, M269, BY3368)')
    p_yf.add_argument('--limit', type=int, default=5, help='Max matches to return (default 5)')
    p_yf.add_argument('--refresh', action='store_true', help='Bypass 24h local cache and fetch fresh YFull JSON')
    p_yf.add_argument('--output', default='', help='Optional UTF-8 JSON output file path (defaults to stdout)')

    # 6. ancient-dna-search (LIVE Zenodo Poseidon/AADR query)
    p_adna = sub.add_parser(
        'ancient-dna-search',
        help='LIVE Zenodo search for open Poseidon/AADR ancient DNA datasets & PhyloTree mtDNA references',
    )
    p_adna.add_argument('--query', required=True, help='Region, archaeological culture, or haplogroup (e.g., Scotland, Bell Beaker, R-L21)')
    p_adna.add_argument('--limit', type=int, default=8, help='Max Zenodo datasets to return (default 8)')
    p_adna.add_argument('--output', default='', help='Optional UTF-8 JSON output file path (defaults to stdout)')

    # 7. pedigree-inbreeding (Exact Malecot/Wright F, Implexe & Catholic Dispensation Predictor)
    p_inb = sub.add_parser(
        'pedigree-inbreeding',
        help='Compute exact Malecot/Wright inbreeding F, kinship phi, per-generation Implexe & Catholic Dispensa alerts from GEDCOM',
    )
    grp_inb = p_inb.add_mutually_exclusive_group(required=True)
    grp_inb.add_argument('--file', help='Path to GEDCOM (.ged) file')
    grp_inb.add_argument('--demo', action='store_true', help='Run built-in synthetic 1st-cousin marriage GEDCOM (exact F = 1/16)')
    p_inb.add_argument('--target', default='', help='Optional focal INDI xref (e.g., @I9@); defaults to most inbred or deepest node')
    p_inb.add_argument('--max-gen', type=int, default=10, help='Maximum ancestor generations for Implexe breakdown (default 10)')
    p_inb.add_argument('--output', default='', help='Optional UTF-8 JSON output file path (defaults to stdout)')

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.command == 'cm-relationship':
            data = cmd_cm_relationship(args)
        elif args.command == 'leeds-cluster':
            data = cmd_leeds_cluster(args)
        elif args.command == 'xdna-filter':
            data = cmd_xdna_filter(args)
        elif args.command == 'wato-plan':
            data = cmd_wato_plan(args)
        elif args.command == 'yfull-lookup':
            data = cmd_yfull_lookup(args)
        elif args.command == 'ancient-dna-search':
            data = cmd_ancient_dna_search(args)
        elif args.command == 'pedigree-inbreeding':
            data = cmd_pedigree_inbreeding(args)
        else:
            sys.exit(1)
        write_output(data, args.output)
    except Exception as exc:
        print(f'Error: {exc}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
