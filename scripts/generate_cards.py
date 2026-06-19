"""
Generate Pokemon Raiders encounter cards (PNG + printable PDF).

Produces:
- Individual PNG card files
- A4 PDF sheets with multiple cards per page (63mm × 88mm cards)

Card types:
"""

from __future__ import annotations

import argparse
import csv
import math
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont
import requests


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "scripts" / "data"
POKEMON_CSV = DATA_DIR / "pokemon_types.csv"
README_PATH = ROOT_DIR / "README.md"
SELECTED_POKEMONS_DIR = ROOT_DIR / "selected_pokemons"
OUTPUT_DIR = ROOT_DIR / "output"
CARD_IMAGES_DIR = SELECTED_POKEMONS_DIR / "images"
TYPE_ICON_DIR = DATA_DIR / "type_icons"

TYPE_ICON_FILENAMES = {
    "water": "Water icon SwSh.png",
    "grass": "Grass icon SwSh.png",
    "ground": "Ground icon SwSh.png",
    "flying": "Flying icon SwSh.png",
    "psychic": "Psychic icon SwSh.png",
    "bug": "Bug icon SwSh.png",
    "rock": "Rock icon SwSh.png",
    "steel": "Steel icon SwSh.png",
    "ice": "Ice icon SwSh.png",
    "electric": "Electric icon SwSh.png",
    "fighting": "Fighting icon SwSh.png",
    "fire": "Fire icon SwSh.png",
    "poison": "Poison icon SwSh.png",
}

TYPE_ICON_URL = "https://bulbapedia.bulbagarden.net/wiki/Special:Redirect/file/{}"
MOVE_TUTOR_ICON_FILENAME = "TM_artwork_RTDX.png"


# ─────────────────────────────────────────────────────────────────────────
# Type colors (standard Pokemon type palette)
# ─────────────────────────────────────────────────────────────────────────

TYPE_COLORS = {
    "water": (0x31, 0x99, 0xFB),      # Blue
    "grass": (0x78, 0xC8, 0x50),      # Green
    "ground": (0xE0, 0xC0, 0x68),     # Tan/brown
    "flying": (0xA8, 0x90, 0xFF),     # Purple-ish
    "psychic": (0xF8, 0x5B, 0x88),    # Pink/Magenta
    "bug": (0xA8, 0xB8, 0x20),        # Olive
    "rock": (0xB8, 0xA0, 0x38),       # Gray-brown
    "steel": (0xB8, 0xB8, 0xD0),      # Gray
    # Attack types used in this project.
    "ice": (0x98, 0xD8, 0xD8),        # Light blue/cyan
    "electric": (0xF8, 0xD8, 0x30),   # Yellow
    "fighting": (0xC0, 0x30, 0x28),   # Dark red
    "fire": (0xF0, 0x80, 0x30),       # Orange-red
    "poison": (0xA0, 0x40, 0xA0),     # Purple
}

WILDCARD_COLOR = (0xCC, 0xCC, 0xCC)   # Gray for joker/wildcard
CARD_BORDER_COLOR = (0, 0, 0)
CARD_BORDER_STROKE_MM = 2
MEDAL_RADIUS_MM = 10


# ─────────────────────────────────────────────────────────────────────────
# Data structures
# ─────────────────────────────────────────────────────────────────────────

class CardCategory(Enum):
    SINGLE_TYPE = "single_type"
    DUAL_TYPE = "dual_type"
    WEAKNESS = "weakness"
    RESISTANT = "resistant"
    JOKER = "joker"
    TUTOR = "tutor"


@dataclass
class Pokemon:
    name: str
    dex_number: int
    types: list[str]  # 1 or 2 types
    category: CardCategory
    weakness: Optional[str] = None  # Only for WEAKNESS category
    weakness_number: Optional[int] = None  # e.g., 1 for "ground 1"
    resistance: Optional[str] = None  # Only for RESISTANT category
    resistance_number: Optional[int] = None  # e.g., 4 for "fire 4"


@dataclass
class TutorCard:
    name: str
    description: str
    attack_power: int
    count: int  # 6 for all TMs


# ─────────────────────────────────────────────────────────────────────────
# Utilities
# ─────────────────────────────────────────────────────────────────────────

