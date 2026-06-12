"""
pokemon_pairs.py

Generates all type pairs from a selected set of types and finds Pokémon
that match each pair.
"""

import csv
from itertools import combinations
from pathlib import Path
from collections import defaultdict

# Selected types for the game
SELECTED_TYPES = [
    "water","grass","ground","flying","psychic","bug","rock","steel"
]

DATA_DIR = Path(__file__).parent / "data"
POKEMON_CSV = DATA_DIR / "pokemon_types.csv"


def load_pokemon_data(csv_path, max_dex=None):
    """Load Pokémon data from CSV file.
    
    Args:
        csv_path: Path to the pokemon_types.csv file
        max_dex: Maximum National Dex number to include (None for all)
    """
    pokemon_by_types = defaultdict(list)
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            number = int(row['number'])
            # Skip if max_dex is set and this pokémon exceeds it
            if max_dex is not None and number > max_dex:
                continue
            
            name = row['name']
            types = [t.strip() for t in row['types'].split(',')]
            
            # Convert types to a sorted tuple for consistent lookup
            type_pair = tuple(sorted(types))
            pokemon_by_types[type_pair].append(name)
    
    return pokemon_by_types


def main():
    """Generate type pairs and find matching Pokémon."""
    
    # Load Pokémon data (up to generation 6 = Dex #1-649)
    pokemon_by_types = load_pokemon_data(POKEMON_CSV, max_dex=649)
    
    # Generate all pairs from selected types
    pairs = list(combinations(SELECTED_TYPES, 2))
    
    print(f"Selected types: {', '.join(SELECTED_TYPES)}")
    print(f"Total pairs: {len(pairs)}\n")
    print("=" * 70)
    
    # For each pair, find matching Pokémon
    pair_count = 0
    for type1, type2 in sorted(pairs):
        pair = tuple(sorted([type1, type2]))
        pokemons = pokemon_by_types.get(pair, [])
        
        pair_count += 1
        print(f"\n{pair_count}. {type1.capitalize()} / {type2.capitalize()}")
        print("-" * 70)
        
        if pokemons:
            print(f"   {', '.join(pokemons)}")
        else:
            print("   ❌ No Pokémon found with these types")
    
    # Summary
    print("\n" + "=" * 70)
    print(f"\nSummary:")
    print(f"Total type pairs: {len(pairs)}")
    
    pairs_with_pokemon = sum(
        1 for pair in pairs 
        if pokemon_by_types.get(tuple(sorted(pair)), [])
    )
    pairs_without_pokemon = len(pairs) - pairs_with_pokemon
    
    print(f"Pairs with Pokémon: {pairs_with_pokemon}")
    print(f"Pairs without Pokémon: {pairs_without_pokemon}")


if __name__ == "__main__":
    main()
