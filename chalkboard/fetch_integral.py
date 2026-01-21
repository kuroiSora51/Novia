import os
from pathlib import Path

import requests

SUPABASE_URL = "https://btulehndzikuesmrzmhd.supabase.co"
SUPABASE_ANON_KEY = os.getenv("DI_SUPABASE_KEY")  # put the anon key here


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def fetch_daily_integral(day: int, difficulty: str, timeout_s: float = 10.0) -> dict:
    load_env(Path(__file__).with_name(".env"))
    difficulty = difficulty.upper()

    url = f"{SUPABASE_URL}/rest/v1/daily_integrals"
    params = {
        "select": "day,difficulty,puzzle_data",
        "difficulty": f"eq.{difficulty}",
        "day": f"eq.{day}",
    }

    anon_key = os.getenv("DI_SUPABASE_KEY")
    if not anon_key:
        raise RuntimeError("Missing DI_SUPABASE_KEY in environment (.env).")

    headers = {
        "accept": "application/json",
        "accept-profile": "public",
        "apikey": anon_key,
        "authorization": f"Bearer {anon_key}",
        "origin": "https://dailyintegral.com",
        "referer": "https://dailyintegral.com/",
        "user-agent": "Mozilla/5.0",
    }

    r = requests.get(url, params=params, headers=headers, timeout=timeout_s)
    # helpful debugging if it fails:
    if r.status_code != 200:
        raise RuntimeError(f"{r.status_code} {r.reason}: {r.text}")

    rows = r.json()
    if not rows:
        raise RuntimeError(f"No row returned for day={day}, difficulty={difficulty}")

    row = rows[0]
    puzzle = row.get("puzzle_data") or {}
    latex = puzzle.get("latex")

    return {"day": row["day"], "difficulty": row["difficulty"], "latex": latex, "raw": row}



# day, difficulty, raw
# inside raw -> puzzle_data -> answerPretty

if __name__ == "__main__":
    d = fetch_daily_integral(128, "HARD")
    ans = f"The problem is {d["latex"]} and the answer is {d["raw"]["puzzle_data"]["answerPretty"]}"
    print(ans)