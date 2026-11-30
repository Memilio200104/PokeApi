"""Genera favicon.svg, favicon.ico (16+32) y apple-touch-icon.png (180) sin dependencias."""
import struct
import sys
import zlib
from pathlib import Path

PIXELS = [
    "..############..",
    ".#OOOOOOOOOOOO#.",
    "#OO##OOOOOOOOOO#",
    "#O#WB#OROYOGOOO#",
    "#O#BB#OOOOOOOOO#",
    "#OO##OOOOOOOOOO#",
    "#OOOOOOOOOOOOOO#",
    "#O############O#",
    "#O#SLLSSSSSSS#O#",
    "#O#SSSSSSSSSS#O#",
    "#O############O#",
    "#OOOOOOOOOOOOOO#",
    "#OO#OOOOOOOOOOO#",
    "#O###OOOOOROROO#",
    "#OO#OOOOOOOOOOO#",
    ".##############.",
]
PALETTE = {
    "#": "#333333",  # borde
    "O": "#ff7b00",  # carcasa
    "W": "#ffffff",  # brillo de la lente
    "B": "#3b8beb",  # lente azul
    "R": "#e63946",  # luces/botones rojos
    "Y": "#ffd23f",
    "G": "#2ecc71",
    "S": "#2a9d8f",  # pantalla
    "L": "#8ee3d8",  # reflejo de pantalla
}
assert len(PIXELS) == 16 and all(len(row) == 16 for row in PIXELS)


def rgba(char):
    if char == ".":
        return (0, 0, 0, 0)
    hex_color = PALETTE[char].lstrip("#")
    return tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def png(size, background=None):
    """PNG RGBA escalado con vecino más cercano; `background` rellena lo transparente."""
    rows = []
    for y in range(size):
        row = bytearray([0])  # filtro "None"
        for x in range(size):
            pixel = rgba(PIXELS[y * 16 // size][x * 16 // size])
            if background and pixel[3] == 0:
                pixel = background
            row += bytes(pixel)
        rows.append(bytes(row))

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def ico(images):
    """ICO con PNG incrustados (soportado por todos los navegadores actuales)."""
    out = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for size, data in images:
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        blobs += data
        offset += len(data)
    return out + entries + blobs


def svg():
    rects = []
    for y, row in enumerate(PIXELS):
        x = 0
        while x < 16:
            char = row[x]
            run = 1
            while x + run < 16 and row[x + run] == char:
                run += 1
            if char != ".":
                rects.append(f'<rect x="{x}" y="{y}" width="{run}" height="1" fill="{PALETTE[char]}"/>')
            x += run
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">'
            + "".join(rects) + "</svg>\n")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    (out / "favicon.svg").write_text(svg(), encoding="utf-8")
    (out / "favicon.ico").write_bytes(ico([(16, png(16)), (32, png(32))]))
    # iOS no respeta la transparencia: fondo verde azulado del sitio.
    (out / "apple-touch-icon.png").write_bytes(png(180, background=(42, 157, 143, 255)))
    print("ok")
