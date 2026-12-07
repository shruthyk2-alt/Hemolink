"""
Pure-Python ISO/IEC 18004 QR Code SVG Generator (Versions 1–6, Byte Mode, Error Correction Level M).
Generates scannable QR SVGs without requiring external native dependencies.
"""

from typing import List


_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree: int) -> List[int]:
    poly = [1]
    for i in range(degree):
        next_poly = [0] * (len(poly) + 1)
        root = _GF_EXP[i]
        for j, coef in enumerate(poly):
            next_poly[j] ^= coef
            next_poly[j + 1] ^= _gf_mul(coef, root)
        poly = next_poly
    return poly


def _rs_remainder(data: List[int], ec_len: int) -> List[int]:
    gen = _rs_generator(ec_len)
    res = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = res[i]
        if coef != 0:
            for j in range(len(gen)):
                res[i + j] ^= _gf_mul(gen[j], coef)
    return res[len(data):]


# Version specs for EC Level M: (version, total_data_codewords, ec_per_block, num_blocks, alignment_centers)
_VERSION_M_SPECS = [
    (1, 16, 10, 1, []),
    (2, 28, 16, 1, [6, 18]),
    (3, 44, 26, 1, [6, 22]),
    (4, 64, 18, 2, [6, 26]),
    (5, 86, 24, 2, [6, 30]),
    (6, 108, 16, 4, [6, 34]),
]


def _encode_data_codewords(payload: bytes) -> tuple:
    n = len(payload)
    for ver, total_dc, ec_per_block, blocks, align in _VERSION_M_SPECS:
        if n + 2 <= total_dc:
            bits: List[int] = []
            # Byte mode indicator: 0100
            bits.extend([0, 1, 0, 0])
            # 8-bit character count (valid for versions 1-9)
            for b in range(7, -1, -1):
                bits.append((n >> b) & 1)
            for byte_val in payload:
                for b in range(7, -1, -1):
                    bits.append((byte_val >> b) & 1)
            # Terminator up to 4 zero bits
            rem = total_dc * 8 - len(bits)
            bits.extend([0] * min(4, max(0, rem)))
            # Pad to byte boundary
            while len(bits) % 8 != 0:
                bits.append(0)
            codewords = []
            for i in range(0, len(bits), 8):
                val = 0
                for bit in bits[i : i + 8]:
                    val = (val << 1) | bit
                codewords.append(val)
            pad_bytes = [0xEC, 0x11]
            pi = 0
            while len(codewords) < total_dc:
                codewords.append(pad_bytes[pi % 2])
                pi += 1
            return ver, total_dc, ec_per_block, blocks, align, codewords
    raise ValueError("QR payload too long.")


def _interleave(codewords: List[int], ec_per_block: int, blocks: int) -> List[int]:
    base_len = len(codewords) // blocks
    extra = len(codewords) % blocks
    data_blocks = []
    ec_blocks = []
    idx = 0
    for b in range(blocks):
        blen = base_len + (1 if b >= blocks - extra else 0)
        blk = codewords[idx : idx + blen]
        idx += blen
        data_blocks.append(blk)
        ec_blocks.append(_rs_remainder(blk, ec_per_block))

    out: List[int] = []
    max_d = max(len(b) for b in data_blocks)
    for i in range(max_d):
        for b in data_blocks:
            if i < len(b):
                out.append(b[i])
    for i in range(ec_per_block):
        for eb in ec_blocks:
            out.append(eb[i])
    return out


