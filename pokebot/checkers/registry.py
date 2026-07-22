"""Map retailer names to checker instances (one shared instance per retailer)."""
from __future__ import annotations

from typing import Dict

from .base import BaseChecker
from .pokemoncenter import PokemonCenterChecker
from .target import TargetChecker
from .walmart import WalmartChecker

_CHECKER_CLASSES = {
    "target": TargetChecker,
    "walmart": WalmartChecker,
    "pokemoncenter": PokemonCenterChecker,
}


def build_checkers() -> Dict[str, BaseChecker]:
    return {name: cls() for name, cls in _CHECKER_CLASSES.items()}
