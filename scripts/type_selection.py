"""
type_selection.py

1. Downloads all Pokémon data from PokéAPI (cached as data/pokemon_types.csv).
2. Iterates over all C(18,8) = 43 758 possible sets of 8 types.
3. Scores each set by how many of its C(8,2) = 28 type-pair slots are covered
   by at least one real dual-type Pokémon.
4. Saves ranked results to data/type_set_scores.csv.
"""

import csv
import itertools
from collections import defaultdict
from pathlib import Path

import requests

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# All 18 main-series Pokémon types (lowercase, matches PokéAPI slugs)
ALL_TYPES = [
    "normal", "fire", "water", "electric", "grass", "ice",
    "fighting", "poison", "ground", "flying", "psychic", "bug",
    "rock", "ghost", "dragon", "dark", "steel", "fairy",
]

# National Pokédex range to include (forms/megas have IDs > 10 000 in PokéAPI)
MIN_DEX = 1
MAX_DEX = 649#649  # Gen 1–9 base-form Pokémon

DATA_DIR = Path(__file__).parent / "data"
POKEMON_CSV = DATA_DIR / "pokemon_types.csv"
SCORES_CSV = DATA_DIR / "type_set_scores.csv"

POKEAPI_TYPE_URL = "https://pokeapi.co/api/v2/type/{}"


# ---------------------------------------------------------------------------
# Data download
# ---------------------------------------------------------------------------

def _id_from_url(url: str) -> int | None:
    """Extract the numeric ID from a PokéAPI resource URL."""
    try:
        return int(url.rstrip("/").rsplit("/", 1)[-1])
    except (ValueError, IndexError):
        return None


def download_pokemon_data() -> list[tuple[int, str, list[str]]]:
    """
    Fetch all Pokémon types from PokéAPI via the 18 type endpoints (much
    faster than fetching each Pokémon individually).

    Returns a sorted list of (dex_number, name, [type, ...]).
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # pokemon_name -> set of type slugs
    types_by_pokemon: dict[str, set[str]] = defaultdict(set)
    # pokemon_name -> dex id
    id_by_pokemon: dict[str, int] = {}

    print("Downloading Pokémon type data from PokéAPI …")
    for type_name in ALL_TYPES:
        print(f"  › {type_name}")
        response = requests.get(POKEAPI_TYPE_URL.format(type_name), timeout=30)
        response.raise_for_status()
        data = response.json()

        for entry in data["pokemon"]:
            p = entry["pokemon"]
            name: str = p["name"]
            pid = _id_from_url(p["url"])
            if pid is None or not (MIN_DEX <= pid <= MAX_DEX):
                continue  # skip forms, megas, etc.
            types_by_pokemon[name].add(type_name)
            id_by_pokemon.setdefault(name, pid)

    rows: list[tuple[int, str, list[str]]] = [
        (id_by_pokemon[name], name, sorted(types))
        for name, types in types_by_pokemon.items()
    ]
    rows.sort(key=lambda r: r[0])

    with open(POKEMON_CSV, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["number", "name", "types"])
        for pid, name, types in rows:
            writer.writerow([pid, name, ",".join(types)])

    print(f"  Saved {len(rows)} Pokémon → {POKEMON_CSV}\n")
    return rows


def load_pokemon_data() -> list[tuple[int, str, list[str]]]:
    """Load Pokémon data from the cached CSV."""
    rows: list[tuple[int, str, list[str]]] = []
    with open(POKEMON_CSV, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rows.append((int(row["number"]), row["name"], row["types"].split(",")))
    return rows


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def build_covered_pairs(
    pokemon_data: list[tuple[int, str, list[str]]],
) -> set[frozenset[str]]:
    """
    Return the set of dual-type combinations that have at least one Pokémon.
    Single-type Pokémon are excluded (they don't fill a pair slot).
    """
    covered: set[frozenset[str]] = set()
    for _, _, types in pokemon_data:
        if len(types) == 2:
            covered.add(frozenset(types))
    return covered


def score_type_set(
    type_set: tuple[str, ...],
    covered_pairs: set[frozenset[str]],
) -> int:
    """
    Count how many of the C(8,2)=28 type-pair slots within *type_set* are
    covered by at least one real dual-type Pokémon.
    """
    return sum(
        1
        for t1, t2 in itertools.combinations(type_set, 2)
        if frozenset((t1, t2)) in covered_pairs
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    # ── 1. Load or download Pokémon data ──────────────────────────────────
    if POKEMON_CSV.exists():
        print(f"Using cached data from {POKEMON_CSV}")
        pokemon_data = load_pokemon_data()
    else:
        pokemon_data = download_pokemon_data()

    print(f"Pokémon loaded: {len(pokemon_data)}")

    # ── 2. Build covered dual-type pairs ──────────────────────────────────
    covered_pairs = build_covered_pairs(pokemon_data)
    print(f"Distinct dual-type combinations with a real Pokémon: {len(covered_pairs)}")

    # ── 3. Score every combination of 8 types ─────────────────────────────
    total_combinations = 43_758  # C(18, 8)
    print(f"\nScoring all {total_combinations:,} possible sets of 8 types …")

    results: list[tuple[int, tuple[str, ...]]] = []
    for i, type_set in enumerate(itertools.combinations(ALL_TYPES, 8), 1):
        score = score_type_set(type_set, covered_pairs)
        results.append((score, type_set))
        if i % 5000 == 0:
            print(f"  {i:>6,} / {total_combinations:,} done …")

    results.sort(key=lambda r: r[0], reverse=True)

    # ── 4. Save ranked results ─────────────────────────────────────────────
    with open(SCORES_CSV, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["score", "types"])
        for score, type_set in results:
            writer.writerow([score, ",".join(type_set)])

    print(f"\nResults saved → {SCORES_CSV}")

    # ── 5. Print top 10 ───────────────────────────────────────────────────
    print("\nTop 10 type sets (score = pairs with a real dual-type Pokémon / 28):")
    print(f"{'Rank':>4}  {'Score':>5}  Types")
    print("-" * 60)
    for rank, (score, type_set) in enumerate(results[:10], 1):
        print(f"{rank:>4}  {score:>4}/28  {', '.join(type_set)}")


if __name__ == "__main__":
    main()