def _build_matrix(version: int, align_centers: List[int], bit_stream: List[int]) -> List[List[int]]:
    size = 17 + version * 4
    grid = [[-1] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    def set_mod(r: int, c: int, val: int) -> None:
        grid[r][c] = val
        reserved[r][c] = True

    def place_finder(r0: int, c0: int) -> None:
        for r in range(-1, 8):
            for c in range(-1, 8):
                rr, cc = r0 + r, c0 + c
                if 0 <= rr < size and 0 <= cc < size:
                    if r in (-1, 7) or c in (-1, 7):
                        set_mod(rr, cc, 0)
                    elif r in (0, 6) or c in (0, 6) or (2 <= r <= 4 and 2 <= c <= 4):
                        set_mod(rr, cc, 1)
                    else:
                        set_mod(rr, cc, 0)

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    # Alignment patterns
    for ar in align_centers:
        for ac in align_centers:
            if reserved[ar][ac]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    val = 1 if (abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0)) else 0
                    set_mod(ar + dr, ac + dc, val)

    # Timing patterns
    for i in range(8, size - 8):
        if not reserved[6][i]:
            set_mod(6, i, 1 if i % 2 == 0 else 0)
        if not reserved[i][6]:
            set_mod(i, 6, 1 if i % 2 == 0 else 0)

    # Dark module & format info placeholders
    set_mod(size - 8, 8, 1)
    for i in range(9):
        if not reserved[8][i]:
            reserved[8][i] = True
            grid[8][i] = 0
        if not reserved[i][8]:
            reserved[i][8] = True
            grid[i][8] = 0
    for i in range(8):
        reserved[8][size - 1 - i] = True
        grid[8][size - 1 - i] = 0
        if i < 7:
            reserved[size - 1 - i][8] = True
            grid[size - 1 - i][8] = 0

    # Place data bits (zig-zag upward/downward)
    bit_idx = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not reserved[r][c]:
                    b = bit_stream[bit_idx] if bit_idx < len(bit_stream) else 0
                    bit_idx += 1
                    # Mask pattern 0: (r + c) % 2 == 0
                    grid[r][c] = b ^ (1 if (r + c) % 2 == 0 else 0)
        upward = not upward
        col -= 2

    # Format info for EC Level M (00) + Mask 0 (000) -> 15-bit BCH + XOR 0x5412 = 0x5412? Let's compute BCH!
    fmt_data = (0b00 << 3) | 0b000  # EC M = 00, Mask = 000
    d = fmt_data << 10
    gen = 0b10100110111
    for i in range(14, 9, -1):
        if (d >> i) & 1:
            d ^= gen << (i - 10)
    fmt_bits = ((fmt_data << 10) | d) ^ 0x5412

    for i in range(15):
        bit = (fmt_bits >> i) & 1
        if i < 6:
            grid[i][8] = bit
        elif i < 8:
            grid[i + 1][8] = bit
        else:
            grid[size - 15 + i][8] = bit

        if i < 8:
            grid[8][size - 1 - i] = bit
        elif i < 9:
            grid[8][7] = bit
        else:
            grid[8][14 - i] = bit

    return grid


def generate_qr_svg(text: str, module_px: int = 4, fg_color: str = "#842536", bg_color: str = "#FFFFFF") -> str:
    """Generate a scannable ISO/IEC 18004 QR Code SVG string for `text`."""
    ver, _, ec_per_block, blocks, align, codewords = _encode_data_codewords(text.encode("utf-8"))
    stream_bytes = _interleave(codewords, ec_per_block, blocks)
    bits: List[int] = []
    for byte_val in stream_bytes:
        for b in range(7, -1, -1):
            bits.append((byte_val >> b) & 1)
    # Remainder bits (0 for v1, 7 for v2-6)
    if ver >= 2:
        bits.extend([0] * 7)

    matrix = _build_matrix(ver, align, bits)
    n = len(matrix)
    quiet = 2
    dim = (n + quiet * 2) * module_px

    rects = []
    for r in range(n):
        for c in range(n):
            if matrix[r][c] == 1:
                x = (c + quiet) * module_px
                y = (r + quiet) * module_px
                rects.append(f'<rect x="{x}" y="{y}" width="{module_px}" height="{module_px}" fill="{fg_color}"/>')

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {dim} {dim}" width="{dim}" height="{dim}" role="img" aria-label="Certificate Verification QR Code">'
        f'<rect width="{dim}" height="{dim}" fill="{bg_color}" rx="6"/>'
        f'{"".join(rects)}'
        f'</svg>'
    )
