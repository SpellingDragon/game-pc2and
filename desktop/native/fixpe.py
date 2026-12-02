"""Patch icon resource data entries in the Go launcher.

The GAS ``.rva`` fields in ``resource.s`` are not relocated by the Go linker,
so the data entries initially point at the resource directory base.  The
resource directory tree tells us where each entry lives; the blobs themselves
are emitted in type/ID order after the directory tables.  Resolve both from the
PE structures instead of assuming fixed file offsets.
"""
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


def resource_leaves(data, base, directory):
    """Return (type, id, entry_file_offset, size) for every leaf, in tree order."""
    seen = set()
    entries = []

    def walk(offset, depth, resource_type):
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
                continue
            resource_id = name & 0x7fffffff
            kind = resource_id if depth == 0 else resource_type
            if target & 0x80000000:
                walk(target & 0x7fffffff, depth + 1, kind)
            else:
                entry = base + (target & 0x7fffffff)
                entries.append((kind, resource_id, entry, u32(data, entry + 4)))

    walk(directory, 0, None)
    return entries


def patch(path):
    data = bytearray(open(path, 'rb').read())
    resource_rva, resource_size, sections = pe_sections(data)
    base = rva_to_offset(resource_rva, sections)
    leaves = resource_leaves(data, base, 0)
    icon_leaves = [item for item in leaves if item[0] == RT_ICON]
    group_leaves = [item for item in leaves if item[0] == RT_GROUP_ICON]
    if len(icon_leaves) != 7:
        raise ValueError(f'Expected 7 icon resources, found {len(icon_leaves)}')
    if len(group_leaves) != 1:
        raise ValueError(f'Expected 1 icon group, found {len(group_leaves)}')

    blob = data.find(PNG, base, base + resource_size)
    if blob < 0:
        raise ValueError('PNG icon blobs are missing from the resource section')
    pointer = blob
    expected = icon_leaves + group_leaves
    for kind, resource_id, entry, size in expected:
        if pointer + size > len(data):
            raise ValueError(f'Resource {resource_id} extends beyond the file')
        signature = PNG if kind == RT_ICON else GROUP
        if bytes(data[pointer:pointer + len(signature)]) != signature:
            raise ValueError(f'Unexpected resource signature for {kind}:{resource_id}')
        struct.pack_into('<I', data, entry, resource_rva + (pointer - base))
        pointer = (pointer + size + 3) & ~3

    open(path, 'wb').write(data)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: fixpe.py <exe>')
    patch(sys.argv[1])
