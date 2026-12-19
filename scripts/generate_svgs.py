#!/usr/bin/env python3
"""Plasma // Neon Blueprint — Dynamic GitHub Profile SVG Generator.

Generates dual-theme (Dark & Light) technical blueprint SVGs for PlasmaOneCode's
GitHub profile README using only the Python standard library.

Data sources:
  1. GitHub GraphQL API (when GITHUB_TOKEN / PROFILE_TOKEN is set — default in GitHub Actions)
  2. GitHub public REST API (fallback for local runs without a token, with optional
     --seed-html to load daily contribution counts from a saved GitHub profile page).
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import textwrap
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Profile & Project Configuration
# ---------------------------------------------------------------------------

PROFILE_CONFIG = {
    "username": "PlasmaOneCode",
    "display_name": "Abiyyu Raihan Putra Wikanto",
    "role": "Full-Stack Web Developer & Cloud/Algorithm Explorer",
    "tagline": "5th-semester student building web platforms, cloud solvers & ML experiments.",
    "location": "Surabaya, ID",
    "status": "BUILDING IN PUBLIC",
    "semester_tag": "SEM-05",
    "timezone_offset_hours": 7,  # Asia/Jakarta (UTC+7)
}

FEATURED_PROJECTS = [
    {
        "repo": "hybrid-cloud-task-scheduler",
        "code": "PRJ.01",
        "category": "CLOUD & OPTIMIZATION",
        "accent": "cyan",
        "summary": (
            "Grey-box hybrid cloud task scheduling solver using Ridge-GCV SysID "
            "& 0-FE Digital Twin in pure Python/NumPy with an 85-algorithm benchmark."
        ),
        "tags": ["Python", "NumPy", "85-Algo Bench"],
    },
    {
        "repo": "nutriwatch-indonesia-alert",
        "code": "PRJ.02",
        "category": "FULL-STACK · BIG DATA",
        "accent": "violet",
        "summary": (
            "Big Data-driven early warning web platform for proactive detection "
            "of mass food safety risks in Indonesia's MBG nutrition program."
        ),
        "tags": ["TypeScript", "Python", "Early Warning"],
    },
    {
        "repo": "laporan-warga",
        "code": "PRJ.03",
        "category": "FULL-STACK WEB",
        "accent": "blue",
        "summary": (
            "Digital civic web platform for reporting, tracking, and resolving "
            "neighborhood & environmental issues at the RT/RW community level."
        ),
        "tags": ["TypeScript", "Web App", "Civic Tech"],
    },
    {
        "repo": "QuantumML_Cybersecurity",
        "code": "PRJ.04",
        "category": "QUANTUM ML · SECURITY",
        "accent": "magenta",
        "summary": (
            "Experimental Quantum Machine Learning pipeline implemented in "
            "Jupyter Notebook and evaluated on cybersecurity threat datasets."
        ),
        "tags": ["Jupyter", "Quantum ML", "Cybersecurity"],
    },
]

# Official language colors harmonized for readability on dark & light blueprints
LANG_COLORS = {
    "Python": "#38BDF8",
    "Java": "#F59E0B",
    "TypeScript": "#3B82F6",
    "JavaScript": "#FACC15",
    "Jupyter Notebook": "#FB923C",
    "HTML": "#F43F5E",
    "CSS": "#A855F7",
    "Shell": "#34D399",
    "PowerShell": "#60A5FA",
    "Dockerfile": "#22D3EE",
    "C++": "#EC4899",
    "C": "#94A3B8",
    "PHP": "#818CF8",
    "Go": "#2DD4BF",
}

LANG_DISPLAY_NAMES = {
    "Jupyter Notebook": "Jupyter",
    "TypeScript": "TypeScript",
    "JavaScript": "JavaScript",
    "PowerShell": "PowerShell",
}

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg_start": "#060B16",
        "bg_mid": "#0A1326",
        "bg_end": "#080E1E",
        "grid_minor": "#0F1E3A",
        "grid_major": "#172E54",
        "grid_cross": "#25497A",
        "border": "#1D3861",
        "bracket": "#22D3EE",
        "panel_bg": "#0C162B",
        "panel_border": "#1B3358",
        "chip_bg": "#0F1E38",
        "chip_border": "#1F3E6A",
        "text_primary": "#F1F5F9",
        "text_secondary": "#94A3B8",
        "text_muted": "#64748B",
        "accent_cyan": "#22D3EE",
        "accent_violet": "#A855F7",
        "accent_blue": "#38BDF8",
        "accent_magenta": "#E879F9",
        "accent_emerald": "#34D399",
        "bar_track": "#122240",
        "wave_grid": "#162B4E",
        "heat_0": "#111E36",
        "heat_1": "#0E4B68",
        "heat_2": "#0891B2",
        "heat_3": "#22D3EE",
        "heat_4": "#C084FC",
        "glow_opacity": "0.18",
        "ring_track": "#162A4C",
        "badge_text": "#E0F2FE",
    },
    "light": {
        "bg_start": "#F7FAFF",
        "bg_mid": "#F0F6FF",
        "bg_end": "#EAF2FE",
        "grid_minor": "#E5EFFD",
        "grid_major": "#CFE0FA",
        "grid_cross": "#A7C4EE",
        "border": "#B8D0F2",
        "bracket": "#0284C7",
        "panel_bg": "#FFFFFF",
        "panel_border": "#CBE0FA",
        "chip_bg": "#EFF6FF",
        "chip_border": "#BFDBFE",
        "text_primary": "#0F172A",
        "text_secondary": "#475569",
        "text_muted": "#64748B",
        "accent_cyan": "#0284C7",
        "accent_violet": "#7C3AED",
        "accent_blue": "#2563EB",
        "accent_magenta": "#C026D3",
        "accent_emerald": "#059669",
        "bar_track": "#DCE8FA",
        "wave_grid": "#D3E3FA",
        "heat_0": "#E2ECFA",
        "heat_1": "#93C5FD",
        "heat_2": "#38BDF8",
        "heat_3": "#0284C7",
        "heat_4": "#7C3AED",
        "glow_opacity": "0.09",
        "ring_track": "#D6E5FA",
        "badge_text": "#0369A1",
    },
}

FONT_SANS = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Arial, sans-serif"
FONT_MONO = "'JetBrains Mono', 'Fira Code', 'Cascadia Code', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


# ---------------------------------------------------------------------------
# GitHub API Data Fetchers
# ---------------------------------------------------------------------------

def http_json(url: str, headers: dict[str, str], payload: dict[str, Any] | None = None) -> Any:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_via_graphql(username: str, token: str) -> dict[str, Any]:
    query = """
    query($login: String!) {
      user(login: $login) {
        name
        login
        location
        bio
        createdAt
        followers { totalCount }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
            weeks {
              firstDay
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
        repositories(
          first: 100
          ownerAffiliations: OWNER
          privacy: PUBLIC
          orderBy: {field: UPDATED_AT, direction: DESC}
        ) {
          totalCount
          nodes {
            name
            description
            url
            homepageUrl
            isFork
            stargazerCount
            forkCount
            updatedAt
            primaryLanguage { name color }
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name color }
              }
            }
          }
        }
      }
    }
    """
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "PlasmaOneCode-Blueprint-Generator",
    }
    res = http_json(
        "https://api.github.com/graphql",
        headers=headers,
        payload={"query": query, "variables": {"login": username}},
    )
    if "errors" in res and not res.get("data"):
        raise RuntimeError(f"GraphQL error: {res['errors']}")

    user = res["data"]["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    daily: list[tuple[str, int]] = []
    for week in cal["weeks"]:
        for day in week["contributionDays"]:
            daily.append((day["date"], int(day["contributionCount"])))
    daily.sort(key=lambda x: x[0])

    repos_raw = user["repositories"]["nodes"]
    lang_bytes: dict[str, int] = {}
    repos_map: dict[str, dict[str, Any]] = {}
    original_count = 0
    total_stars = 0

    for r in repos_raw:
        repos_map[r["name"]] = {
            "name": r["name"],
            "description": r.get("description") or "",
            "url": r["url"],
            "homepage": r.get("homepageUrl") or "",
            "is_fork": bool(r.get("isFork")),
            "stars": int(r.get("stargazerCount") or 0),
            "forks": int(r.get("forkCount") or 0),
            "updated_at": r.get("updatedAt") or "",
            "primary_language": (r.get("primaryLanguage") or {}).get("name") or "Code",
        }
        total_stars += int(r.get("stargazerCount") or 0)
        if not r.get("isFork") and r["name"].lower() != username.lower():
            original_count += 1
            for edge in (r.get("languages") or {}).get("edges") or []:
                lname = edge["node"]["name"]
                lang_bytes[lname] = lang_bytes.get(lname, 0) + int(edge["size"])

    cc = user["contributionsCollection"]
    return {
        "username": user["login"],
        "name": user.get("name") or PROFILE_CONFIG["display_name"],
        "created_at": user["createdAt"],
        "public_repos": int(user["repositories"]["totalCount"]),
        "original_repos": original_count,
        "total_stars": total_stars,
        "followers": int(user["followers"]["totalCount"]),
        "total_contributions": int(cal["totalContributions"]),
        "commits_year": int(cc["totalCommitContributions"]),
        "prs_year": int(cc["totalPullRequestContributions"]),
        "issues_year": int(cc["totalIssueContributions"]),
        "daily_contributions": daily,
        "lang_bytes": lang_bytes,
        "repos_map": repos_map,
    }


def parse_daily_from_saved_html(html_path: Path) -> list[tuple[str, int]]:
    text = html_path.read_text(encoding="utf-8", errors="ignore")
    id_to_date: dict[str, str] = {}
    for m in re.finditer(
        r'data-date="(\d{4}-\d{2}-\d{2})"\s+id="(contribution-day-component-[^"]+)"',
        text,
    ):
        id_to_date[m.group(2)] = m.group(1)

    date_counts: dict[str, int] = {}
    for m in re.finditer(
        r'<tool-tip[^>]*for="(contribution-day-component-[^"]+)"[^>]*>[\s\S]*?</template>(No|\d+)\s+contributions?\s+on\s+',
        text,
    ):
        cid, cnt = m.group(1), m.group(2)
        if cid in id_to_date:
            date_counts[id_to_date[cid]] = 0 if cnt == "No" else int(cnt)

    return sorted(date_counts.items(), key=lambda x: x[0])


def fetch_via_rest(username: str, seed_html: Path | None = None) -> dict[str, Any]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "PlasmaOneCode-Blueprint-Generator",
    }
    user = http_json(f"https://api.github.com/users/{username}", headers=headers)
    repos_raw = http_json(
        f"https://api.github.com/users/{username}/repos?per_page=100&sort=updated",
        headers=headers,
    )

    lang_bytes: dict[str, int] = {}
    repos_map: dict[str, dict[str, Any]] = {}
    original_count = 0
    total_stars = 0

    for r in repos_raw:
        repos_map[r["name"]] = {
            "name": r["name"],
            "description": r.get("description") or "",
            "url": r["html_url"],
            "homepage": r.get("homepage") or "",
            "has_pages": bool(r.get("has_pages")),
            "is_fork": bool(r.get("fork")),
            "stars": int(r.get("stargazers_count") or 0),
            "forks": int(r.get("forks_count") or 0),
            "updated_at": r.get("updated_at") or "",
            "primary_language": r.get("language") or "Code",
        }
        total_stars += int(r.get("stargazers_count") or 0)
        if not r.get("fork") and r["name"].lower() != username.lower():
            original_count += 1
            try:
                langs = http_json(r["languages_url"], headers=headers)
                for lname, bcount in langs.items():
                    lang_bytes[lname] = lang_bytes.get(lname, 0) + int(bcount)
            except Exception:
                pass

    daily: list[tuple[str, int]] = []
    if seed_html and seed_html.exists():
        daily = parse_daily_from_saved_html(seed_html)

    if not daily:
        # Build empty 26-week scaffold ending today so layout never breaks
        today = datetime.now(timezone(timedelta(hours=PROFILE_CONFIG["timezone_offset_hours"]))).date()
        daily = [((today - timedelta(days=i)).isoformat(), 0) for i in range(181, -1, -1)]

    total_contrib = sum(c for _, c in daily)
    return {
        "username": user["login"],
        "name": user.get("name") or PROFILE_CONFIG["display_name"],
        "created_at": user.get("created_at") or "2024-09-01T00:00:00Z",
        "public_repos": int(user.get("public_repos") or len(repos_raw)),
        "original_repos": original_count,
        "total_stars": total_stars,
        "followers": int(user.get("followers") or 0),
        "total_contributions": total_contrib,
        "commits_year": total_contrib,
        "prs_year": 0,
        "issues_year": 0,
        "daily_contributions": daily,
        "lang_bytes": lang_bytes,
        "repos_map": repos_map,
    }


# ---------------------------------------------------------------------------
# Metrics Computation Helpers
# ---------------------------------------------------------------------------

def compute_derived_metrics(data: dict[str, Any]) -> dict[str, Any]:
    daily: list[tuple[str, int]] = data["daily_contributions"]
    active_days = sum(1 for _, c in daily if c > 0)
    max_day = max((c for _, c in daily), default=0)

    # Longest streak
    longest_streak = 0
    run = 0
    for _, c in daily:
        if c > 0:
            run += 1
            if run > longest_streak:
                longest_streak = run
        else:
            run = 0

    # Current streak (allowing today to still have 0 if yesterday was active)
    current_streak = 0
    if daily:
        idx = len(daily) - 1
        if daily[idx][1] == 0 and idx > 0 and daily[idx - 1][1] > 0:
            idx -= 1
        while idx >= 0 and daily[idx][1] > 0:
            current_streak += 1
            idx -= 1

    # Last 26 weeks (182 days) grouped into 7-day buckets aligned to the end
    recent_182 = daily[-182:] if len(daily) >= 182 else daily
    weeks: list[dict[str, Any]] = []
    # Pad front if fewer than 182 days
    step = 7
    for i in range(0, len(recent_182), step):
        chunk = recent_182[i : i + step]
        if not chunk:
            continue
        weeks.append(
            {
                "start": chunk[0][0],
                "end": chunk[-1][0],
                "total": sum(c for _, c in chunk),
            }
        )
    weeks = weeks[-26:]

    total_26w = sum(w["total"] for w in weeks)
    active_weeks = sum(1 for w in weeks if w["total"] > 0)
    peak_week = max((w["total"] for w in weeks), default=0)
    peak_idx = next((i for i, w in enumerate(weeks) if w["total"] == peak_week), 0)

    # Top 6 languages
    lang_bytes: dict[str, int] = data["lang_bytes"]
    total_bytes = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: -x[1])
    top_langs = [
        {
            "name": name,
            "display": LANG_DISPLAY_NAMES.get(name, name),
            "bytes": sz,
            "pct": (sz / total_bytes) * 100.0,
            "color": LANG_COLORS.get(name, "#38BDF8"),
        }
        for name, sz in sorted_langs[:6]
    ]

    # Account tenure
    try:
        created_dt = datetime.fromisoformat(data["created_at"].replace("Z", "+00:00"))
        created_label = created_dt.strftime("%b %Y")
        now_dt = datetime.now(timezone.utc)
        tenure_years = max(0.1, (now_dt - created_dt).days / 365.25)
    except Exception:
        created_label = "Sep 2024"
        tenure_years = 2.0

    # Honest Builder Score (0..100) based on real engineering signals (no penalty for 0 stars!)
    # Calibrated with realistic headroom so students can level up from B -> A- -> A -> A+ -> S
    score = (
        min(30.0, data["total_contributions"] / 10.0)   # 300+ contribs/yr -> full 30
        + min(22.0, data["original_repos"] * 1.15)      # 19+ original repos -> full 22
        + min(20.0, active_days * 0.25)                 # 80+ active days/yr -> full 20
        + min(14.0, len(lang_bytes) * 1.4)              # 10+ languages -> full 14
        + min(14.0, longest_streak * 0.9)               # 15+ day streak -> full 14
    )
    score = max(42.0, min(98.0, score))

    if score >= 90:
        grade, tier = "S", "Plasma Architect"
    elif score >= 82:
        grade, tier = "A+", "Core Builder"
    elif score >= 74:
        grade, tier = "A", "Systems Builder"
    elif score >= 64:
        grade, tier = "A-", "Active Explorer"
    elif score >= 54:
        grade, tier = "B+", "Rising Engineer"
    else:
        grade, tier = "B", "Code Explorer"

    return {
        "active_days": active_days,
        "max_day": max_day,
        "longest_streak": longest_streak,
        "current_streak": current_streak,
        "weeks": weeks,
        "total_26w": total_26w,
        "active_weeks": active_weeks,
        "peak_week": peak_week,
        "peak_idx": peak_idx,
        "top_langs": top_langs,
        "lang_count": len(lang_bytes),
        "created_label": created_label,
        "tenure_years": tenure_years,
        "score": score,
        "grade": grade,
        "tier": tier,
    }


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def format_updated_short(iso_str: str) -> str:
    if not iso_str:
        return "ACTIVE"
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%b %Y").upper()
    except Exception:
        return "ACTIVE"


# ---------------------------------------------------------------------------
# Shared Blueprint SVG Primitives
# ---------------------------------------------------------------------------

def blueprint_shell_defs(uid: str, t: dict[str, str], w: int, h: int, is_dark: bool) -> str:
    glow_filter = ""
    if is_dark:
        glow_filter = f"""
    <filter id="{uid}-glow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="3.2" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="{uid}-softglow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="6" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>"""
    else:
        glow_filter = f"""
    <filter id="{uid}-glow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="1.4" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="{uid}-softglow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="2.5" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>"""

    return f"""  <defs>
    <clipPath id="{uid}-clip">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" ry="14"/>
    </clipPath>
    <linearGradient id="{uid}-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['bg_start']}"/>
      <stop offset="52%" stop-color="{t['bg_mid']}"/>
      <stop offset="100%" stop-color="{t['bg_end']}"/>
    </linearGradient>
    <linearGradient id="{uid}-plasma" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent_cyan']}"/>
      <stop offset="52%" stop-color="{t['accent_blue']}"/>
      <stop offset="100%" stop-color="{t['accent_violet']}"/>
    </linearGradient>
    <linearGradient id="{uid}-divider" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent_cyan']}" stop-opacity="0.75"/>
      <stop offset="45%" stop-color="{t['border']}" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="{t['border']}" stop-opacity="0.15"/>
    </linearGradient>
    <radialGradient id="{uid}-amb-cyan" cx="18%" cy="15%" r="55%">
      <stop offset="0%" stop-color="{t['accent_cyan']}" stop-opacity="{t['glow_opacity']}"/>
      <stop offset="100%" stop-color="{t['accent_cyan']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{uid}-amb-violet" cx="88%" cy="82%" r="55%">
      <stop offset="0%" stop-color="{t['accent_violet']}" stop-opacity="{t['glow_opacity']}"/>
      <stop offset="100%" stop-color="{t['accent_violet']}" stop-opacity="0"/>
    </radialGradient>
    <pattern id="{uid}-grid" width="40" height="40" patternUnits="userSpaceOnUse">
      <path d="M 10 0 V 40 M 20 0 V 40 M 30 0 V 40 M 0 10 H 40 M 0 20 H 40 M 0 30 H 40"
            fill="none" stroke="{t['grid_minor']}" stroke-width="0.6" opacity="0.65"/>
      <path d="M 40 0 H 0 V 40"
            fill="none" stroke="{t['grid_major']}" stroke-width="0.9" opacity="0.7"/>
      <path d="M -2.5 0 H 2.5 M 0 -2.5 V 2.5"
            fill="none" stroke="{t['grid_cross']}" stroke-width="0.9" opacity="0.75"/>
    </pattern>{glow_filter}
  </defs>"""


def blueprint_shell_bg(uid: str, t: dict[str, str], w: int, h: int, bracket_len: int = 14, bracket_inset: int = 10) -> str:
    b = bracket_len
    p = bracket_inset
    return f"""  <g clip-path="url(#{uid}-clip)">
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{uid}-bg)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{uid}-grid)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{uid}-amb-cyan)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{uid}-amb-violet)"/>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" ry="14"
        fill="none" stroke="{t['border']}" stroke-width="1.2"/>
  <!-- Corner schematic registration brackets -->
  <g fill="none" stroke="{t['bracket']}" stroke-width="1.8" stroke-linecap="round" opacity="0.9">
    <path d="M {p} {p + b} V {p} H {p + b}"/>
    <path d="M {w - p - b} {p} H {w - p} V {p + b}"/>
    <path d="M {p} {h - p - b} V {h - p} H {p + b}"/>
    <path d="M {w - p - b} {h - p} H {w - p} V {h - p - b}"/>
  </g>"""


# ---------------------------------------------------------------------------
# Card 1: Hero Header Blueprint (860 x 238)
# ---------------------------------------------------------------------------

def render_hero_svg(data: dict[str, Any], metrics: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    is_dark = mode == "dark"
    uid = f"hero-{mode}"
    w, h = 860, 242

    now_local = datetime.now(timezone(timedelta(hours=PROFILE_CONFIG["timezone_offset_hours"])))
    rev_tag = now_local.strftime("REV %Y.%m")

    # Orbital schematic tick marks centered comfortably below the header divider
    cx, cy = 724, 138
    ticks_svg = []
    for deg in range(0, 360, 15):
        rad = math.radians(deg)
        r_in = 58 if deg % 45 == 0 else 62
        r_out = 68
        x1, y1 = cx + r_in * math.cos(rad), cy + r_in * math.sin(rad)
        x2, y2 = cx + r_out * math.cos(rad), cy + r_out * math.sin(rad)
        stroke = t["accent_cyan"] if deg % 90 == 0 else t["grid_cross"]
        sw = "1.4" if deg % 90 == 0 else "0.9"
        ticks_svg.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{sw}" opacity="0.85"/>'
        )

    # Hexagon vertices around (cx, cy), r=31
    hex_pts = []
    for i in range(6):
        ang = math.radians(60 * i - 30)
        hex_pts.append(f"{cx + 31 * math.cos(ang):.1f},{cy + 31 * math.sin(ang):.1f}")
    hex_str = " ".join(hex_pts)

    # Inner smaller hex r=24
    hex_in_pts = []
    for i in range(6):
        ang = math.radians(60 * i - 30)
        hex_in_pts.append(f"{cx + 24 * math.cos(ang):.1f},{cy + 24 * math.sin(ang):.1f}")
    hex_in_str = " ".join(hex_in_pts)

    # Chip definitions (x, width, text, has_dot)
    chips = [
        (32, 154, PROFILE_CONFIG["status"], True),
        (196, 134, f"LOC // {PROFILE_CONFIG['location'].upper()}", False),
        (340, 132, f"REPOS // {data['public_repos']} PUB", False),
        (482, 122, f"STACK // {metrics['lang_count']} LANGS", False),
    ]
    chips_svg = []
    for x, cw, label, has_dot in chips:
        chips_svg.append(
            f'<rect x="{x}" y="182" width="{cw}" height="28" rx="6" '
            f'fill="{t["chip_bg"]}" stroke="{t["chip_border"]}" stroke-width="1"/>'
        )
        if has_dot:
            chips_svg.append(
                f'<circle cx="{x + 14}" cy="196" r="4" fill="{t["accent_emerald"]}" class="pulse"/>'
            )
            chips_svg.append(
                f'<text x="{x + 25}" y="200" font-family="{FONT_MONO}" font-size="10.2" '
                f'font-weight="600" fill="{t["text_primary"]}" letter-spacing="0.5">{esc(label)}</text>'
            )
        else:
            chips_svg.append(
                f'<text x="{x + cw / 2:.1f}" y="200" text-anchor="middle" font-family="{FONT_MONO}" '
                f'font-size="10.2" font-weight="600" fill="{t["text_secondary"]}" letter-spacing="0.5">{esc(label)}</text>'
            )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="PlasmaOneCode Neon Blueprint Hero">
  <style>
    @keyframes pulse {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.35; }}
    }}
    @keyframes spinSlow {{
      from {{ transform: rotate(0deg); }}
      to {{ transform: rotate(360deg); }}
    }}
    @keyframes spinRev {{
      from {{ transform: rotate(360deg); }}
      to {{ transform: rotate(0deg); }}
    }}
    .pulse {{ animation: pulse 2.4s ease-in-out infinite; }}
    .orbit-cw {{ transform-origin: {cx}px {cy}px; animation: spinSlow 46s linear infinite; }}
    .orbit-ccw {{ transform-origin: {cx}px {cy}px; animation: spinRev 34s linear infinite; }}
  </style>
{blueprint_shell_defs(uid, t, w, h, is_dark)}
{blueprint_shell_bg(uid, t, w, h)}

  <!-- Top Schematic Metadata Header -->
  <g font-family="{FONT_MONO}" font-size="10.5" letter-spacing="1.4">
    <text x="32" y="34" fill="{t['accent_cyan']}" font-weight="700">SYS.01 // PLASMA.BLUEPRINT</text>
    <text x="828" y="34" text-anchor="end" fill="{t['text_muted']}">{esc(PROFILE_CONFIG['semester_tag'])} · {esc(rev_tag)} · @PLASMAONECODE</text>
  </g>
  <line x1="32" y1="45" x2="828" y2="45" stroke="url(#{uid}-divider)" stroke-width="1"/>

  <!-- Left Identity Column -->
  <text x="32" y="92" font-family="{FONT_SANS}" font-size="30" font-weight="800" fill="{t['text_primary']}" letter-spacing="-0.4">
    {esc(PROFILE_CONFIG['display_name'])}
  </text>
  <rect x="32" y="102" width="236" height="3" rx="1.5" fill="url(#{uid}-plasma)" filter="url(#{uid}-glow)"/>

  <text x="32" y="131" font-family="{FONT_SANS}" font-size="15.5" font-weight="600" fill="{t['accent_cyan']}">
    {esc(PROFILE_CONFIG['role'])}
  </text>
  <text x="32" y="156" font-family="{FONT_SANS}" font-size="13" fill="{t['text_secondary']}">
    {esc(PROFILE_CONFIG['tagline'])}
  </text>

  <!-- Telemetry Pill Chips -->
  {"".join(chips_svg)}

  <!-- Right Plasma Core Schematic Emblem -->
  <g>
    <!-- Guide crosshairs -->
    <line x1="{cx - 82}" y1="{cy}" x2="{cx + 82}" y2="{cy}" stroke="{t['grid_major']}" stroke-width="0.9" stroke-dasharray="3 4"/>
    <line x1="{cx}" y1="{cy - 75}" x2="{cx}" y2="{cy + 75}" stroke="{t['grid_major']}" stroke-width="0.9" stroke-dasharray="3 4"/>

    <!-- Outer static calibration ring & ticks -->
    <circle cx="{cx}" cy="{cy}" r="65" fill="none" stroke="{t['border']}" stroke-width="1"/>
    {"".join(ticks_svg)}

    <!-- Rotating outer plasma orbital arc -->
    <g class="orbit-cw">
      <circle cx="{cx}" cy="{cy}" r="52" fill="none" stroke="{t['accent_cyan']}" stroke-width="1.6"
              stroke-dasharray="42 22 12 22" opacity="0.85" filter="url(#{uid}-glow)"/>
      <circle cx="{cx + 52}" cy="{cy}" r="3.8" fill="{t['accent_cyan']}" filter="url(#{uid}-glow)"/>
      <circle cx="{cx - 26}" cy="{cy - 45}" r="3.0" fill="{t['accent_violet']}" filter="url(#{uid}-glow)"/>
    </g>

    <!-- Counter-rotating inner technical ring -->
    <g class="orbit-ccw">
      <circle cx="{cx}" cy="{cy}" r="41" fill="none" stroke="{t['accent_violet']}" stroke-width="1.3"
              stroke-dasharray="20 16 8 16" opacity="0.8"/>
      <circle cx="{cx}" cy="{cy + 41}" r="3.0" fill="{t['accent_blue']}"/>
    </g>

    <!-- Central Plasma Core Hexagon -->
    <polygon points="{hex_str}" fill="{t['panel_bg']}" stroke="url(#{uid}-plasma)" stroke-width="2" filter="url(#{uid}-glow)"/>
    <polygon points="{hex_in_str}" fill="none" stroke="{t['panel_border']}" stroke-width="0.9"/>

    <!-- Stylized Plasma Wave + P1 Core Monogram -->
    <path d="M {cx - 16} {cy + 4} Q {cx - 8} {cy - 14} {cx} {cy} T {cx + 16} {cy - 4}"
          fill="none" stroke="url(#{uid}-plasma)" stroke-width="2.2" stroke-linecap="round" opacity="0.45"/>
    <text x="{cx}" y="{cy + 6.5}" text-anchor="middle" font-family="{FONT_MONO}" font-size="19"
          font-weight="800" fill="{t['text_primary']}" letter-spacing="1.2">P1</text>

    <!-- Compass / Degree annotations -->
    <g font-family="{FONT_MONO}" font-size="8.2" fill="{t['text_muted']}" text-anchor="middle">
      <text x="{cx}" y="{cy - 72}">000°</text>
      <text x="{cx}" y="{cy + 80}">180°</text>
      <text x="{cx - 84}" y="{cy + 3}">270°</text>
      <text x="{cx + 85}" y="{cy + 3}">090°</text>
    </g>
  </g>
</svg>
"""


