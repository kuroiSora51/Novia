from dataclasses import dataclass
from typing import Callable

from PySide6.QtWidgets import QWidget


@dataclass(frozen=True)
class HubPage:
    name: str
    title: str
    hotspot: str
    factory: Callable[[], QWidget]