def load_pokemon_data() -> dict[str, tuple[int, list[str]]]:
    """Load Pokemon name -> (dex_number, [types]) from CSV."""
    result = {}
    with open(POKEMON_CSV, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row['name'].lower()
            dex = int(row['number'])
            types = [t.strip().lower() for t in row['types'].split(',')]
            result[name] = (dex, types)
    return result


def read_pokemon_list(filepath: Path) -> list[str]:
    """Read Pokemon names from a text file (one per line)."""
    names = []
    for line in filepath.read_text(encoding='utf-8').splitlines():
        name = line.strip()
        if name and not name.startswith('#'):
            names.append(name.lower())
    return names


def load_attack_type_powers(readme_path: Path) -> dict[str, int]:
    """Load attack type -> power mapping from the README basic attacks section."""
    mapping: dict[str, int] = {}
    for line in readme_path.read_text(encoding='utf-8').splitlines():
        stripped = line.strip()
        if not stripped.startswith("+"):
            continue

        parts = stripped[1:].strip().split()
        if len(parts) != 2:
            continue

        try:
            power = int(parts[0])
        except ValueError:
            continue

        attack_type = parts[1].lower()
        mapping[attack_type] = power

    return mapping


def load_selected_pokemon(pokemon_data: dict) -> list[Pokemon]:
    """Load all selected Pokemon and categorize them."""
    pokemons: list[Pokemon] = []
    attack_type_powers = load_attack_type_powers(README_PATH)

    # Single-type
    single_types = read_pokemon_list(SELECTED_POKEMONS_DIR / "selected_single_type.txt")
    for name in single_types:
        if name in pokemon_data:
            dex, types = pokemon_data[name]
            pokemons.append(Pokemon(name, dex, types, CardCategory.SINGLE_TYPE))

    # Dual-type
    dual_types = read_pokemon_list(SELECTED_POKEMONS_DIR / "selected_pairs.txt")
    for name in dual_types:
        if name in pokemon_data:
            dex, types = pokemon_data[name]
            pokemons.append(Pokemon(name, dex, types, CardCategory.DUAL_TYPE))

    # Weakness
    weaknesses = {
        "snorlax": "fighting",
        "togepi": "poison",
        "dragonite": "ice",
    }
    resistances = {
        "ninetales": "fire",
        "jolteon": "electric",
    }
    weak_types = read_pokemon_list(SELECTED_POKEMONS_DIR / "selected_weak.txt")
    for name in weak_types:
        if name in pokemon_data:
            dex, types = pokemon_data[name]
            weakness = weaknesses.get(name, "unknown")
            weak_num = attack_type_powers.get(weakness, 1)
            pokemons.append(Pokemon(
                name, dex, types, CardCategory.WEAKNESS,
                weakness=weakness, weakness_number=weak_num
            ))

    # Resistance
    resistant_types = read_pokemon_list(SELECTED_POKEMONS_DIR / "selected_resistant.txt")
    for name in resistant_types:
        if name in pokemon_data:
            dex, types = pokemon_data[name]
            resistance = resistances.get(name, "unknown")
            resist_num = attack_type_powers.get(resistance, 1)
            pokemons.append(Pokemon(
                name, dex, types, CardCategory.RESISTANT,
                resistance=resistance, resistance_number=resist_num
            ))

    # Joker
    jokers = read_pokemon_list(SELECTED_POKEMONS_DIR / "selected_joker.txt")
    for name in jokers:
        if name in pokemon_data:
            dex, types = pokemon_data[name]
            pokemons.append(Pokemon(name, dex, types, CardCategory.JOKER))

    return pokemons


# ─────────────────────────────────────────────────────────────────────────
# Card rendering
# ─────────────────────────────────────────────────────────────────────────

def mm_to_px(mm: float, dpi: int = 300) -> int:
    """Convert millimeters to pixels at given DPI."""
    return int(mm * dpi / 25.4)


def get_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a system font with a fallback to Pillow's default font."""
    candidates = [
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def get_fitted_font(
    text: str,
    max_width_px: int,
    max_height_px: int,
    initial_size_px: int,
    min_size_px: int,
    *,
    bold: bool = False,
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Return the largest font size that fits the given bounding box."""
    for size in range(initial_size_px, min_size_px - 1, -1):
        font = get_font(size, bold=bold)
        left, top, right, bottom = font.getbbox(text)
        text_w = right - left
        text_h = bottom - top
        if text_w <= max_width_px and text_h <= max_height_px:
            return font
    return get_font(min_size_px, bold=bold)


def get_fitted_multiline_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_width_px: int,
    max_height_px: int,
    initial_size_px: int,
    min_size_px: int,
    *,
    bold: bool = False,
    spacing_px: int = 4,
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Return the largest font size that fits a multiline text box."""
    for size in range(initial_size_px, min_size_px - 1, -1):
        font = get_font(size, bold=bold)
        left, top, right, bottom = draw.multiline_textbbox(
            (0, 0),
            text,
            font=font,
            align="center",
            spacing=spacing_px,
        )
        text_w = right - left
        text_h = bottom - top
        if text_w <= max_width_px and text_h <= max_height_px:
            return font
    return get_font(min_size_px, bold=bold)


def get_type_icon(type_name: str, max_size_px: int) -> Image.Image | None:
    """Load a cached Bulbapedia type symbol icon, downloading it if needed."""
    filename = TYPE_ICON_FILENAMES.get(type_name)
    if not filename:
        return None

    TYPE_ICON_DIR.mkdir(parents=True, exist_ok=True)
    local_path = TYPE_ICON_DIR / f"{type_name}.png"

    if not local_path.exists():
        response = requests.get(
            TYPE_ICON_URL.format(filename.replace(" ", "%20")),
            timeout=30,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        response.raise_for_status()
        local_path.write_bytes(response.content)

    icon = Image.open(local_path).convert("RGBA")
    source_pixels = icon.load()
    white_only = Image.new("RGBA", icon.size, (255, 255, 255, 0))
    target_pixels = white_only.load()

    for y in range(icon.height):
        for x in range(icon.width):
            red, green, blue, alpha = source_pixels[x, y]
            if alpha == 0:
                continue

            whiteness = min(red, green, blue)
            if whiteness < 215:
                continue

            normalized_alpha = int(alpha * ((whiteness - 215) / 40))
            if normalized_alpha <= 0:
                continue

            target_pixels[x, y] = (255, 255, 255, min(255, normalized_alpha))

    icon = white_only
    icon = icon.resize((max_size_px, max_size_px), Image.Resampling.LANCZOS)
    return icon


def get_move_tutor_icon(max_size_px: int) -> Image.Image | None:
    """Load move tutor icon, downloading it from Bulbapedia if needed."""
    TYPE_ICON_DIR.mkdir(parents=True, exist_ok=True)
    local_path = TYPE_ICON_DIR / "move_tutor.png"

    if not local_path.exists():
        response = requests.get(
            TYPE_ICON_URL.format(MOVE_TUTOR_ICON_FILENAME.replace(" ", "%20")),
            timeout=30,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        response.raise_for_status()
        local_path.write_bytes(response.content)

    try:
        icon = Image.open(local_path).convert("RGBA")
        icon.thumbnail((max_size_px, max_size_px), Image.Resampling.LANCZOS)
        return icon
    except Exception:
        return None


def draw_regular_polygon(
    draw: ImageDraw.ImageDraw,
    center_x: float,
    center_y: float,
    radius: float,
    sides: int,
    fill: tuple,
    outline: tuple = None,
    width: int = 1,
    rotation_radians: float = 0.0,
) -> None:
    """Draw a regular polygon centered at the given point."""
    points = [
        (
            center_x + radius * math.cos((2 * math.pi * i / sides) + rotation_radians),
            center_y + radius * math.sin((2 * math.pi * i / sides) + rotation_radians),
        )
        for i in range(sides)
    ]
    draw.polygon(points, fill=fill, outline=outline, width=width)


def create_soft_gradient(width_px: int, height_px: int) -> Image.Image:
    """Create a soft top-to-bottom background gradient similar to the mockup."""
    top = (220, 241, 248)
    mid = (240, 251, 231)
    bottom = (232, 255, 188)
    gradient = Image.new("RGB", (width_px, height_px), color=top)
    pixels = gradient.load()

    for y in range(height_px):
        ratio = y / max(1, height_px - 1)
        if ratio < 0.55:
            local = ratio / 0.55
            start = top
            end = mid
        else:
            local = (ratio - 0.55) / 0.45
            start = mid
            end = bottom

        color = tuple(int(start[i] + (end[i] - start[i]) * local) for i in range(3))
        for x in range(width_px):
            pixels[x, y] = color

    return gradient


def draw_medal_hexagon(
    image: Image.Image,
    draw: ImageDraw.ImageDraw,
    center_x: float,
    center_y: float,
    type_name: str,
    dpi: int = 300,
) -> None:
    """Draw a medal octagon with 2.5 cm total width and a Let's Go type symbol."""
    hex_radius = mm_to_px(MEDAL_RADIUS_MM, dpi)
    color = TYPE_COLORS.get(type_name, WILDCARD_COLOR)
    draw_regular_polygon(
        draw,
        center_x,
        center_y,
        hex_radius,
        sides=8,
        fill=color,
        outline=(0, 0, 0),
        width=6,
        rotation_radians=math.pi / 8,
    )
    if type_name == "wildcard":
        question_mark_size = hex_radius*1.5
        font = get_font(question_mark_size, bold=True)
        draw.text((center_x, center_y), "?", fill=(255, 255, 255), anchor="mm", font=font)
        return

    icon = get_type_icon(type_name, max_size_px=int(hex_radius * 1.6))
    if icon is not None:
        icon_x = int(center_x - icon.width / 2)
        icon_y = int(center_y - icon.height / 2)
        image.paste(icon, (icon_x, icon_y), icon)
        return

    fallback_font = get_font(max(16, int(hex_radius * 0.28)), bold=True)
    draw.text((center_x, center_y), type_name[:3].upper(), fill=(255, 255, 255), anchor="mm", font=fallback_font)


def draw_name_tag(
    image: Image.Image,
    text: str,
    *,
    side: str,
    dpi: int = 300,
) -> None:
    """Draw a vertical rounded name tag in a card corner."""
    tag_width = mm_to_px(27, dpi)
    tag_height = mm_to_px(8, dpi)
    margin = mm_to_px(CARD_BORDER_STROKE_MM + 1.2, dpi)
    radius = mm_to_px(1.8, dpi)
    text_padding = mm_to_px(0.8, dpi)

    tag = Image.new("RGBA", (tag_width, tag_height), (255, 255, 255, 0))
    tag_draw = ImageDraw.Draw(tag)
    tag_draw.rounded_rectangle(
        [(0, 0), (tag_width - 1, tag_height - 1)],
        radius=radius,
        fill=(255, 255, 255, 255),
        outline=(0, 0, 0, 255),
        width=2,
    )
    text = text.upper()
    font = get_fitted_font(
        text,
        max_width_px=tag_width - (2 * text_padding),
        max_height_px=tag_height - (2 * text_padding),
        initial_size_px=mm_to_px(3.7, dpi),
        min_size_px=mm_to_px(2.0, dpi),
        bold=True,
    )
    tag_draw.text(
        (tag_width // 2, tag_height // 2),
        text,
        fill=(0, 0, 0, 255),
        anchor="mm",
        font=font,
    )

    if side == "top-right":
        rotated = tag.rotate(90, expand=True)
        paste_x = image.width - rotated.width - margin
        paste_y = margin
    elif side == "top-left":
        rotated = tag.rotate(270, expand=True)
        paste_x = margin
        paste_y = margin
    elif side == "bottom-left":
        rotated = tag.rotate(270, expand=True)
        paste_x = margin
        paste_y = image.height - rotated.height - margin
    else:
        raise ValueError(f"Unsupported side: {side}")

    image.paste(rotated, (paste_x, paste_y), rotated)


def draw_single_type_name_plate(
    draw: ImageDraw.ImageDraw,
    image_width: int,
    image_height: int,
    text: str,
    *,
    anchor_centers: Optional[list[int]] = None,
    medal_radius_px: Optional[int] = None,
    dpi: int = 300,
) -> None:
    """Draw a centered bottom trapezoid plate with dual-type sizing across all cards."""
    plate_center_x = image_width // 2

    # Keep one consistent trapezoid size everywhere, matching the dual-type card geometry.
    radius = medal_radius_px or mm_to_px(MEDAL_RADIUS_MM, dpi)
    guide_offset = int(radius * math.cos(3 * math.pi / 8))
    dual_center_separation = int(4 * radius * math.cos(math.pi / 8))

    plate_top_width = dual_center_separation - (2 * guide_offset)
    plate_bottom_width = dual_center_separation + (2 * guide_offset)
    top_left_x = plate_center_x - (plate_top_width // 2)
    top_right_x = plate_center_x + (plate_top_width // 2)
    bottom_left_x = plate_center_x - (plate_bottom_width // 2)
    bottom_right_x = plate_center_x + (plate_bottom_width // 2)

    side_inset = abs(bottom_left_x - top_left_x)
    plate_height = side_inset
    plate_bottom = image_height - mm_to_px(2, dpi)
    plate_top = plate_bottom - plate_height

    points = [
        (top_left_x, plate_top),
        (top_right_x, plate_top),
        (bottom_right_x, plate_bottom),
        (bottom_left_x, plate_bottom),
    ]
    draw.polygon(points, fill=(255, 255, 255), outline=(0, 0, 0), width=4)

    plate_font = get_fitted_font(
        text.upper(),
        max_width_px=min(plate_top_width, plate_bottom_width) - mm_to_px(6, dpi),
        max_height_px=plate_height - mm_to_px(2.5, dpi),
        initial_size_px=mm_to_px(3.4, dpi),
        min_size_px=mm_to_px(2.1, dpi),
        bold=True,
    )
    draw.text(
        (plate_center_x, plate_top + (plate_height // 2) + mm_to_px(0.6, dpi)),
        text.upper(),
        fill=(0, 0, 0),
        anchor="mm",
        font=plate_font,
    )


def load_pokemon_background(width_px: int, height_px: int, bg_path: Path = CARD_IMAGES_DIR / "pokemon_background.png") -> Image.Image | None:
    """Load and scale pokemon background image, or return None if not found."""
    if not bg_path.exists():
        return None
    try:
        bg = Image.open(bg_path).convert("RGBA")
        bg = bg.resize((width_px, height_px), Image.Resampling.LANCZOS)
        return bg
    except Exception:
        return None


def create_card_image(
    pokemon: Pokemon,
    card_width_mm: float = 63,
    card_height_mm: float = 88,
    dpi: int = 300,
) -> Image.Image:
    """Create a card image (PIL Image object)."""
    width_px = mm_to_px(card_width_mm, dpi)
    height_px = mm_to_px(card_height_mm, dpi)

    img = create_soft_gradient(width_px, height_px)
    
    # Layer the background image if available
    bg = load_pokemon_background(width_px, height_px)
    if bg is not None:
        img.paste(bg, (0, 0), bg)
    
    draw = ImageDraw.Draw(img)

    # Border
    border_px = mm_to_px(CARD_BORDER_STROKE_MM, dpi)
    draw.rectangle(
        [(0, 0), (width_px - 1, height_px - 1)],
        outline=CARD_BORDER_COLOR,
        width=border_px
    )

    info_font = get_font(mm_to_px(2.8, dpi), bold=True)

    # Medal shapes aligned to the card borders.
    hex_radius = mm_to_px(MEDAL_RADIUS_MM, dpi)
    octagon_vertical_offset = int(math.sin(3 * math.pi / 8) * hex_radius)
    hex_y_top = border_px + octagon_vertical_offset
    hex_x_center = width_px // 2
    dual_center_separation = int(4 * hex_radius * math.cos(math.pi / 8))
    dual_left_x = hex_x_center - (dual_center_separation // 2)
    dual_right_x = hex_x_center + (dual_center_separation // 2)

    if pokemon.category == CardCategory.SINGLE_TYPE:
        draw_medal_hexagon(img, draw, hex_x_center, hex_y_top, pokemon.types[0], dpi)
    elif pokemon.category == CardCategory.DUAL_TYPE:
        draw_medal_hexagon(img, draw, dual_left_x, hex_y_top, pokemon.types[0], dpi)
        draw_medal_hexagon(img, draw, dual_right_x, hex_y_top, pokemon.types[1], dpi)
        separator_font = get_font(mm_to_px(9, dpi), bold=False)
        draw.text((hex_x_center, hex_y_top), "||", fill=(0, 0, 0), anchor="mm", font=separator_font)
    elif pokemon.category == CardCategory.JOKER:
        draw_medal_hexagon(img, draw, hex_x_center, hex_y_top, "wildcard", dpi)
    elif pokemon.category == CardCategory.WEAKNESS:
        pass
    elif pokemon.category == CardCategory.RESISTANT:
        pass
    
    draw_single_type_name_plate(
        draw,
        width_px,
        height_px,
        pokemon.name,
        anchor_centers=[dual_left_x, dual_right_x],
        medal_radius_px=hex_radius,
        dpi=dpi,
    )


    # Try to load and center Pokemon pixel-art image
    image_file = CARD_IMAGES_DIR / f"{pokemon.name}.gif"
    if not image_file.exists():
        image_files = list(CARD_IMAGES_DIR.glob(f"{pokemon.name}.*"))
        if not image_files:
            image_file = None
        else:
            image_file = image_files[0]

    if image_file:
        try:
            poke_img = Image.open(image_file).convert('RGBA')
            bbox = poke_img.getbbox()
            if bbox:
                poke_img = poke_img.crop(bbox)

            # Single and dual-type cards use a larger centered illustration area.
            if pokemon.category in [CardCategory.SINGLE_TYPE, CardCategory.DUAL_TYPE]:
                max_w, max_h = mm_to_px(44, dpi), mm_to_px(40, dpi)
            else:
                max_w, max_h = mm_to_px(33, dpi), mm_to_px(32, dpi)
            poke_img.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
            img_x = (width_px - poke_img.width) // 2
            if pokemon.category in [CardCategory.SINGLE_TYPE, CardCategory.DUAL_TYPE]:
                img_y = mm_to_px(27, dpi) + ((mm_to_px(43, dpi) - poke_img.height) // 2)
            else:
                img_y = (height_px - poke_img.height) // 2
            if pokemon.category == CardCategory.WEAKNESS:
                img_y = mm_to_px(36, dpi)
            if pokemon.category == CardCategory.RESISTANT:
                img_y = mm_to_px(36, dpi)
            img.paste(poke_img, (img_x, img_y), poke_img)
        except Exception as e:
            print(f"  Warning: Could not load image for {pokemon.name}: {e}")

    if pokemon.category == CardCategory.WEAKNESS:
        panel_left = mm_to_px(6.5, dpi)
        panel_right = width_px - mm_to_px(6.5, dpi)
        panel_top = mm_to_px(8.5, dpi)
        panel_bottom = mm_to_px(31.5, dpi)
        panel_width = 4

        draw.rectangle(
            [(panel_left, panel_top), (panel_right, panel_bottom)],
            fill=(255, 255, 255),
            outline=(0, 0, 0),
            width=panel_width,
        )

        # Decorative corner diamonds to mimic the sample card frame style.
        diamond_radius = mm_to_px(1.2, dpi)
        for cx, cy in [
            (panel_left, panel_top),
            (panel_right, panel_top),
            (panel_left, panel_bottom),
            (panel_right, panel_bottom),
        ]:
            draw.polygon(
                [
                    (cx, cy - diamond_radius),
                    (cx + diamond_radius, cy),
                    (cx, cy + diamond_radius),
                    (cx - diamond_radius, cy),
                ],
                fill=(255, 255, 255),
                outline=(0, 0, 0),
                width=2,
            )

        title_font = get_font(mm_to_px(2.2, dpi), bold=True)
        reward_font = get_font(mm_to_px(1.55, dpi), bold=False)
        text_center_x = width_px // 2
        draw.text(
            (text_center_x, mm_to_px(12.7, dpi)),
            f"{pokemon.weakness.title()} ({pokemon.weakness_number}) attack is super",
            fill=(0, 0, 0),
            anchor="mm",
            font=title_font,
        )
        draw.text(
            (text_center_x, mm_to_px(16.7, dpi)),
            "effective, its power becomes 6",
            fill=(0, 0, 0),
            anchor="mm",
            font=title_font,
        )
        draw.text(
            (text_center_x, mm_to_px(22.6, dpi)),
            "Reward: Look at the top two Pokemons of the",
            fill=(0, 0, 0),
            anchor="mm",
            font=reward_font,
        )
        draw.text(
            (text_center_x, mm_to_px(26.0, dpi)),
            "reward pile and add one to your collection.",
            fill=(0, 0, 0),
            anchor="mm",
            font=reward_font,
        )

    if pokemon.category == CardCategory.RESISTANT:
        panel_left = mm_to_px(6.5, dpi)
        panel_right = width_px - mm_to_px(6.5, dpi)
        panel_top = mm_to_px(8.5, dpi)
        panel_bottom = mm_to_px(31.5, dpi)
        panel_width = 4

        draw.rectangle(
            [(panel_left, panel_top), (panel_right, panel_bottom)],
            fill=(255, 255, 255),
            outline=(0, 0, 0),
            width=panel_width,
        )

        # Decorative corner diamonds
        diamond_radius = mm_to_px(1.2, dpi)
        for cx, cy in [
            (panel_left, panel_top),
            (panel_right, panel_top),
            (panel_left, panel_bottom),
            (panel_right, panel_bottom),
        ]:
            draw.polygon(
                [
                    (cx, cy - diamond_radius),
                    (cx + diamond_radius, cy),
                    (cx, cy + diamond_radius),
                    (cx - diamond_radius, cy),
                ],
                fill=(255, 255, 255),
                outline=(0, 0, 0),
                width=2,
            )

        title_font = get_font(mm_to_px(2.2, dpi), bold=True)
        reward_font = get_font(mm_to_px(1.55, dpi), bold=False)
        text_center_x = width_px // 2
        draw.text(
            (text_center_x, mm_to_px(12.7, dpi)),
            f"{pokemon.resistance.title()} ({pokemon.resistance_number}) attack power is",
            fill=(0, 0, 0),
            anchor="mm",
            font=title_font,
        )
        draw.text(
            (text_center_x, mm_to_px(16.7, dpi)),
            "reduced to power 1",
            fill=(0, 0, 0),
            anchor="mm",
            font=title_font,
        )
        draw.text(
            (text_center_x, mm_to_px(22.6, dpi)),
            "Reward: Look at the top two Pokemons of the",
            fill=(0, 0, 0),
            anchor="mm",
            font=reward_font,
        )
        draw.text(
            (text_center_x, mm_to_px(26.0, dpi)),
            "reward pile and add one to your collection.",
            fill=(0, 0, 0),
            anchor="mm",
            font=reward_font,
        )

    return img


def create_tutor_card_image(
    tutor: TutorCard,
    power: Optional[float],
    attack_type: str,
    effect: str,
    illustration_pokemon: Optional[str] = None,
    card_width_mm: float = 63,
    card_height_mm: float = 88,
    dpi: int = 300,
) -> Image.Image:
    """Create a move tutor card with power number (if applicable) and effect description."""
    is_splash = tutor.name.lower() == "splash"
    is_hyperbeam = tutor.name.lower() == "hyperbeam"
    has_top_effect_box = tutor.name.lower() in {"flash", "future sight", "hyperbeam"}
    width_px = mm_to_px(card_width_mm, dpi)
    height_px = mm_to_px(card_height_mm, dpi)

    # Create gradient background using type color
    type_color = TYPE_COLORS.get(attack_type, (200, 200, 200))
    # Lighten the type color for the gradient
    light_color = tuple(min(255, int(c * 1.3)) for c in type_color)
    
    img = Image.new("RGB", (width_px, height_px), color=light_color)
    pixels = img.load()
    
    # Create gradient from light color to darker type color
    for y in range(height_px):
        ratio = y / max(1, height_px - 1)
        color = tuple(int(light_color[i] + (type_color[i] - light_color[i]) * ratio) for i in range(3))
        for x in range(width_px):
            pixels[x, y] = color
    
    draw = ImageDraw.Draw(img)
    
    # Border
    border_px = mm_to_px(CARD_BORDER_STROKE_MM, dpi)
    draw.rectangle(
        [(0, 0), (width_px - 1, height_px - 1)],
        outline=CARD_BORDER_COLOR,
        width=border_px
    )
    
    if illustration_pokemon:
        image_file = CARD_IMAGES_DIR / f"{illustration_pokemon}.gif"
        if not image_file.exists():
            image_files = list(CARD_IMAGES_DIR.glob(f"{illustration_pokemon}.*"))
            image_file = image_files[0] if image_files else None

        if image_file:
            try:
                poke_img = Image.open(image_file).convert("RGBA")
                # Trim transparent padding so artwork scales based on visible pixels.
                bbox = poke_img.getbbox()
                if bbox:
                    poke_img = poke_img.crop(bbox)

                poke_img.thumbnail((mm_to_px(36, dpi), mm_to_px(30, dpi)), Image.Resampling.LANCZOS)
                img_x = (width_px - poke_img.width) // 2
                if is_splash:
                    img_y = mm_to_px(56, dpi)
                elif has_top_effect_box:
                    img_y = mm_to_px(48, dpi)
                else:
                    img_y = mm_to_px(26, dpi) if power is None else mm_to_px(32, dpi)
                img.paste(poke_img, (img_x, img_y), poke_img)
            except Exception as e:
                print(f"  Warning: Could not load illustration for {illustration_pokemon}: {e}")
    
    # Draw TM name at top
    # Use trapezoid name plate for tutor name
    hex_radius = mm_to_px(MEDAL_RADIUS_MM, dpi)
    draw_single_type_name_plate(
        draw,
        width_px,
        height_px,
        tutor.name.upper(),
        anchor_centers=None,
        medal_radius_px=hex_radius,
        dpi=dpi,
    )
    
    # Draw power number if it exists
    if power is not None:
        if is_splash:
            number_font = get_font(mm_to_px(29, dpi), bold=True)
            number_y = mm_to_px(42, dpi)
        elif is_hyperbeam:
            number_font = get_font(mm_to_px(26, dpi), bold=True)
            number_y = height_px // 2
        elif has_top_effect_box:
            number_font = get_font(mm_to_px(26, dpi), bold=True)
            number_y = mm_to_px(41, dpi)
        elif illustration_pokemon:
            number_font = get_font(mm_to_px(26, dpi), bold=True)
            number_y = mm_to_px(24, dpi)
        else:
            number_font = get_font(mm_to_px(35, dpi), bold=True)
            number_y = mm_to_px(28, dpi)
        power_text = str(int(power)) if power == int(power) else str(power)
        draw.text(
            (width_px // 2, number_y),
            power_text,
            fill=(0, 0, 0),
            anchor="mm",
            font=number_font,
        )
    
    if not is_splash:
        # Draw effect box at top for selected tutors, otherwise at bottom.
        panel_left = mm_to_px(6.5, dpi)
        panel_right = width_px - mm_to_px(6.5, dpi)
        if has_top_effect_box:
            panel_top = mm_to_px(8.5, dpi)
            panel_bottom = mm_to_px(31.5, dpi)
        else:
            panel_top = mm_to_px(50, dpi)
            panel_bottom = height_px - mm_to_px(7, dpi)
        panel_width = 3

        draw.rectangle(
            [(panel_left, panel_top), (panel_right, panel_bottom)],
            fill=(255, 255, 255),
            outline=(0, 0, 0),
            width=panel_width,
        )

        # Decorative corner diamonds
        diamond_radius = mm_to_px(1.2, dpi)
        for cx, cy in [
            (panel_left, panel_top),
            (panel_right, panel_top),
            (panel_left, panel_bottom),
            (panel_right, panel_bottom),
        ]:
            draw.polygon(
                [
                    (cx, cy - diamond_radius),
                    (cx + diamond_radius, cy),
                    (cx, cy + diamond_radius),
                    (cx - diamond_radius, cy),
                ],
                fill=(255, 255, 255),
                outline=(0, 0, 0),
                width=2,
            )

        # Effect description text
        effect_spacing = mm_to_px(0.65, dpi)
        effect_font = get_fitted_multiline_font(
            draw,
            effect,
            max_width_px=(panel_right - panel_left) - mm_to_px(5, dpi),
            max_height_px=(panel_bottom - panel_top) - mm_to_px(6, dpi),
            initial_size_px=mm_to_px(2.25, dpi),
            min_size_px=mm_to_px(1.55, dpi),
            bold=False,
            spacing_px=effect_spacing,
        )
        text_center_x = width_px // 2
        text_center_y = (panel_top + panel_bottom) // 2
        draw.multiline_text(
            (text_center_x, text_center_y),
            effect,
            fill=(0, 0, 0),
            anchor="mm",
            font=effect_font,
            align="center",
            spacing=effect_spacing,
        )
    
    return img


def create_basic_attack_card_image(
    power: int,
    attack_type: str,
    card_width_mm: float = 63,
    card_height_mm: float = 88,
    dpi: int = 300,
) -> Image.Image:
    """Create a basic attack card with large center number and type gradient background."""
    width_px = mm_to_px(card_width_mm, dpi)
    height_px = mm_to_px(card_height_mm, dpi)

    # Create gradient background using type color
    type_color = TYPE_COLORS.get(attack_type, (200, 200, 200))
    # Lighten the type color for the gradient
    light_color = tuple(min(255, int(c * 1.3)) for c in type_color)
    
    img = Image.new("RGB", (width_px, height_px), color=light_color)
    pixels = img.load()
    
    # Create gradient from light color to darker type color
    for y in range(height_px):
        ratio = y / max(1, height_px - 1)
        color = tuple(int(light_color[i] + (type_color[i] - light_color[i]) * ratio) for i in range(3))
        for x in range(width_px):
            pixels[x, y] = color
    
    draw = ImageDraw.Draw(img)
    
    # Border
    border_px = mm_to_px(CARD_BORDER_STROKE_MM, dpi)
    draw.rectangle(
        [(0, 0), (width_px - 1, height_px - 1)],
        outline=CARD_BORDER_COLOR,
        width=border_px
    )
    
    # Place the type icon near the top-center so the attack number stays unobstructed.
    icon = get_type_icon(attack_type, max_size_px=mm_to_px(18, dpi))
    if icon is not None:
        # Keep icon white and fully visible over the gradient background.
        icon_overlay = Image.new("RGBA", icon.size)
        icon_overlay.paste(icon, (0, 0))
        icon_data = icon_overlay.getdata()
        new_data = [(255, 255, 255, int(a)) for r, g, b, a in icon_data]
        icon_overlay.putdata(new_data)

        # Position near top-center of card.
        icon_x = (width_px - icon.width) // 2
        icon_y = mm_to_px(6.5, dpi)
        img.paste(icon_overlay, (icon_x, icon_y), icon_overlay)
    
    # Draw large black number in center
    number_font = get_font(mm_to_px(40, dpi), bold=True)
    draw.text(
        (width_px // 2, height_px // 2),
        str(power),
        fill=(0, 0, 0),
        anchor="mm",
        font=number_font,
    )
    
    # Use trapezoid name plate for attack name
    hex_radius = mm_to_px(MEDAL_RADIUS_MM, dpi)
    draw_single_type_name_plate(
        draw,
        width_px,
        height_px,
        attack_type.upper(),
        anchor_centers=None,
        medal_radius_px=hex_radius,
        dpi=dpi,
    )
    
    return img


def create_basic_medal_card_image(
    medal_type: str,
    card_width_mm: float = 63,
    card_height_mm: float = 88,
    dpi: int = 300,
) -> Image.Image:
    """Create a basic medal card using single-type layout without Pokemon art."""
    width_px = mm_to_px(card_width_mm, dpi)
    height_px = mm_to_px(card_height_mm, dpi)

    img = create_soft_gradient(width_px, height_px)
    draw = ImageDraw.Draw(img)

    border_px = mm_to_px(CARD_BORDER_STROKE_MM, dpi)
    draw.rectangle(
        [(0, 0), (width_px - 1, height_px - 1)],
        outline=CARD_BORDER_COLOR,
        width=border_px,
    )

    hex_radius = mm_to_px(MEDAL_RADIUS_MM, dpi)
    octagon_vertical_offset = int(math.sin(3 * math.pi / 8) * hex_radius)
    hex_y_top = border_px + octagon_vertical_offset
    hex_x_center = width_px // 2
    draw_medal_hexagon(img, draw, hex_x_center, hex_y_top, medal_type, dpi)

    # Use trapezoid name plate for medal name
    hex_radius = mm_to_px(MEDAL_RADIUS_MM, dpi)
    draw_single_type_name_plate(
        draw,
        width_px,
        height_px,
        f"{medal_type} medal",
        anchor_centers=None,
        medal_radius_px=hex_radius,
        dpi=dpi,
    )

    panel_left = mm_to_px(7, dpi)
    panel_right = width_px - mm_to_px(7, dpi)
    panel_height = mm_to_px(15, dpi)
    panel_top = (height_px - panel_height) // 2
    panel_bottom = panel_top + panel_height
    draw.rectangle(
        [(panel_left, panel_top), (panel_right, panel_bottom)],
        fill=(255, 255, 255),
        outline=(0, 0, 0),
        width=3,
    )

    text = "Keep this medal secret"
    text_font = get_fitted_font(
        text,
        max_width_px=(panel_right - panel_left) - mm_to_px(4, dpi),
        max_height_px=(panel_bottom - panel_top) - mm_to_px(4, dpi),
        initial_size_px=mm_to_px(2.5, dpi),
        min_size_px=mm_to_px(1.9, dpi),
        bold=True,
    )
    draw.text(
        (width_px // 2, (panel_top + panel_bottom) // 2),
        text,
        fill=(0, 0, 0),
        anchor="mm",
        font=text_font,
    )

    return img


def create_move_tutor_card_image(
    card_width_mm: float = 63,
    card_height_mm: float = 88,
    dpi: int = 300,
) -> Image.Image:
    """Create a move tutor encounter card with reward mapping textbox."""
    width_px = mm_to_px(card_width_mm, dpi)
    height_px = mm_to_px(card_height_mm, dpi)

    img = create_soft_gradient(width_px, height_px)

    # Match Pokemon cards by layering the shared Pokemon background image.
    bg = load_pokemon_background(width_px, height_px)
    if bg is not None:
        img.paste(bg, (0, 0), bg)

    draw = ImageDraw.Draw(img)

    border_px = mm_to_px(CARD_BORDER_STROKE_MM, dpi)
    draw.rectangle(
        [(0, 0), (width_px - 1, height_px - 1)],
        outline=CARD_BORDER_COLOR,
        width=border_px,
    )

    # Use trapezoid name plate for move tutor label
    hex_radius = mm_to_px(MEDAL_RADIUS_MM, dpi)
    draw_single_type_name_plate(
        draw,
        width_px,
        height_px,
        "Move Tutor",
        anchor_centers=None,
        medal_radius_px=hex_radius,
        dpi=dpi,
    )

    icon = get_move_tutor_icon(max_size_px=mm_to_px(28, dpi))
    if icon is not None:
        icon_x = (width_px - icon.width) // 2
        icon_y = mm_to_px(46.5, dpi)
        img.paste(icon, (icon_x, icon_y), icon)

    panel_left = mm_to_px(5.5, dpi)
    panel_right = width_px - mm_to_px(5.5, dpi)
    panel_top = mm_to_px(8.5, dpi)
    panel_bottom = mm_to_px(43, dpi)

    draw.rectangle(
        [(panel_left, panel_top), (panel_right, panel_bottom)],
        fill=(255, 255, 255),
        outline=(0, 0, 0),
        width=3,
    )

    diamond_radius = mm_to_px(1.2, dpi)
    for cx, cy in [
        (panel_left, panel_top),
        (panel_right, panel_top),
        (panel_left, panel_bottom),
        (panel_right, panel_bottom),
    ]:
        draw.polygon(
            [
                (cx, cy - diamond_radius),
                (cx + diamond_radius, cy),
                (cx, cy + diamond_radius),
                (cx - diamond_radius, cy),
            ],
            fill=(255, 255, 255),
            outline=(0, 0, 0),
            width=2,
        )

    title_text = "Show me your attack, I will reward you with:"
    rewards_text = (
        "1: Obtain Flash\n"
        "2: Obtain Future Sight\n"
        "3: Add one pokemon from the top of\n"
        "the reward pile to your collection\n"
        "4: Obtain Hyperbeam\n"
        "5: Look at the top two pokemons of\n"
        "the reward pile and add one to your collection"
    )

    title_font = get_fitted_multiline_font(
        draw,
        title_text,
        max_width_px=(panel_right - panel_left) - mm_to_px(4.5, dpi),
        max_height_px=mm_to_px(8.5, dpi),
        initial_size_px=mm_to_px(2.2, dpi),
        min_size_px=mm_to_px(1.7, dpi),
        bold=True,
        spacing_px=mm_to_px(0.55, dpi),
    )
    reward_font = get_fitted_multiline_font(
        draw,
        rewards_text,
        max_width_px=(panel_right - panel_left) - mm_to_px(4.5, dpi),
        max_height_px=(panel_bottom - panel_top) - mm_to_px(13.5, dpi),
        initial_size_px=mm_to_px(1.9, dpi),
        min_size_px=mm_to_px(1.45, dpi),
        bold=False,
        spacing_px=mm_to_px(0.5, dpi),
    )

    text_center_x = width_px // 2
    draw.multiline_text(
        (text_center_x, mm_to_px(12.8, dpi)),
        title_text,
        fill=(0, 0, 0),
        anchor="ma",
        align="center",
        font=title_font,
        spacing=mm_to_px(0.55, dpi),
    )
    draw.multiline_text(
        (text_center_x, mm_to_px(19.8, dpi)),
        rewards_text,
        fill=(0, 0, 0),
        anchor="ma",
        align="center",
        font=reward_font,
        spacing=mm_to_px(0.5, dpi),
    )

    return img


def create_printable_pdf(
    cards_dir: Path,
    output_pdf: Path,
    card_width_mm: float = 63,
    card_height_mm: float = 88,
    page_width_mm: float = 210,
    page_height_mm: float = 297,
    margin_mm: float = 5,
    cards_per_row: int = 3,
    cards_per_col: int = 3,
    gap_mm: float = 0.1,
    cut_line_mm: float = 3,
    dpi: int = 300,
) -> int:
    """Build an A4 multi-page PDF with all cards laid out for printing."""
    card_files = sorted(cards_dir.glob("*.png"))
    if not card_files:
        raise ValueError(f"No card images found in {cards_dir}")

    page_w = mm_to_px(page_width_mm, dpi)
    page_h = mm_to_px(page_height_mm, dpi)
    card_w = mm_to_px(card_width_mm, dpi)
    card_h = mm_to_px(card_height_mm, dpi)
    margin = mm_to_px(margin_mm, dpi)
    gap = mm_to_px(gap_mm, dpi)

    cols = cards_per_row
    rows = cards_per_col
    usable_w = page_w - 2 * margin
    usable_h = page_h - 2 * margin
    required_w = cols * card_w + max(0, cols - 1) * gap
    required_h = rows * card_h + max(0, rows - 1) * gap

    if required_w > usable_w or required_h > usable_h:
        raise ValueError(
            "Cards do not fit page with current settings. "
            f"required={required_w}x{required_h}px usable={usable_w}x{usable_h}px"
        )

    origin_x = margin + (usable_w - required_w) // 2
    origin_y = margin + (usable_h - required_h) // 2
    cut_line = mm_to_px(cut_line_mm, dpi)
    cards_per_page = cols * rows

    pages: list[Image.Image] = []
    for start in range(0, len(card_files), cards_per_page):
        page = Image.new("RGB", (page_w, page_h), (255, 255, 255))
        page_draw = ImageDraw.Draw(page)
        batch = card_files[start:start + cards_per_page]

        for idx, card_path in enumerate(batch):
            row = idx // cols
            col = idx % cols
            x = origin_x + col * (card_w + gap)
            y = origin_y + row * (card_h + gap)

            card_img = Image.open(card_path).convert("RGB")
            if card_img.size != (card_w, card_h):
                card_img = card_img.resize((card_w, card_h), Image.Resampling.LANCZOS)
            page.paste(card_img, (x, y))

            # Crop marks around each card corner to guide cutting.
            x0, y0 = x, y
            x1, y1 = x + card_w, y + card_h

            # Top-left
            page_draw.line([(x0 - cut_line, y0), (x0, y0)], fill=CARD_BORDER_COLOR, width=2)
            page_draw.line([(x0, y0 - cut_line), (x0, y0)], fill=CARD_BORDER_COLOR, width=2)
            # Top-right
            page_draw.line([(x1, y0), (x1 + cut_line, y0)], fill=CARD_BORDER_COLOR, width=2)
            page_draw.line([(x1, y0 - cut_line), (x1, y0)], fill=CARD_BORDER_COLOR, width=2)
            # Bottom-left
            page_draw.line([(x0 - cut_line, y1), (x0, y1)], fill=CARD_BORDER_COLOR, width=2)
            page_draw.line([(x0, y1), (x0, y1 + cut_line)], fill=CARD_BORDER_COLOR, width=2)
            # Bottom-right
            page_draw.line([(x1, y1), (x1 + cut_line, y1)], fill=CARD_BORDER_COLOR, width=2)
            page_draw.line([(x1, y1), (x1, y1 + cut_line)], fill=CARD_BORDER_COLOR, width=2)

        pages.append(page)

    pages[0].save(output_pdf, "PDF", save_all=True, append_images=pages[1:], resolution=dpi)
    return len(pages)


# ─────────────────────────────────────────────────────────────────────────
# Main generation
# ─────────────────────────────────────────────────────────────────────────

def generate_all_cards(output_dir: Path) -> None:
    """Generate all card images."""
    output_dir.mkdir(parents=True, exist_ok=True)
    cards_dir = output_dir / "cards"
    cards_dir.mkdir(exist_ok=True)

    # Load Pokemon data
    print("Loading Pokemon data...")
    pokemon_data = load_pokemon_data()
    pokemons = load_selected_pokemon(pokemon_data)
    print(f"Loaded {len(pokemons)} Pokemon")

    # Generate Pokemon cards
    print("Generating Pokemon cards...")
    for pokemon in pokemons:
        try:
            card_img = create_card_image(pokemon)
            output_file = cards_dir / f"{pokemon.name}.png"
            card_img.save(output_file)
            print(f"  ✓ {pokemon.name} ({pokemon.category.value})")
        except Exception as e:
            print(f"  ✗ {pokemon.name}: {e}")

    # Generate tutor cards
    print("Generating tutor cards...")
    tutors = [
        (TutorCard("Flash", "", 1, 6), None, "fighting", "Allows to see all the hidden\nencounters of the rounds,\nuse it outside of bids.", None),
        (TutorCard("Future Sight", "", 2, 6), None, "poison", "After all attacks are revealed,\nyou can use another attack", "future_sight_mewtwo"),
        (TutorCard("Hyperbeam", "", 6, 6), 6, "electric", "Attack power of 6 but your next\nattack will be modified to 1 power.", None),
    ]
    for tutor, power, attack_type, effect, illustration_pokemon in tutors:
        for i in range(tutor.count):
            try:
                card_img = create_tutor_card_image(tutor, power, attack_type, effect, illustration_pokemon)
                output_file = cards_dir / f"{tutor.name.lower()}_copy{i+1}.png"
                card_img.save(output_file)
            except Exception as e:
                print(f"  ✗ {tutor.name} copy {i+1}: {e}")
    print(f"  ✓ Generated 24 tutor cards (4 types × 6 copies)")

    # Generate basic attack cards
    print("Generating basic attack cards...")
    attack_mapping = {
        1: "fighting",
        2: "poison",
        3: "ice",
        4: "fire",
        5: "electric",
    }
    for power, attack_type in attack_mapping.items():
        for i in range(6):
            try:
                card_img = create_basic_attack_card_image(power, attack_type)
                output_file = cards_dir / f"{attack_type}_attack{power}_copy{i+1}.png"
                card_img.save(output_file)
            except Exception as e:
                print(f"  ✗ {attack_type} attack {power} copy {i+1}: {e}")
    print(f"  ✓ Generated 30 basic attack cards (5 types × 6 copies)")

    # Generate basic medal cards.
    print("Generating basic medal cards...")
    medal_types = ["water", "grass", "ground", "flying", "psychic", "bug", "rock", "steel"]
    for medal_type in medal_types:
        try:
            card_img = create_basic_medal_card_image(medal_type)
            output_file = cards_dir / f"medal_{medal_type}.png"
            card_img.save(output_file)
        except Exception as e:
            print(f"  ✗ medal {medal_type}: {e}")
    print("  ✓ Generated 8 basic medal cards")

    # Generate move tutor encounter cards.
    print("Generating move tutor cards...")
    for i in range(2):
        try:
            card_img = create_move_tutor_card_image()
            output_file = cards_dir / f"move_tutor_copy{i+1}.png"
            card_img.save(output_file)
        except Exception as e:
            print(f"  ✗ move tutor copy {i+1}: {e}")
    print("  ✓ Generated 2 move tutor cards")

    # Generate printable PDF sheets.
    pdf_file = output_dir / "cards_printable_a4.pdf"
    page_count = create_printable_pdf(cards_dir, pdf_file)
    print(f"  ✓ Generated printable PDF: {pdf_file} ({page_count} pages)")

    # Summary
    total_cards = len(pokemons) + 24 + 30 + 2 + 8
    print(f"\n✓ Generated {total_cards} card images in {cards_dir}/")
    print(f"✓ Printable PDF ready at {pdf_file}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate Pokemon Raiders cards")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=OUTPUT_DIR,
        help=f"Output directory (default: {OUTPUT_DIR})",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    generate_all_cards(args.output_dir)


if __name__ == "__main__":
    main()