# ---------------------------------------------------------------------------
# Card 2: Engineering Telemetry & Code Spectrum (860 x 272)
# ---------------------------------------------------------------------------

def render_telemetry_svg(data: dict[str, Any], metrics: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    is_dark = mode == "dark"
    uid = f"tele-{mode}"
    w, h = 860, 272

    # 4 honest, high-signal engineering stat tiles (never spotlighting "0 stars")
    streak_main = f"{metrics['longest_streak']}d"
    streak_sub = (
        f"current {metrics['current_streak']}d · UTC+7"
        if metrics["current_streak"] > 0
        else "best streak · UTC+7"
    )
    if metrics["current_streak"] >= 3 and metrics["current_streak"] >= metrics["longest_streak"]:
        streak_main = f"{metrics['current_streak']}d"
        streak_sub = "active streak · UTC+7"

    tenure_main = f"{metrics['tenure_years']:.1f} yrs" if metrics["tenure_years"] >= 1.0 else "<1 yr"
    tenure_sub = f"since {metrics['created_label']}"
    if data["total_stars"] > 0:
        tenure_sub += f" · ★ {data['total_stars']}"

    stat_tiles = [
        (32, 62, "CONTRIBUTIONS (1Y)", str(data["total_contributions"]), f"{metrics['active_days']} active days logged", t["accent_cyan"]),
        (264, 62, "PUBLIC REPOSITORIES", str(data["public_repos"]), f"{data['original_repos']} original builds", t["accent_blue"]),
        (32, 162, "ACTIVITY STREAK", streak_main, streak_sub, t["accent_violet"]),
        (264, 162, "GITHUB TENURE", tenure_main, tenure_sub, t["accent_emerald"]),
    ]

    tiles_svg = []
    for x, y, label, val, sub, accent in stat_tiles:
        tw, th = 218, 86
        tiles_svg.append(f"""  <g>
    <rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="10" fill="{t['panel_bg']}" stroke="{t['panel_border']}" stroke-width="1.1"/>
    <rect x="{x}" y="{y + 14}" width="3.5" height="32" rx="1.75" fill="{accent}" filter="url(#{uid}-glow)"/>
    <text x="{x + 16}" y="{y + 23}" font-family="{FONT_MONO}" font-size="9.8" font-weight="700" fill="{t['text_muted']}" letter-spacing="0.9">{esc(label)}</text>
    <text x="{x + 16}" y="{y + 56}" font-family="{FONT_SANS}" font-size="27" font-weight="800" fill="{t['text_primary']}">{esc(val)}</text>
    <text x="{x + 16}" y="{y + 74}" font-family="{FONT_MONO}" font-size="10.2" fill="{t['text_secondary']}">{esc(sub)}</text>
  </g>""")

    # Builder Rating Circular Gauge (right top)
    gx, gy, gr = 558, 105, 33
    circ = 2 * math.pi * gr
    dash_filled = circ * (metrics["score"] / 100.0)
    dash_rest = circ - dash_filled

    # Language Spectrum stacked bar (right bottom)
    bx, by, bw, bh = 516, 182, 300, 10
    top_langs = metrics["top_langs"]
    shown_pct_sum = sum(l["pct"] for l in top_langs) or 100.0
    bar_segments = []
    curr_x = float(bx)
    for idx, lang in enumerate(top_langs):
        seg_w = (lang["pct"] / shown_pct_sum) * bw
        if idx == len(top_langs) - 1:
            seg_w = max(0.0, (bx + bw) - curr_x)
        bar_segments.append(
            f'<rect x="{curr_x:.2f}" y="{by}" width="{max(2.0, seg_w):.2f}" height="{bh}" fill="{lang["color"]}"/>'
        )
        curr_x += seg_w

    # 2-column x 3-row legend with generous center gutter
    legend_svg = []
    for idx, lang in enumerate(top_langs):
        col = idx % 2
        row = idx // 2
        lx = 514 + col * 162
        ly = 210 + row * 19
        legend_svg.append(
            f'<circle cx="{lx + 4}" cy="{ly - 3.5}" r="3.8" fill="{lang["color"]}"/>'
            f'<text x="{lx + 14}" y="{ly}" font-family="{FONT_SANS}" font-size="11.2" font-weight="600" fill="{t["text_primary"]}">{esc(lang["display"])}</text>'
            f'<text x="{lx + 140}" y="{ly}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.4" fill="{t["text_secondary"]}">{lang["pct"]:.1f}%</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="PlasmaOneCode Engineering Telemetry and Language Spectrum">
{blueprint_shell_defs(uid, t, w, h, is_dark)}
  <defs>
    <clipPath id="{uid}-bar-clip">
      <rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="5" ry="5"/>
    </clipPath>
  </defs>
{blueprint_shell_bg(uid, t, w, h)}

  <!-- Top Schematic Metadata Header -->
  <g font-family="{FONT_MONO}" font-size="10.5" letter-spacing="1.4">
    <text x="32" y="34" fill="{t['accent_cyan']}" font-weight="700">SYS.02 // ENGINEERING TELEMETRY &amp; CODE SPECTRUM</text>
    <text x="828" y="34" text-anchor="end" fill="{t['text_muted']}">AUTO-SYNCED · GITHUB GRAPHQL · UTC+7</text>
  </g>
  <line x1="32" y1="45" x2="828" y2="45" stroke="url(#{uid}-divider)" stroke-width="1"/>

  <!-- Left 2x2 Metrics Grid -->
{"".join(tiles_svg)}

  <!-- Right Panel: Builder Rating + Language Spectrum -->
  <rect x="498" y="62" width="330" height="186" rx="10" fill="{t['panel_bg']}" stroke="{t['panel_border']}" stroke-width="1.1"/>

  <!-- Builder Tier Gauge -->
  <circle cx="{gx}" cy="{gy}" r="{gr}" fill="none" stroke="{t['ring_track']}" stroke-width="6.5"/>
  <circle cx="{gx}" cy="{gy}" r="{gr}" fill="none" stroke="url(#{uid}-plasma)" stroke-width="6.5"
          stroke-linecap="round" stroke-dasharray="{dash_filled:.1f} {dash_rest:.1f}"
          transform="rotate(-90 {gx} {gy})" filter="url(#{uid}-glow)"/>
  <text x="{gx}" y="{gy + 7}" text-anchor="middle" font-family="{FONT_SANS}" font-size="21" font-weight="800" fill="{t['text_primary']}">{esc(metrics['grade'])}</text>

  <text x="610" y="88" font-family="{FONT_MONO}" font-size="9.8" font-weight="700" fill="{t['text_muted']}" letter-spacing="1">BUILDER INDEX</text>
  <text x="610" y="111" font-family="{FONT_SANS}" font-size="18" font-weight="700" fill="{t['text_primary']}">{esc(metrics['tier'])}</text>
  <text x="610" y="129" font-family="{FONT_MONO}" font-size="10.2" fill="{t['text_secondary']}">{metrics['lang_count']} languages · {metrics['active_days']}d active</text>

  <line x1="516" y1="152" x2="816" y2="152" stroke="{t['panel_border']}" stroke-width="1"/>

  <!-- Code Spectrum Header & Stacked Bar -->
  <text x="516" y="172" font-family="{FONT_MONO}" font-size="9.8" font-weight="700" fill="{t['text_muted']}" letter-spacing="1">CODE SPECTRUM (ORIGINAL REPOS)</text>
  <text x="816" y="172" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{t['accent_cyan']}">TOP {len(top_langs)}</text>

  <rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="5" fill="{t['bar_track']}"/>
  <g clip-path="url(#{uid}-bar-clip)">
    {"".join(bar_segments)}
  </g>

  <!-- Language Legend -->
  {"".join(legend_svg)}
</svg>
"""


# ---------------------------------------------------------------------------
# Card 3: Contribution Waveform / Oscilloscope (860 x 252)
# ---------------------------------------------------------------------------

def smooth_clamped_path(points: list[tuple[float, float]], y_min: float, y_max: float) -> str:
    """Create a smooth monotonic-like cubic Bezier path that never overshoots y_min/y_max."""
    if not points:
        return ""
    if len(points) == 1:
        return f"M {points[0][0]:.1f} {points[0][1]:.1f}"

    d = [f"M {points[0][0]:.1f} {points[0][1]:.1f}"]
    n = len(points)
    for i in range(n - 1):
        p0 = points[max(0, i - 1)]
        p1 = points[i]
        p2 = points[i + 1]
        p3 = points[min(n - 1, i + 2)]

        # Smooth tangent with strict zero-baseline clamping so curve never dips below y_max
        dx = p2[0] - p1[0]
        if p1[1] == p2[1]:
            c1y = p1[1]
            c2y = p2[1]
        else:
            t1 = 0.0 if p1[1] >= y_max - 0.1 else (p2[1] - p0[1]) * 0.20
            t2 = 0.0 if p2[1] >= y_max - 0.1 else (p3[1] - p1[1]) * 0.20
            # Prevent overshoot at local extrema
            if (p1[1] <= p0[1] and p1[1] <= p2[1]) or (p1[1] >= p0[1] and p1[1] >= p2[1]):
                t1 = 0.0
            if (p2[1] <= p1[1] and p2[1] <= p3[1]) or (p2[1] >= p1[1] and p2[1] >= p3[1]):
                t2 = 0.0
            c1y = max(y_min, min(y_max, p1[1] + t1))
            c2y = max(y_min, min(y_max, p2[1] - t2))

        c1x = p1[0] + dx * 0.36
        c2x = p2[0] - dx * 0.36
        d.append(f"C {c1x:.1f} {c1y:.1f}, {c2x:.1f} {c2y:.1f}, {p2[0]:.1f} {p2[1]:.1f}")
    return " ".join(d)


def render_activity_svg(data: dict[str, Any], metrics: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    is_dark = mode == "dark"
    uid = f"wave-{mode}"
    w, h = 860, 260

    weeks = metrics["weeks"]
    n_weeks = len(weeks) or 1
    peak = max(metrics["peak_week"], 4)
    # Round Y-axis ceiling to nice multiple of 4 or 5
    y_ceil = int(math.ceil(peak / 5.0) * 5) if peak > 8 else 8

    # Plot box
    px0, px1 = 64.0, 822.0
    py0, py1 = 74.0, 178.0
    pw = px1 - px0
    ph = py1 - py0

    points: list[tuple[float, float]] = []
    for i, wk in enumerate(weeks):
        x = px0 + (i / max(1, n_weeks - 1)) * pw
        y = py1 - (wk["total"] / y_ceil) * ph
        points.append((x, y))

    line_d = smooth_clamped_path(points, py0, py1)
    area_d = f"{line_d} L {points[-1][0]:.1f} {py1:.1f} L {points[0][0]:.1f} {py1:.1f} Z" if points else ""

    # Y-axis horizontal calibration lines (0, 50%, 100%)
    y_grid_svg = []
    for frac in (0.0, 0.5, 1.0):
        gy = py1 - frac * ph
        val = int(round(frac * y_ceil))
        dash = "" if frac == 0.0 else ' stroke-dasharray="4 4"'
        y_grid_svg.append(
            f'<line x1="{px0:.0f}" y1="{gy:.1f}" x2="{px1:.0f}" y2="{gy:.1f}" '
            f'stroke="{t["wave_grid"]}" stroke-width="1"{dash}/>'
            f'<text x="{px0 - 10:.0f}" y="{gy + 3.5:.1f}" text-anchor="end" '
            f'font-family="{FONT_MONO}" font-size="9.5" fill="{t["text_muted"]}">{val}</text>'
        )

    # Month labels along X-axis (placed when month changes)
    month_svg = []
    seen_months: set[str] = set()
    last_label_x = -100.0
    for i, wk in enumerate(weeks):
        try:
            dt = datetime.fromisoformat(wk["start"])
            mkey = dt.strftime("%Y-%m")
            mlabel = dt.strftime("%b").upper()
        except Exception:
            continue
        x = points[i][0]
        if mkey not in seen_months and (x - last_label_x) >= 64:
            seen_months.add(mkey)
            last_label_x = x
            month_svg.append(
                f'<text x="{x:.1f}" y="{py1 + 17:.1f}" text-anchor="middle" '
                f'font-family="{FONT_MONO}" font-size="9.5" fill="{t["text_muted"]}">{mlabel}</text>'
            )

    # Active week points & peak highlight
    dots_svg = []
    peak_svg = ""
    peak_idx = metrics["peak_idx"]
    for i, (x, y) in enumerate(points):
        tot = weeks[i]["total"]
        if i == peak_idx and tot > 0:
            # Peak beacon + callout pill
            tag_x = min(max(x, px0 + 46), px1 - 46)
            peak_svg = f"""  <line x1="{x:.1f}" y1="{y:.1f}" x2="{x:.1f}" y2="{py1:.1f}" stroke="{t['accent_magenta']}" stroke-width="1.1" stroke-dasharray="3 3" opacity="0.8"/>
  <circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="{t['accent_magenta']}" opacity="0.22"/>
  <circle cx="{x:.1f}" cy="{y:.1f}" r="4.2" fill="{t['accent_magenta']}" stroke="{t['bg_mid']}" stroke-width="1.5" filter="url(#{uid}-glow)"/>
  <rect x="{tag_x - 36:.1f}" y="{max(52.0, y - 27):.1f}" width="72" height="18" rx="4" fill="{t['chip_bg']}" stroke="{t['accent_magenta']}" stroke-width="1"/>
  <text x="{tag_x:.1f}" y="{max(64.0, y - 15):.1f}" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.2" font-weight="700" fill="{t['text_primary']}">PEAK · {tot}</text>"""
        elif tot > 0:
            dots_svg.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.8" fill="{t["accent_cyan"]}" stroke="{t["bg_mid"]}" stroke-width="1"/>'
            )

    # Bottom 26-week mini pulse heat-strip
    strip_svg = []
    sx0 = 32.0
    cell_w, cell_gap = 12.0, 3.5
    for i, wk in enumerate(weeks):
        tot = wk["total"]
        if tot == 0:
            col = t["heat_0"]
        elif tot <= peak * 0.25:
            col = t["heat_1"]
        elif tot <= peak * 0.55:
            col = t["heat_2"]
        elif tot <= peak * 0.85:
            col = t["heat_3"]
        else:
            col = t["heat_4"]
        cx_cell = sx0 + i * (cell_w + cell_gap)
        strip_svg.append(
            f'<rect x="{cx_cell:.1f}" y="216" width="{cell_w:.1f}" height="12" rx="2.5" fill="{col}"/>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="PlasmaOneCode 26-Week Contribution Waveform">
{blueprint_shell_defs(uid, t, w, h, is_dark)}
  <defs>
    <linearGradient id="{uid}-area" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['accent_cyan']}" stop-opacity="0.34"/>
      <stop offset="65%" stop-color="{t['accent_violet']}" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="{t['accent_violet']}" stop-opacity="0.0"/>
    </linearGradient>
  </defs>
{blueprint_shell_bg(uid, t, w, h)}

  <!-- Top Schematic Metadata Header -->
  <g font-family="{FONT_MONO}" font-size="10.5" letter-spacing="1.4">
    <text x="32" y="34" fill="{t['accent_cyan']}" font-weight="700">SYS.03 // CONTRIBUTION WAVEFORM (26 WEEKS)</text>
    <text x="828" y="34" text-anchor="end" fill="{t['text_muted']}">{metrics['total_26w']} SIGNAL PULSES · OSCILLOSCOPE VIEW</text>
  </g>
  <line x1="32" y1="45" x2="828" y2="45" stroke="url(#{uid}-divider)" stroke-width="1"/>

  <!-- Y-Axis Grid & Labels -->
  {"".join(y_grid_svg)}

  <!-- Oscilloscope Area & Waveform Curve -->
  <path d="{area_d}" fill="url(#{uid}-area)"/>
  <path d="{line_d}" fill="none" stroke="url(#{uid}-plasma)" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" filter="url(#{uid}-glow)"/>

  <!-- Data Points & Peak Callout -->
  {"".join(dots_svg)}
  {peak_svg}

  <!-- Month Labels -->
  {"".join(month_svg)}

  <!-- Bottom Pulse Strip & Summary Readout -->
  <line x1="32" y1="205" x2="828" y2="205" stroke="{t['panel_border']}" stroke-width="1"/>
  {"".join(strip_svg)}
  <text x="828" y="226" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" fill="{t['text_secondary']}">
    ACTIVE WKS: <tspan fill="{t['text_primary']}" font-weight="700">{metrics['active_weeks']}/{n_weeks}</tspan>
    &#160;·&#160; PEAK WK: <tspan fill="{t['accent_cyan']}" font-weight="700">{metrics['peak_week']}</tspan>
    &#160;·&#160; MAX DAY: <tspan fill="{t['accent_violet']}" font-weight="700">{metrics['max_day']}</tspan>
  </text>
</svg>
"""


# ---------------------------------------------------------------------------
# Card 4..7: Individual Clickable Featured Project Blueprints (422 x 192)
# ---------------------------------------------------------------------------

def render_project_svg(proj: dict[str, Any], repo_info: dict[str, Any], mode: str, idx: int) -> str:
    t = THEMES[mode]
    is_dark = mode == "dark"
    uid = f"prj{idx}-{mode}"
    w, h = 422, 198

    accent_map = {
        "cyan": t["accent_cyan"],
        "violet": t["accent_violet"],
        "blue": t["accent_blue"],
        "magenta": t["accent_magenta"],
    }
    accent = accent_map.get(proj["accent"], t["accent_cyan"])

    primary_lang = repo_info.get("primary_language") or proj["tags"][0]
    lang_color = LANG_COLORS.get(primary_lang, accent)
    updated_label = format_updated_short(repo_info.get("updated_at", ""))
    stars = int(repo_info.get("stars") or 0)
    right_badge = f"★ {stars} · {updated_label}" if stars > 0 else f"UPD · {updated_label}"

    # Wrap summary cleanly into max 3 lines (~50 chars/line)
    wrapped = textwrap.wrap(proj["summary"], width=50)[:3]
    summary_svg = []
    for li, line in enumerate(wrapped):
        summary_svg.append(
            f'<text x="28" y="{88 + li * 16.5:.1f}" font-family="{FONT_SANS}" font-size="11.8" fill="{t["text_secondary"]}">{esc(line)}</text>'
        )

    # Tech tag pills
    tags_svg = []
    tx = 28
    for tag in proj["tags"][:3]:
        tw = max(56, len(tag) * 6.8 + 18)
        tags_svg.append(
            f'<rect x="{tx:.0f}" y="132" width="{tw:.0f}" height="21" rx="5" fill="{t["chip_bg"]}" stroke="{t["chip_border"]}" stroke-width="0.9"/>'
            f'<text x="{tx + tw / 2:.1f}" y="145.8" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" font-weight="600" fill="{t["badge_text"]}">{esc(tag)}</text>'
        )
        tx += tw + 8

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Featured Project {esc(proj['repo'])}">
{blueprint_shell_defs(uid, t, w, h, is_dark)}
{blueprint_shell_bg(uid, t, w, h, bracket_len=10, bracket_inset=8)}

  <!-- Top Category Neon Accent Bar -->
  <rect x="28" y="1" width="116" height="3" rx="1.5" fill="{accent}" filter="url(#{uid}-glow)"/>

  <!-- Schematic Header Row -->
  <g font-family="{FONT_MONO}" font-size="9.8" letter-spacing="1">
    <text x="28" y="31" fill="{accent}" font-weight="700">{esc(proj['code'])} // {esc(proj['category'])}</text>
    <text x="{w - 28}" y="31" text-anchor="end" fill="{t['text_muted']}">{esc(right_badge)}</text>
  </g>
  <line x1="28" y1="40" x2="{w - 28}" y2="40" stroke="{t['panel_border']}" stroke-width="1"/>

  <!-- Repository Title -->
  <text x="28" y="66" font-family="{FONT_SANS}" font-size="17" font-weight="800" fill="{t['text_primary']}" letter-spacing="-0.2">
    {esc(proj['repo'])}
  </text>

  <!-- Summary Lines -->
  {"".join(summary_svg)}

  <!-- Tech Tag Pills -->
  {"".join(tags_svg)}

  <!-- Footer Bar -->
  <line x1="28" y1="163" x2="{w - 28}" y2="163" stroke="{t['panel_border']}" stroke-width="0.9"/>
  <circle cx="34" cy="179" r="4.2" fill="{lang_color}"/>
  <text x="45" y="183" font-family="{FONT_MONO}" font-size="10.5" font-weight="600" fill="{t['text_secondary']}">{esc(primary_lang)}</text>
  <text x="{w - 28}" y="183" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" font-weight="700" fill="{accent}">OPEN REPO ↗</text>
</svg>
"""


# ---------------------------------------------------------------------------
# Main Entrypoint
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Plasma // Neon Blueprint profile SVGs.")
    parser.add_argument("--username", default=PROFILE_CONFIG["username"])
    parser.add_argument("--out-dir", default="assets")
    parser.add_argument("--seed-html", default=None, help="Optional saved GitHub profile HTML for offline/tokenless contribution seeding.")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    token = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    if token:
        print(f"[INFO] Fetching live GitHub GraphQL telemetry for @{args.username}...")
        data = fetch_via_graphql(args.username, token)
    else:
        print(f"[INFO] No GITHUB_TOKEN found; fetching public GitHub REST API for @{args.username}...")
        seed_path = Path(args.seed_html) if args.seed_html else None
        data = fetch_via_rest(args.username, seed_html=seed_path)

    metrics = compute_derived_metrics(data)
    print(
        f"[OK] Telemetry loaded: {data['total_contributions']} contribs (1y), "
        f"{metrics['active_days']} active days, {data['public_repos']} public repos, "
        f"grade={metrics['grade']} ({metrics['tier']})."
    )

    generated: list[Path] = []
    for mode in ("dark", "light"):
        files = {
            f"hero-{mode}.svg": render_hero_svg(data, metrics, mode),
            f"telemetry-{mode}.svg": render_telemetry_svg(data, metrics, mode),
            f"activity-{mode}.svg": render_activity_svg(data, metrics, mode),
        }
        for i, proj in enumerate(FEATURED_PROJECTS, start=1):
            rinfo = data["repos_map"].get(proj["repo"], {})
            files[f"project-{i}-{mode}.svg"] = render_project_svg(proj, rinfo, mode, i)

        for fname, svg_content in files.items():
            fpath = out_dir / fname
            fpath.write_text(svg_content, encoding="utf-8")
            generated.append(fpath)

    print(f"[DONE] Wrote {len(generated)} SVG assets into {out_dir.resolve()}.")


if __name__ == "__main__":
    main()
