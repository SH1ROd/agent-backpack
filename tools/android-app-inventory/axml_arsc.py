"""Minimal pure-Python parser for Android binary XML + resources.arsc.

Used to extract the application label from an APK's AndroidManifest.xml
without aapt/androguard. Only the pieces needed for <application android:label>
are implemented.
"""
import struct


class ChunkReader:
    def __init__(self, data, start=0, end=None):
        self.data = data
        self.start = start
        self.end = len(data) if end is None else end

    def u16(self, off):
        return struct.unpack_from('<H', self.data, off)[0]

    def u32(self, off):
        return struct.unpack_from('<I', self.data, off)[0]


def _parse_string_pool(data, off):
    # chunk header: type u16, headerSize u16, size u32
    _, header_size, size = struct.unpack_from('<HHI', data, off)
    chunk = ChunkReader(data, off, off + size)
    string_count, style_count, flags = struct.unpack_from('<III', data, off + 8)
    strings_start, styles_start = struct.unpack_from('<II', data, off + 20)
    offsets = [chunk.u32(off + header_size + 4 * i) for i in range(string_count)]
    utf8 = bool(flags & 0x100)
    strings = []
    base = off + strings_start
    for so in offsets:
        p = base + so
        try:
            if utf8:
                # u8 char count; if high bit set, two bytes
                n = data[p]
                if n & 0x80:
                    n = ((n & 0x7F) << 8) | data[p + 1]
                    p += 2
                else:
                    p += 1
                # second length is the UTF-8 byte length
                m = data[p]
                if m & 0x80:
                    m = ((m & 0x7F) << 8) | data[p + 1]
                    p += 2
                else:
                    p += 1
                raw = data[p:p + m]
                strings.append(raw.decode('utf-8', errors='replace'))
            else:
                n = struct.unpack_from('<H', data, p)[0]
                p += 2
                if n & 0x8000:
                    n = ((n & 0x7FFF) << 16) | struct.unpack_from('<H', data, p)[0]
                    p += 2
                strings.append(data[p:p + n * 2].decode('utf-16-le', errors='replace'))
        except Exception:
            strings.append('')
    return strings


def parse_axml(data):
    """Return list of elements: dict(name, attrs=[dict(ns,name,raw,type,data,res_id)])"""
    if len(data) < 8:
        return []
    ctype, header_size, total = struct.unpack_from('<HHI', data, 0)
    if ctype != 0x0003:
        return []
    strings = []
    res_map = []
    elements = []
    off = header_size
    while off + 8 <= min(total, len(data)):
        ctype, chdr, csize = struct.unpack_from('<HHI', data, off)
        if csize < 8:
            break
        if ctype == 0x0001:  # string pool
            strings = _parse_string_pool(data, off)
        elif ctype == 0x0180:  # resource map
            n = (csize - chdr) // 4
            res_map = [struct.unpack_from('<I', data, off + chdr + 4 * i)[0] for i in range(n)]
        elif ctype == 0x0102:  # start element
            line, comment, ns_idx, name_idx = struct.unpack_from('<IIII', data, off + 8)
            attr_start, attr_size, attr_count = struct.unpack_from('<HHH', data, off + 24)
            attrs = []
            for i in range(attr_count):
                a = off + 16 + attr_start + i * attr_size
                a_ns, a_name, a_raw = struct.unpack_from('<III', data, a)
                v_size, v_res0, v_type, v_data = struct.unpack_from('<HBBI', data, a + 12)
                name = strings[a_name] if a_name < len(strings) else ''
                res_id = res_map[a_name] if a_name < len(res_map) else 0
                attrs.append({
                    'ns': strings[a_ns] if a_ns < len(strings) else '',
                    'name': name,
                    'raw': strings[a_raw] if (a_raw != 0xFFFFFFFF and a_raw < len(strings)) else None,
                    'type': v_type,
                    'data': v_data,
                    'res_id': res_id,
                })
            elements.append({'name': strings[name_idx] if name_idx < len(strings) else '',
                             'attrs': attrs})
        off += csize
    return elements


def _read_config_locale(data, config_off):
    cfg_size = struct.unpack_from('<I', data, config_off)[0]
    lang = data[config_off + 8:config_off + 10]
    country = data[config_off + 10:config_off + 12]
    def dec(b):
        return b.decode('ascii', errors='ignore') if b != b'\x00\x00' else ''
    return dec(lang), dec(country), cfg_size


