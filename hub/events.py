import json
from pathlib import Path


_ROOT = Path(__file__).resolve().parent.parent
_STATE_PATH = _ROOT / "event_state.json"
EVENT2_DIALOG = [
    ("luna", "Luna", "Yen! Those look ugly in the wall"),
    ("yen", "Yen", "Im too lazy to take them off, auuu"),
    ("luna", "Luna", "Mama help, talk to him :("),
]
EVENT3_DIALOG = [
    ("yen", "Yen", "fine I'll do it"),
]


class EventManager:
    def __init__(self, state_path: Path = _STATE_PATH):
        self._state_path = state_path
        self._state = self._load_state()

    def _load_state(self) -> dict:
        if self._state_path.exists():
            try:
                data = json.loads(self._state_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
        return {
            "active_event": "event1",
            "completed": [],
            "event2_dialog_index": 0,
            "event2_intro_pending": False,
            "event2_challenged": False,
            "event3_dialog_index": 0,
            "event3_intro_pending": False,
        }

    def _save_state(self) -> None:
        self._state_path.write_text(json.dumps(self._state, indent=2), encoding="utf-8")

    def is_active(self, name: str) -> bool:
        return self._state.get("active_event") == name

    def start(self, name: str) -> None:
        self._state["active_event"] = name
        if name == "event2":
            self._state["event2_dialog_index"] = 0
            self._state["event2_intro_pending"] = True
            self._state["event2_challenged"] = False
        elif name == "event3":
            self._state["event3_dialog_index"] = 0
            self._state["event3_intro_pending"] = True
        self._save_state()

    def complete(self, name: str) -> None:
        completed = set(self._state.get("completed") or [])
        completed.add(name)
        self._state["completed"] = sorted(completed)
        if self._state.get("active_event") == name:
            self._state["active_event"] = None
        self._save_state()

    def complete_event1_start_event2(self) -> None:
        completed = set(self._state.get("completed") or [])
        completed.add("event1")
        self._state["completed"] = sorted(completed)
        self.start("event2")

    def complete_event2_start_event3(self) -> None:
        completed = set(self._state.get("completed") or [])
        completed.add("event2")
        self._state["completed"] = sorted(completed)
        self.start("event3")

    def should_open_event2_intro(self) -> bool:
        return self.is_active("event2") and bool(self._state.get("event2_intro_pending"))

    def event2_intro_opened(self) -> None:
        self._state["event2_intro_pending"] = False
        self._save_state()

    def event2_dialog_line(self) -> tuple[str, str, str] | None:
        if not self.is_active("event2"):
            return None
        index = int(self._state.get("event2_dialog_index") or 0)
        if index >= len(EVENT2_DIALOG):
            return None
        return EVENT2_DIALOG[index]

    def advance_event2_dialog(self) -> tuple[str, str, str] | None:
        line = self.event2_dialog_line()
        if line:
            self._state["event2_dialog_index"] = int(self._state.get("event2_dialog_index") or 0) + 1
            self._save_state()
        return line

    def event2_dialog_done(self) -> bool:
        return self.is_active("event2") and int(self._state.get("event2_dialog_index") or 0) >= len(EVENT2_DIALOG)

    def event2_challenge_started(self) -> bool:
        return self.is_active("event2") and bool(self._state.get("event2_challenged"))

    def start_event2_challenge(self) -> None:
        if not self.is_active("event2"):
            return
        self._state["event2_challenged"] = True
        self._save_state()

    def should_open_event3_intro(self) -> bool:
        return self.is_active("event3") and bool(self._state.get("event3_intro_pending"))

    def event3_intro_opened(self) -> None:
        self._state["event3_intro_pending"] = False
        self._save_state()

    def event3_dialog_line(self) -> tuple[str, str, str] | None:
        if not self.is_active("event3"):
            return None
        index = int(self._state.get("event3_dialog_index") or 0)
        if index >= len(EVENT3_DIALOG):
            return None
        return EVENT3_DIALOG[index]

    def advance_event3_dialog(self) -> tuple[str, str, str] | None:
        line = self.event3_dialog_line()
        if line:
            self._state["event3_dialog_index"] = int(self._state.get("event3_dialog_index") or 0) + 1
            self._save_state()
        return line

    def event1_wall_photos(self) -> list[Path]:
        event_dir = _ROOT / "Event1"
        return [
            event_dir / "L.jpg",
            event_dir / "O.jpg",
            event_dir / "O.jpg",
            event_dir / "K.png",
            event_dir / "U.webp",
            event_dir / "P.png",
        ]
