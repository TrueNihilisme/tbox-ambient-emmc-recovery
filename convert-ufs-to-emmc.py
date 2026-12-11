#!/usr/bin/env python3
"""Build Qualcomm firehose XML for a Carlinkit Tbox Ambient (SM6225) with eMMC
from a Carlinkit QFIL package that was made for UFS.

The package's rawprogram XML uses 4096-byte sectors and 6 UFS LUNs. An eMMC box
has 512-byte sectors and one user area. This script takes every image from the
package, finds the partition with the same name in the box's own GPT, and
writes the image at the same offset inside that partition.

Commands:
  backup-xml BOX_GPT OUT.xml
      Read list for backing up every partition except the large/volatile ones
      (super, userdata, rawdump, logdump, qcache). Use with fh_loader
      --convertprogram2read.
  flash-xml BOX_GPT PACKAGE_DIR OUT.xml [--region EU|CN|JP]
      Write list for the package in PACKAGE_DIR. Without --region the modem
      data partitions (fsg, modemst1, modemst2) are left as they are. With
      --region the fsg image and modemst wipe from rawprogram0_FFBM_<REGION>
      are added, as in the package's own regional variant.

BOX_GPT is the first 34 sectors (17408 bytes) read from the box (read-gpt.xml).
Requires Python 3, no extra modules.
"""
import os, re, struct, sys

EMMC = 512
UFS = 4096
ALWAYS_SKIP = {'persist', 'PrimaryGPT', 'BackupGPT', 'logfs'}  # unique box data and the partition table itself
MODEM_DATA = {'fsg', 'modemst1', 'modemst2'}
BACKUP_SKIP = {'super', 'userdata', 'rawdump', 'logdump', 'qcache'}


def read_gpt(path, sector):
    data = open(path, 'rb').read()
    hdr = data[sector:sector + 92]
    if hdr[:8] != b'EFI PART':
        sys.exit(f'{path}: no GPT header at sector 1 (sector size {sector})')
    count, entry_size = struct.unpack('<II', hdr[80:88])
    entries_lba = struct.unpack('<Q', hdr[72:80])[0]
    parts = {}
    for i in range(count):
        e = data[entries_lba * sector + i * entry_size: entries_lba * sector + (i + 1) * entry_size]
        if len(e) < entry_size or e[:16] == b'\0' * 16:
            continue
        first, last = struct.unpack('<QQ', e[32:48])
        name = e[56:128].decode('utf-16le').rstrip('\0')
        parts[name] = (first, last - first + 1)
    return parts


def programs(xml_text):
    for m in re.finditer(r'<program\s([^>]*)/>', xml_text):
        yield dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))


def write_xml(path, lines):
    body = ['<?xml version="1.0" ?>', '<data>'] + lines + ['</data>']
    with open(path, 'w', newline='\r\n') as f:
        f.write('\n'.join(body) + '\n')


def entry(label, filename, start, count, file_offset=0):
    return (f'<program SECTOR_SIZE_IN_BYTES="{EMMC}" file_sector_offset="{file_offset}" '
            f'filename="{filename}" label="{label}" num_partition_sectors="{count}" '
            f'physical_partition_number="0" start_sector="{start}" />')


def backup_xml(box_gpt, out):
    box = read_gpt(box_gpt, EMMC)
    lines, total = [], 0
    for name, (start, count) in sorted(box.items(), key=lambda kv: kv[1][0]):
        if name in BACKUP_SKIP:
            continue
        lines.append(entry(name, f'{name}.bin', start, count))
        total += count * EMMC
    write_xml(out, lines)
    print(f'{len(lines)} partitions, {total // 2**20} MB -> {out}')


def flash_xml(box_gpt, pkg, out, region):
    box = read_gpt(box_gpt, EMMC)
    pkg_parts = {}
    for lun in range(6):
        p = os.path.join(pkg, f'gpt_main{lun}.bin')
        if os.path.exists(p):
            for name, v in read_gpt(p, UFS).items():
                pkg_parts[(lun, name)] = v
    src = next((os.path.join(pkg, n) for n in ('rawprogram0_split.xml', 'rawprogram0.xml')
                if os.path.exists(os.path.join(pkg, n))), None)
    if not src or not pkg_parts:
        sys.exit(f'{pkg}: rawprogram0_split.xml / gpt_main*.bin not found - point to the unpacked package folder')
    items = [a for a in programs(open(src).read())]
    skip = set(ALWAYS_SKIP)
    if region:
        reg = os.path.join(pkg, f'rawprogram0_FFBM_{region}.xml_bak')
        if not os.path.exists(reg):
            sys.exit(f'{reg} not found')
        regional = {a['label']: a for a in programs(open(reg).read()) if a['label'] in MODEM_DATA}
        items = [regional.get(a['label'], a) for a in items]
    else:
        skip |= MODEM_DATA

    lines, skipped, problems, total = [], [], [], 0
    for a in items:
        fn, label, lun = a.get('filename', ''), a['label'], int(a['physical_partition_number'])
        if not fn:
            continue
        if label in skip:
            skipped.append(label)
            continue
        if label not in box:
            problems.append(f'{label}: no such partition in the box')
            continue
        if (lun, label) not in pkg_parts:
            problems.append(f'{label}: not in package GPT (LUN {lun})')
            continue
        if not a['start_sector'].isdigit():
            problems.append(f'{label}: start_sector is an expression ({a["start_sector"]})')
            continue
        fpath = os.path.join(pkg, fn)
        if not os.path.exists(fpath):
            problems.append(f'{label}: file {fn} missing')
            continue
        offset = (int(a['start_sector']) - pkg_parts[(lun, label)][0]) * UFS
        length = int(a['num_partition_sectors']) * UFS
        box_start, box_count = box[label]
        if offset + length > box_count * EMMC:
            problems.append(f'{label}: {fn} does not fit (needs {offset + length} bytes, partition has {box_count * EMMC})')
            continue
        lines.append(entry(label, fn, box_start + offset // EMMC, length // EMMC,
                           int(a.get('file_sector_offset', '0')) * (UFS // EMMC)))
        total += length
    if problems:
        print('NOT WRITTEN - fix first:', *problems, sep='\n  ')
        sys.exit(1)
    write_xml(out, lines)
    print(f'{len(lines)} images, up to {total / 2**30:.2f} GB -> {out}')
    print('left as on the box:', ', '.join(sorted(set(skipped))))


if __name__ == '__main__':
    args = sys.argv[1:]
    region = None
    if '--region' in args:
        i = args.index('--region')
        region = args[i + 1].upper()
        del args[i:i + 2]
    if len(args) == 3 and args[0] == 'backup-xml':
        backup_xml(args[1], args[2])
    elif len(args) == 4 and args[0] == 'flash-xml':
        flash_xml(args[1], args[2], args[3], region)
    else:
        sys.exit(__doc__)
