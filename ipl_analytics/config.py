"""Domain constants, canonical mappings, and cricket law definitions."""

from __future__ import annotations

from pathlib import Path

CRICSHEET_ZIP_URL = "https://cricsheet.org/downloads/ipl_male_csv2.zip"

DEFAULT_RAW_DIR = Path("data/raw")
DEFAULT_WAREHOUSE_DIR = Path("data/warehouse")
DEFAULT_WEB_DATA_DIR = Path("web_app/data")
DEFAULT_REPORTS_DIR = Path("reports")
DEFAULT_WEB_EXPORTS_DIR = Path("web_app/exports")
DEFAULT_DOCS_DIR = Path("docs")

AUTHOR_NAME = "Kshitij Shukla"
AUTHOR_ROLL_NO = "250032100652"
PROJECT_REPO_URL = "https://github.com/KshitijShukla69/HCL-Project.git"

SEASON_YEAR_OVERRIDES: dict[str, int] = {
    "2007/08": 2008,
    "2009/10": 2010,
    "2020/21": 2020,
}

TEAM_SPELLING_FIXES: dict[str, str] = {
    "Rising Pune Supergiants": "Rising Pune Supergiant",
}

CANONICAL_FRANCHISE_MAP: dict[str, str] = {
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
}

TEAM_SHORT_CODES: dict[str, str] = {
    "Chennai Super Kings": "CSK",
    "Deccan Chargers": "DCG",
    "Delhi Capitals": "DC",
    "Delhi Daredevils": "DD",
    "Gujarat Lions": "GL",
    "Gujarat Titans": "GT",
    "Kings XI Punjab": "KXIP",
    "Kochi Tuskers Kerala": "KTK",
    "Kolkata Knight Riders": "KKR",
    "Lucknow Super Giants": "LSG",
    "Mumbai Indians": "MI",
    "Pune Warriors": "PW",
    "Punjab Kings": "PBKS",
    "Rajasthan Royals": "RR",
    "Rising Pune Supergiant": "RPS",
    "Rising Pune Supergiants": "RPS",
    "Royal Challengers Bangalore": "RCB",
    "Royal Challengers Bengaluru": "RCB",
    "Sunrisers Hyderabad": "SRH",
}

FRANCHISE_PALETTE: dict[str, str] = {
    "Chennai Super Kings": "#D97706",
    "Mumbai Indians": "#0284C7",
    "Royal Challengers Bengaluru": "#DC2626",
    "Kolkata Knight Riders": "#6D28D9",
    "Sunrisers Hyderabad": "#EA580C",
    "Rajasthan Royals": "#DB2777",
    "Delhi Capitals": "#2563EB",
    "Punjab Kings": "#E11D48",
    "Gujarat Titans": "#0F766E",
    "Lucknow Super Giants": "#0891B2",
    "Deccan Chargers": "#475569",
    "Gujarat Lions": "#CA8A04",
    "Pune Warriors": "#334155",
    "Rising Pune Supergiant": "#7C3AED",
    "Kochi Tuskers Kerala": "#B45309",
}

VENUE_CANONICAL_MAP: dict[str, str] = {
    "Arun Jaitley Stadium, Delhi": "Arun Jaitley Stadium",
    "Brabourne Stadium, Mumbai": "Brabourne Stadium",
    "Dr DY Patil Sports Academy, Mumbai": "Dr DY Patil Sports Academy",
    "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium, Visakhapatnam": (
        "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium"
    ),
    "Eden Gardens, Kolkata": "Eden Gardens",
    "Himachal Pradesh Cricket Association Stadium, Dharamsala": (
        "Himachal Pradesh Cricket Association Stadium"
    ),
    "M Chinnaswamy Stadium, Bengaluru": "M Chinnaswamy Stadium",
    "M.Chinnaswamy Stadium": "M Chinnaswamy Stadium",
    "MA Chidambaram Stadium, Chepauk": "MA Chidambaram Stadium",
    "MA Chidambaram Stadium, Chepauk, Chennai": "MA Chidambaram Stadium",
    "Maharashtra Cricket Association Stadium, Pune": "Maharashtra Cricket Association Stadium",
    "Narendra Modi Stadium, Ahmedabad": "Narendra Modi Stadium",
    "Punjab Cricket Association IS Bindra Stadium, Mohali": (
        "Punjab Cricket Association IS Bindra Stadium"
    ),
    "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh": (
        "Punjab Cricket Association IS Bindra Stadium"
    ),
    "Punjab Cricket Association Stadium, Mohali": (
        "Punjab Cricket Association IS Bindra Stadium"
    ),
    "Rajiv Gandhi International Stadium, Uppal": "Rajiv Gandhi International Stadium",
    "Rajiv Gandhi International Stadium, Uppal, Hyderabad": "Rajiv Gandhi International Stadium",
    "Sawai Mansingh Stadium, Jaipur": "Sawai Mansingh Stadium",
    "Wankhede Stadium, Mumbai": "Wankhede Stadium",
}

BOWLER_WICKET_KINDS: frozenset[str] = frozenset(
    {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}
)

BENCHMARK_PLAYERS: tuple[str, ...] = (
    "V Kohli",
    "RG Sharma",
    "DA Warner",
    "MS Dhoni",
    "JJ Bumrah",
)


def parse_season_year(season_label: object) -> int:
    """Convert raw Cricsheet season strings (e.g. '2007/08') into integer IPL year."""
    text = str(season_label).strip()
    if text in SEASON_YEAR_OVERRIDES:
        return SEASON_YEAR_OVERRIDES[text]
    if "/" in text:
        return int(text.split("/", maxsplit=1)[0])
    return int(text)


def standardize_team(name: object) -> str | None:
    """Fix historical spelling duplicates while preserving era team identity."""
    if name is None:
        return None
    cleaned = str(name).strip()
    if not cleaned:
        return None
    return TEAM_SPELLING_FIXES.get(cleaned, cleaned)


def resolve_franchise(team_name: str) -> str:
    """Map an era team name to its modern canonical franchise name."""
    return CANONICAL_FRANCHISE_MAP.get(team_name, team_name)


def standardize_venue(venue_name: object) -> str:
    """Normalize stadium name variants and remove trailing city suffixes."""
    cleaned = str(venue_name).strip()
    return VENUE_CANONICAL_MAP.get(cleaned, cleaned)


def classify_phase(over_num: int, inning: int) -> str:
    """Map an over and inning number to Powerplay, Middle, Death, or Super Over."""
    if inning > 2:
        return "Super Over"
    if over_num <= 5:
        return "Powerplay"
    if over_num <= 14:
        return "Middle"
    return "Death"
