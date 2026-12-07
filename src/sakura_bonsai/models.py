"""
Data models and seasonal configuration for Sakura Bonsai.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Tuple, Dict, Any

@dataclass
class BonsaiState:
    """Represents the complete state of a Sakura Bonsai."""
    username: str = "bonsai-user"
    contrib: int = 900          # Total contributions (determines branch growth & maturity)
    streak: int = 45            # Consecutive commit streak (determines blossoms, leaves, moss creep)
    longest_streak: int = 0     # Longest commit streak in the contribution window
    consistency_pct: float = 0.0 # Rolling active contribution days percentage (0-100)
    inactive: int = 0           # Days since last contribution (causes droop, drought fissures, scorching)
    data_source: str = "manual" # 'github_graphql', 'github_rest', 'mock', or 'manual'
    season: str = "auto"        # 'spring', 'summer', 'autumn', 'winter', or 'auto'
    theme: str = "Tokoname"     # 'Tokoname', 'Natural', 'JavaScript', 'Python', 'Rust', 'Go', 'Java', 'Dark'
    pack: str = "default"       # Art pack name or directory ('default', 'code', 'minimal', or custom path)
    festive: Optional[bool] = None # None: auto-detect (Dec 1 - Jan 6), True: force on, False: force off
    snow: bool = True           # Snow enabled in winter
    width: int = 1080
    height: int = 770
    fps: int = 10
    frames: int = 64            # 64 frames @ 10fps = 6.4s seamless loop matching demo speed
    scale: float = 1.0          # Export scale (e.g. 0.5 for 540x385, 1.0 for 1080x770)
    background: str = "transparent" # 'transparent', 'dark', 'light', or '#hex'
    languages: Dict[str, float] = field(default_factory=dict)

    def __post_init__(self):
        # Logical constraints matching bonsai rules
        if self.contrib < 0:
            self.contrib = 0
        if self.streak < 0:
            self.streak = 0
        if self.streak > self.contrib:
            self.streak = self.contrib
        if self.inactive < 0:
            self.inactive = 0
            
        # Resolve automatic season
        if self.season == "auto":
            self.season = resolve_season()
            
        # Resolve festive fairy lights (only auto-enable during Winter holiday dates)
        if self.festive is None:
            self.festive = (self.season == "winter") and is_festive_season()

    @property
    def stage_name(self) -> str:
        """Life stage of the tree."""
        if self.contrib < 50:
            return "Seedling"
        elif self.contrib < 300:
            return "Sapling"
        return "Bonsai"

    @property
    def is_dormant(self) -> bool:
        return (self.season == "winter" and not self.festive) or self.contrib < 10

def resolve_season(date: Optional[datetime] = None) -> str:
    """Determine the astronomical season from a date (Northern Hemisphere standard)."""
    dt = date or datetime.now()
    m = dt.month
    if m in (3, 4, 5):
        return "spring"
    elif m in (6, 7, 8):
        return "summer"
    elif m in (9, 10, 11):
        return "autumn"
    else:
        return "winter"

def is_festive_season(date: Optional[datetime] = None) -> bool:
    """True between December 1st and January 6th (Holiday Season)."""
    dt = date or datetime.now()
    m, d = dt.month, dt.day
    return (m == 12 and d >= 1) or (m == 1 and d <= 6)
