"""Patch the icon resources of the Go launcher without hard-coded PE offsets."""
import struct
import sys

PNG = b'\x89PNG\r\n\x1a\n'
GROUP = b'\x00\x00\x01\x00'
RT_ICON = 3
RT_GROUP_ICON = 14


def u16(data, offset):
    return struct.unpack_from('<H', data, offset)[0]


def u32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def pe_sections(data):
    pe = u32(data, 0x3c)
    if data[pe:pe + 4] != b'PE\0\0':
        raise ValueError('Not a PE file')
    coff = pe + 4
    count = u16(data, coff + 2)
    optional_size = u16(data, coff + 16)
    optional = coff + 20
    magic = u16(data, optional)
    if magic == 0x10b:
        directories = optional + 96
    elif magic == 0x20b:
        directories = optional + 112
    else:
        raise ValueError('Unsupported PE optional header')
    resource_rva = u32(data, directories + 2 * 8)
    resource_size = u32(data, directories + 2 * 8 + 4)
    if not resource_rva or not resource_size:
        raise ValueError('PE has no resource directory')
    sections = []
    table = optional + optional_size
    for index in range(count):
        header = table + index * 40
        virtual_size = u32(data, header + 8)
        virtual_address = u32(data, header + 12)
        raw_size = u32(data, header + 16)
        raw_pointer = u32(data, header + 20)
        sections.append((virtual_address, max(virtual_size, raw_size), raw_pointer))
    return resource_rva, resource_size, sections


def rva_to_offset(rva, sections):
    for virtual_address, size, raw_pointer in sections:
        if virtual_address <= rva < virtual_address + size:
            return raw_pointer + (rva - virtual_address)
    raise ValueError(f'RVA not mapped to a section: {rva:#x}')


def resource_entries(data, base, directory, sections, resource_rva):
    seen = set()
    entries = []

    def walk(offset, depth):
        if depth > 4 or offset in seen:
            return
        seen.add(offset)
        position = base + offset
        named = u16(data, position + 12)
        ids = u16(data, position + 14)
        for index in range(named + ids):
            item = position + 16 + index * 8
            name = u32(data, item)
            target = u32(data, item + 4)
            if name & 0x80000000:
                continue  # named resources are not emitted by icon.py
            resource_id = name & 0x7fffffff
            if target & 0x80000000:
                walk(target & 0x7fffffff, depth + 1)
            else:
                entry = base + (target & 0x7fffffff)
                rva = u32(data, entry)
                size = u32(data, entry + 4)
                entries.append((resource_id, rva_to_offset(rva, sections), size))

    walk(directory, 0)
    return entries


def patch(path):
    data = bytearray(open(path, 'rb').read())
    resource_rva, resource_size, sections = pe_sections(data)
    base = rva_to_offset(resource_rva, sections)
    entries = resource_entries(data, base, 0, sections, resource_rva)
    icons = sorted((offset, size) for resource_id, offset, size in entries if resource_id != 0 and size >= 8)
    # Resource IDs are per language directory; distinguish icon blobs by signature instead of ID.
    png_entries = [(offset, size) for offset, size in icons if data[offset:offset + 8] == PNG or data[offset:offset + 4] == PNG[:4]]
    group_entries = [(offset, size) for offset, size in icons if data[offset:offset + 4] == GROUP]
    if len(png_entries) != 7:
        raise ValueError(f'Expected 7 icon resources, found {len(png_entries)}')
    if len(group_entries) != 1:
        raise ValueError(f'Expected 1 icon group, found {len(group_entries)}')
    for offset, size in png_entries + group_entries:
        if offset + size > len(data):
            raise ValueError('Resource entry extends beyond the file')
    for offset, _ in png_entries:
        data[offset:offset + 8] = PNG
    offset, _ = group_entries[0]
    data[offset:offset + 4] = GROUP
    open(path, 'wb').write(data)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: fixpe.py <exe>')
    patch(sys.argv[1])
