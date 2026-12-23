"""
EEPAS — 最小 GDSII 二进制写入器
================================
仅用于把演示版图写成**真正可被 KLayout / gdstk 读取的二进制 GDSII**
(旧版 generate_package.py 输出的是带分号的 ASCII 文本, 不是合法 GDSII)。

支持记录: HEADER / BGNLIB / LIBNAME / UNITS / BGNSTR / STRNAME /
          BOUNDARY / LAYER / DATATYPE / XY / ENDEL / ENDSTR / ENDLIB
单位: 1 dbu = 1 nm (UNITS = 0.001 µm, 1e-9 m), Calma base-16 real8。
"""
from __future__ import annotations

import datetime as _dt
import struct
from typing import List, Tuple

HEADER, BGNLIB, LIBNAME, UNITS, ENDLIB = 0x00, 0x01, 0x02, 0x03, 0x04
BGNSTR, STRNAME, ENDSTR = 0x05, 0x06, 0x07
BOUNDARY, LAYER, DATATYPE, XY, ENDEL = 0x08, 0x0D, 0x0E, 0x10, 0x11


def encode_real8(value: float) -> bytes:
    """IEEE 浮点 → GDSII Calma base-16 8 字节实数。"""
    if value == 0:
        return b"\x00" * 8
    sign = 0x80 if value < 0 else 0x00
    v = abs(value)
    exp = 0
    while v >= 1.0:
        v /= 16.0
        exp += 1
    while v < 1.0 / 16.0:
        v *= 16.0
        exp -= 1
    mant = int(v * (1 << 56))
    if mant >= (1 << 56):
        mant >>= 4
        exp += 1
    return bytes([sign | ((exp + 64) & 0x7F)]) + mant.to_bytes(7, "big")


def _rec(rtype: int, dtype: int, payload: bytes = b"") -> bytes:
    if (len(payload) + 4) % 2:
        payload += b"\x00"
    return struct.pack(">HBB", 4 + len(payload), rtype, dtype) + payload


def _i2(*vals: int) -> bytes:
    return struct.pack(f">{len(vals)}h", *vals)


def _i4(*vals: int) -> bytes:
    return struct.pack(f">{len(vals)}i", *vals)


def _ascii(text: str) -> bytes:
    return text.encode("ascii", errors="replace")


def _now() -> List[int]:
    n = _dt.datetime.now()
    return [n.year, n.month, n.day, n.hour, n.minute, n.second] * 2


def write_gds(path: str, rects: List[Tuple[int, int, int, int, int]],
              lib_name: str = "EEPAS_DEMO", cell_name: str = "TOP") -> str:
    """把矩形列表 [(layer, datatype, x0, y0, x1, y1)] (单位 nm) 写成二进制 GDSII。"""
    buf = bytearray()
    buf += _rec(HEADER, 0x02, _i2(600))
    buf += _rec(BGNLIB, 0x02, _i2(*_now()))
    buf += _rec(LIBNAME, 0x06, _ascii(lib_name[:32]))
    buf += _rec(UNITS, 0x05, encode_real8(1e-3) + encode_real8(1e-9))
    buf += _rec(BGNSTR, 0x02, _i2(*_now()))
    buf += _rec(STRNAME, 0x06, _ascii(cell_name[:32]))
    for layer, dt, x0, y0, x1, y1 in rects:
        buf += _rec(BOUNDARY, 0x00)
        buf += _rec(LAYER, 0x02, _i2(layer))
        buf += _rec(DATATYPE, 0x02, _i2(dt))
        buf += _rec(XY, 0x03, _i4(x0, y0, x1, y0, x1, y1, x0, y1, x0, y0))
        buf += _rec(ENDEL, 0x00)
    buf += _rec(ENDSTR, 0x00)
    buf += _rec(ENDLIB, 0x00)
    with open(path, "wb") as f:
        f.write(bytes(buf))
    return path
