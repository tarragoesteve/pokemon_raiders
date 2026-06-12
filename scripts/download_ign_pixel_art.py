"""
Download Pokemon pixel-art images from IGN wiki pages.

The script reads Pokemon names from all .txt files in selected_pokemons/
and downloads the image referenced by the page meta og:image tag.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from urllib.parse import urlparse

import requests


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_SELECTED_DIR = ROOT_DIR / "selected_pokemons"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "selected_pokemons" / "images"

IGN_PAGE_TEMPLATE = "https://www.ign.com/wikis/pokemon-black-and-white/{slug}"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}


def slugify_pokemon_name(name: str) -> str:
    """Convert a Pokemon name to a likely IGN wiki slug."""
    slug = name.strip().lower().replace("_", "-").replace(" ", "-")
    slug = slug.replace(".", "").replace("'", "")
    slug = re.sub(r"[^a-z0-9-]", "", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug


def parse_og_image(html: str) -> str | None:
    """Extract the image URL from the page meta tags."""
    patterns = [
        r'<meta\s+property="og:image"\s+content="([^"]+)"',
        r'<meta\s+name="thumbnail"\s+content="([^"]+)"',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, flags=re.IGNORECASE)
        if match:
            return match.group(1)
    return None


def extension_from_url(url: str) -> str:
    path = urlparse(url).path
    suffix = Path(path).suffix.lower()
    return suffix if suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp"} else ".img"


def read_pokemon_names(selected_dir: Path) -> list[str]:
    """Read unique Pokemon names from all txt files in selected_dir."""
    names: list[str] = []
    seen: set[str] = set()

    txt_files = sorted(selected_dir.glob("*.txt"))
    for txt_file in txt_files:
        for line in txt_file.read_text(encoding="utf-8").splitlines():
            name = line.strip()
            if not name or name.startswith("#"):
                continue
            key = name.lower()
            if key not in seen:
                seen.add(key)
                names.append(name)

    return names


def download_image(url: str, destination: Path) -> None:
    response = requests.get(url, timeout=30, headers=HEADERS)
    response.raise_for_status()
    destination.write_bytes(response.content)


def download_pokemon_images(
    selected_dir: Path,
    output_dir: Path,
    overwrite: bool,
) -> int:
    output_dir.mkdir(parents=True, exist_ok=True)

    names = read_pokemon_names(selected_dir)
    if not names:
        print(f"No Pokemon names found in {selected_dir}")
        return 0

    print(f"Found {len(names)} Pokemon names")
    downloaded = 0

    for name in names:
        slug = slugify_pokemon_name(name)
        page_url = IGN_PAGE_TEMPLATE.format(slug=slug)
        print(f"\n{name} -> {page_url}")

        try:
            page_response = requests.get(page_url, timeout=30, headers=HEADERS)
            if page_response.status_code != 200:
                print(f"  [skip] page not found (status {page_response.status_code})")
                continue

            image_url = parse_og_image(page_response.text)
            if not image_url:
                print("  [skip] could not find og:image")
                continue

            file_ext = extension_from_url(image_url)
            out_file = output_dir / f"{slug}{file_ext}"

            if out_file.exists() and not overwrite:
                print(f"  [skip] exists: {out_file.name}")
                continue

            download_image(image_url, out_file)
            print(f"  [ok] saved: {out_file}")
            downloaded += 1
        except requests.RequestException as exc:
            print(f"  [error] request failed: {exc}")

    print(f"\nDone. Downloaded {downloaded} image(s) to {output_dir}")
    return downloaded


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download IGN Pokemon pixel-art images from selected_pokemons lists",
    )
    parser.add_argument(
        "--selected-dir",
        type=Path,
        default=DEFAULT_SELECTED_DIR,
        help=f"Directory containing Pokemon txt files (default: {DEFAULT_SELECTED_DIR})",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory for downloaded images (default: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite images if they already exist",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    download_pokemon_images(
        selected_dir=args.selected_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
    )


if __name__ == "__main__":
    main()
