#!/usr/bin/env python3
"""
Generate a 64x64 texture template PNG for the Snow Yeti model.

Produces: textures/yeti_yeti_mesh.png
Each region maps to a texture group used in the yeti's UV layout.

Uses only Python stdlib (struct, zlib).
"""

import struct
import zlib
import os


def write_png(filename, width, height, pixels):
    """Write an RGBA PNG file from pixel data.
    pixels: list of rows, each row is list of (r, g, b, a) tuples.
    """
    def chunk(chunk_type, data):
        c = chunk_type + data
        crc = struct.pack('>I', zlib.crc32(c) & 0xFFFFFFFF)
        return struct.pack('>I', len(data)) + c + crc

    # Build raw image data (filter byte 0 = None per row)
    raw = bytearray()
    for row in pixels:
        raw.append(0)  # filter byte
        for r, g, b, a in row:
            raw.extend([r, g, b, a])

    compressed = zlib.compress(bytes(raw))

    with open(filename, 'wb') as f:
        # PNG signature
        f.write(b'\x89PNG\r\n\x1a\n')
        # IHDR
        ihdr_data = struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)
        f.write(chunk(b'IHDR', ihdr_data))
        # IDAT
        f.write(chunk(b'IDAT', compressed))
        # IEND
        f.write(chunk(b'IEND', b''))


def main():
    width, height = 64, 64

    # Texture group colors (R, G, B, A) — yeti-appropriate palette
    COLORS = {
        0: (220, 225, 230, 255),  # Torso — white/light grey
        1: (190, 200, 215, 255),  # Head — light blue-grey
        2: (110, 115, 125, 255),  # Face — dark grey
        3: (215, 220, 225, 255),  # Arms — white
        4: (100, 110, 130, 255),  # Hands — dark blue-grey
        5: (210, 215, 220, 255),  # Legs — white
        6: (95,  105, 125, 255),  # Feet — dark blue-grey
        7: (200, 220, 240, 255),  # Fur tufts — pale ice-blue
    }

    # UV regions per group: (u0, v0, u1, v1) in [0,1] UV space
    # Mapped to pixel coords: px = u * width, py = v * height
    REGIONS = {
        0: (0.0,  0.0,  0.5,  0.5),   # Torso
        1: (0.5,  0.0,  0.75, 0.25),  # Head
        2: (0.75, 0.0,  1.0,  0.25),  # Face
        3: (0.5,  0.25, 0.75, 0.5),   # Arms
        4: (0.75, 0.25, 1.0,  0.5),   # Hands
        5: (0.0,  0.5,  0.25, 1.0),   # Legs
        6: (0.25, 0.5,  0.5,  1.0),   # Feet
        7: (0.5,  0.5,  1.0,  1.0),   # Fur tufts
    }

    # Initialize pixels to transparent
    pixels = [[(0, 0, 0, 255)] * width for _ in range(height)]

    # Fill each region
    for group_id, (u0, v0, u1, v1) in REGIONS.items():
        x0 = int(u0 * width)
        y0 = int(v0 * height)
        x1 = int(u1 * width)
        y1 = int(v1 * height)
        color = COLORS[group_id]
        for y in range(y0, y1):
            for x in range(x0, x1):
                pixels[y][x] = color

    script_dir = os.path.dirname(os.path.abspath(__file__))
    textures_dir = os.path.join(script_dir, 'textures')
    os.makedirs(textures_dir, exist_ok=True)

    output_path = os.path.join(textures_dir, 'yeti_yeti_mesh.png')
    write_png(output_path, width, height, pixels)

    file_size = os.path.getsize(output_path)
    print(f"Written: {output_path} ({file_size:,} bytes)")
    print(f"Size: {width}x{height}")
    print("Regions:")
    names = ['Torso', 'Head', 'Face', 'Arms', 'Hands', 'Legs', 'Feet', 'Fur tufts']
    for i, name in enumerate(names):
        r, g, b, a = COLORS[i]
        print(f"  {i} - {name}: RGB({r},{g},{b})")


if __name__ == '__main__':
    main()
