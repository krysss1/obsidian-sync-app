from collections import deque
from pathlib import Path
import sys
from PIL import Image


def strip_outer_white(img: Image.Image) -> Image.Image:
    rgba = img.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()

    def is_white(r: int, g: int, b: int, a: int) -> bool:
        return a > 200 and r >= 235 and g >= 235 and b >= 235

    visited = set()
    q = deque()
    for corner in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        if is_white(*px[corner]):
            q.append(corner)
            visited.add(corner)

    while q:
        x, y = q.popleft()
        px[x, y] = (0, 0, 0, 0)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in visited:
                r, g, b, a = px[nx, ny]
                if a > 0 and r >= 210 and g >= 210 and b >= 210:
                    visited.add((nx, ny))
                    q.append((nx, ny))

    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)

    size = max(rgba.size)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(rgba, ((size - rgba.width) // 2, (size - rgba.height) // 2))
    return canvas


def main():
    src = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)

    base = strip_outer_white(Image.open(src))

    png_icon = base.resize((512, 512), Image.Resampling.LANCZOS)
    png_icon.save(out_dir / "icon.png")

    base.save(
        out_dir / "icon.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    mac_canvas = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    mac_inner = base.resize((880, 880), Image.Resampling.LANCZOS)
    mac_canvas.paste(mac_inner, (72, 72))
    mac_canvas.save(out_dir / "icon.icns", format="ICNS")
    print(f"Icons generated in {out_dir}")


if __name__ == "__main__":
    main()
