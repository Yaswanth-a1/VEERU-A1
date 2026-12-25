"""Automated verification & headless Edge screenshot script."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

EDGE_PATH = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
MAX_SVG_BYTES = int(2.5 * 1024 * 1024)
FORBIDDEN_PLACEHOLDERS = ("lorem", "ipsum", "todo", "tbd", "placeholder", "your name", "example.com")


def check_svg_dir(assets_dir: Path, expected_name: str, check_data: bool = True) -> None:
    svgs = sorted(assets_dir.glob("*.svg"))
    assert svgs, f"No SVGs found in {assets_dir}"

    for svg_path in svgs:
        size = svg_path.stat().st_size
        assert size < MAX_SVG_BYTES, f"{svg_path.name} exceeds 2.5 MB ({size} bytes)"

        raw = svg_path.read_text(encoding="utf-8")
        # 1. XML parse
        root = ET.fromstring(raw)
        assert root.tag.endswith("svg"), f"{svg_path.name} root is not <svg>"

        # 2. No <animate>, <script>, or external URLs (other than SVG xmlns)
        low = raw.lower()
        assert "<animate" not in low, f"{svg_path.name} contains SMIL <animate>"
        assert "<script" not in low, f"{svg_path.name} contains <script>"
        cleaned = raw.replace('xmlns="http://www.w3.org/2000/svg"', "")
        ext_urls = re.findall(r"https?://[^\s\"'<>]+", cleaned, flags=re.IGNORECASE)
        assert not ext_urls, f"{svg_path.name} contains external URLs: {ext_urls[:3]}"

        # 3. No placeholder text (exclude base64 image payloads)
        low_no_b64 = re.sub(r"data:image/[^\"']+", "", low)
        for ph in FORBIDDEN_PLACEHOLDERS:
            assert ph not in low_no_b64, f"{svg_path.name} contains placeholder '{ph}'"

        print(f"  [OK] {svg_path.name}: {size / 1024:.1f} KB, valid XML, clean")

    # 4. Hero checks: >= 3000 intro circles & one <tspan> per letter of name
    hero_raw = (assets_dir / "hero.svg").read_text(encoding="utf-8")
    hero_root = ET.fromstring(hero_raw)
    ns = {"svg": "http://www.w3.org/2000/svg"}

    intro_circles = [
        el for el in hero_root.findall(".//svg:circle", ns) if "pdot" in (el.attrib.get("class") or "")
    ]
    assert len(intro_circles) >= 3000, f"Expected >= 3000 intro circles, got {len(intro_circles)}"

    # Find the <text> element whose concatenated <tspan> text equals expected_name
    matched_name_tspans = None
    for txt in hero_root.findall(".//svg:text", ns):
        tspans = txt.findall("svg:tspan", ns)
        joined = "".join((t.text or "") for t in tspans)
        if joined == expected_name:
            matched_name_tspans = len(tspans)
            break
    assert matched_name_tspans == len(expected_name), (
        f"Expected {len(expected_name)} <tspan>s for name '{expected_name}', found {matched_name_tspans}"
    )
    print(f"  [OK] hero.svg: {len(intro_circles)} intro circles, {matched_name_tspans} name <tspan>s")

    # 5. Exact data match
    if check_data:
        data = json.loads((assets_dir / "data.json").read_text(encoding="utf-8"))
        stats_raw = (assets_dir / "stats.svg").read_text(encoding="utf-8")
        about_raw = (assets_dir / "about.svg").read_text(encoding="utf-8")
        for key in ("total_stars", "total_forks", "followers", "contributions_1y", "public_repos"):
            val_str = f">{data[key]}<"
            assert val_str in stats_raw, f"stats.svg missing exact {key}={data[key]}"
        assert f"@{data['login']}" in about_raw, f"about.svg missing @{data['login']}"
        for repo in data.get("top_repos", []):
            assert repo["name"] in about_raw, f"about.svg missing repo {repo['name']}"
        print("  [OK] stats.svg & about.svg match data.json exactly")


def check_readme(root: Path) -> None:
    readme = (root / "README.md").read_text(encoding="utf-8")
    local_imgs = re.findall(r'src="(assets/[^"]+)"', readme)
    assert local_imgs, "No local assets/ images found in README.md"
    for rel in local_imgs:
        p = root / rel
        assert p.exists(), f"README.md references missing file: {rel}"
    print(f"  [OK] README.md: all {len(local_imgs)} local image references exist")


def screenshot_svg(svg_path: Path, out_png: Path, width: int, height: int) -> None:
    assert EDGE_PATH.exists(), f"Edge not found at {EDGE_PATH}"
    svg_inline = svg_path.read_text(encoding="utf-8")
    html = (
        f"<!doctype html><html><body style='margin:0;padding:0;background:#0d0a18;overflow:hidden;'>"
        f"<div style='width:{width}px;height:{height}px;'>{svg_inline}</div>"
        f"<script>"
        f"window.addEventListener('load', () => {{"
        f"  document.getAnimations({{ subtree: true }}).forEach(a => {{ a.pause(); a.currentTime = 9000; }});"
        f"}});"
        f"</script>"
        f"</body></html>"
    )
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        html_path = tmp_path / "view.html"
        html_path.write_text(html, encoding="utf-8")
        subprocess.run(
            [
                str(EDGE_PATH),
                "--headless",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                "--hide-scrollbars",
                f"--window-size={width},{height}",
                f"--screenshot={out_png}",
                html_path.as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=90,
        )
        assert out_png.exists() and out_png.stat().st_size > 1000, f"Screenshot failed: {out_png}"


def main() -> None:
    root = Path(__file__).resolve().parent
    scratch = Path(r"C:\Users\yaswa\.gemini\antigravity\brain\8d291e25-6aca-4310-9ea5-5d3f72b6e9cf\scratch")
    scratch.mkdir(parents=True, exist_ok=True)

    print("1) Verifying main assets/ and README.md...")
    check_svg_dir(root / "assets", expected_name="YASWANTH", check_data=True)
    check_readme(root)

    print("2) Screenshotting main sections at ~9.5s (animations finished)...")
    targets = [
        ("hero.svg", "shot_hero.png", 1000, 480),
        ("about.svg", "shot_about.png", 1000, 540),
        ("stats.svg", "shot_stats.png", 1000, 680),
        ("header_about.svg", "shot_header_about.png", 1000, 76),
        ("footer.svg", "shot_footer.png", 1000, 112),
    ]
    for svg_name, png_name, w, h in targets:
        screenshot_svg(root / "assets" / svg_name, scratch / png_name, w, h)
        print(f"  [OK] {png_name}")

    print("3) Testing long name & long role layout...")
    long_dir = scratch / "long_test"
    long_name = "YASWANTH NARAYANA VENKATA SUBRAHMANYAM"
    long_role = "Senior Full-Stack Distributed Systems & Creative Graphics Engineer"
    py_exe = root / ".venv" / "Scripts" / "python.exe"
    subprocess.run(
        [
            str(py_exe),
            str(root / "build.py"),
            "--name",
            long_name,
            "--role",
            long_role,
            "--out-dir",
            str(long_dir),
        ],
        check=True,
    )
    check_svg_dir(long_dir / "assets", expected_name=long_name, check_data=True)
    screenshot_svg(long_dir / "assets" / "hero.svg", scratch / "shot_long_hero.png", 1000, 480)
    screenshot_svg(long_dir / "assets" / "about.svg", scratch / "shot_long_about.png", 1000, 540)
    print("  [OK] Long-name & long-role screenshots captured!")


if __name__ == "__main__":
    main()