class ArscTable:
    def __init__(self, data):
        self.data = data
        self.strings = []
        self.packages = {}  # pkg_id -> dict(entries={(type_id, entry_idx): [(locale_key, value_type, value_data)]})
        self._parse()

    def _parse(self):
        data = self.data
        if len(data) < 12 or struct.unpack_from('<H', data, 0)[0] != 0x0002:
            return
        _, header_size, total = struct.unpack_from('<HHI', data, 0)
        pkg_count = struct.unpack_from('<I', data, 8)[0]
        off = header_size
        # global string pool
        while off + 8 <= min(total, len(data)):
            ctype, chdr, csize = struct.unpack_from('<HHI', data, off)
            if ctype == 0x0001:
                self.strings = _parse_string_pool(data, off)
            elif ctype == 0x0200:
                self._parse_package(off, csize)
            if csize < 8:
                break
            off += csize

    def _parse_package(self, off, size):
        data = self.data
        _, header_size, _ = struct.unpack_from('<HHI', data, off)
        pkg_id = struct.unpack_from('<I', data, off + 8)[0]
        name = data[off + 12:off + 12 + 256].decode('utf-16-le', errors='ignore').split('\x00')[0]
        type_strings_off = struct.unpack_from('<I', data, off + 268)[0]
        key_strings_off = struct.unpack_from('<I', data, off + 276)[0]
        type_id_offset = struct.unpack_from('<I', data, off + 284)[0] if header_size >= 288 else 0
        type_strings = _parse_string_pool(data, off + type_strings_off)
        # key strings parsed but unused
        entries = {}
        off2 = off + header_size
        end = off + size
        while off2 + 8 <= end:
            ctype, chdr, csize = struct.unpack_from('<HHI', data, off2)
            if csize < 8:
                break
            if ctype == 0x0201:  # type
                type_id = data[off2 + 8]
                tflags = data[off2 + 9]
                entry_count = struct.unpack_from('<I', data, off2 + 12)[0]
                entries_start = struct.unpack_from('<I', data, off2 + 16)[0]
                lang, country, cfg_size = _read_config_locale(data, off2 + 20)
                locale = (lang, country)
                offsets_base = off2 + chdr
                sparse = bool(tflags & 0x01)
                offset16 = bool(tflags & 0x02)
                unit = 4 if (sparse or not offset16) else 2
                max_entries = max(0, (min(end, off2 + csize) - offsets_base) // unit)
                for i in range(min(entry_count, max_entries)):
                    if sparse:
                        idx = struct.unpack_from('<H', data, offsets_base + 4 * i)[0]
                        eo16 = struct.unpack_from('<H', data, offsets_base + 4 * i + 2)[0]
                        entry_idx = idx
                        if eo16 == 0xFFFF:
                            continue
                        eoff = off2 + entries_start + eo16 * 4
                    elif offset16:
                        eo16 = struct.unpack_from('<H', data, offsets_base + 2 * i)[0]
                        entry_idx = i
                        if eo16 == 0xFFFF:
                            continue
                        eoff = off2 + entries_start + eo16 * 4
                    else:
                        eo = struct.unpack_from('<I', data, offsets_base + 4 * i)[0]
                        entry_idx = i
                        if eo == 0xFFFFFFFF:
                            continue
                        eoff = off2 + entries_start + eo
                    if eoff + 8 > min(end, len(data)):
                        continue
                    first, eflags = struct.unpack_from('<HH', data, eoff)
                    if eflags & 0x0008:  # FLAG_COMPACT: key u16, flags u16 (dataType<<8), data u32
                        v_type = (eflags >> 8) & 0xFF
                        v_data = struct.unpack_from('<I', data, eoff + 4)[0]
                    else:
                        esize = first
                        if eflags & 0x0001:  # complex/map
                            continue
                        if eoff + esize + 8 > min(end, len(data)):
                            continue
                        v_size, v_res0, v_type, v_data = struct.unpack_from('<HBBI', data, eoff + esize)
                    key = (type_id + type_id_offset, entry_idx)
                    entries.setdefault(key, []).append((locale, v_type, v_data))
            off2 += csize
        self.packages[pkg_id] = {'name': name, 'entries': entries}

    def resolve(self, res_id, prefer=(('zh', 'CN'), ('zh', ''), ('', '')), _depth=0):
        """Resolve a resource id to a string, preferring zh-CN then zh then default."""
        pkg_id = (res_id >> 24) & 0xFF
        type_id = (res_id >> 16) & 0xFF
        entry_idx = res_id & 0xFFFF
        pkg = self.packages.get(pkg_id)
        if not pkg:
            return None
        variants = pkg['entries'].get((type_id, entry_idx))
        if not variants:
            return None
        # choose preferred locale; then any zh; then default; then first
        chosen = None
        for loc in prefer:
            for (vloc, vtype, vdata) in variants:
                if vloc == loc:
                    chosen = (vtype, vdata)
                    break
            if chosen:
                break
        if chosen is None:
            for (vloc, vtype, vdata) in variants:
                if vloc[0] == 'zh':
                    chosen = (vtype, vdata)
                    break
        if chosen is None:
            for (vloc, vtype, vdata) in variants:
                if vloc == ('', ''):
                    chosen = (vtype, vdata)
                    break
        if chosen is None:
            chosen = (variants[0][1], variants[0][2])
        vtype, vdata = chosen
        if vtype == 0x03:  # TYPE_STRING
            if 0 <= vdata < len(self.strings):
                return self.strings[vdata]
        elif vtype in (0x01, 0x07) and _depth < 8:  # reference / dynamic reference
            return self.resolve(vdata, prefer, _depth + 1)
        return None


def get_application_label(manifest_bytes, arsc_bytes=None):
    elements = parse_axml(manifest_bytes)
    arsc = ArscTable(arsc_bytes) if arsc_bytes else None
    for el in elements:
        if el['name'] != 'application':
            continue
        for attr in el['attrs']:
            if attr['name'] == 'label' or attr['res_id'] == 0x01010001:
                if attr['raw']:
                    return attr['raw']
                if attr['type'] == 0x03:
                    return None  # string pool of manifest, not exposed; raw normally set
                if attr['type'] == 0x01 and arsc:
                    return arsc.resolve(attr['data'])
                return None
        break
    return None


if __name__ == '__main__':
    import sys
    man = open(sys.argv[1], 'rb').read()
    arsc = open(sys.argv[2], 'rb').read() if len(sys.argv) > 2 else None
    print(get_application_label(man, arsc))
