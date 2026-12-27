"""Turns whitelist.txt into list.png, which the Whitelist mod reads.   python make_list.py        python make_list.py test

The picture is 80 x 64. Every entry is 5 pixels, 16 entries a row. A pixel holds 3 digits (red, green, blue), each as digit * 25 + 12.
An entry is 12 digits and a 3 digit check sum. Entry 0 is 421700 and the number of IDs; the others are Steam IDs without their first 5 digits (76561).
The last entry is a fingerprint of the list: the mod skips a picture whose fingerprint it already read.
"""
import hashlib, re, struct, sys, zlib

MOST = 1022


def read_ids(text):
    ids = []
    for n, line in enumerate(text.splitlines(), 1):
        s = line.split('#')[0].strip().lstrip('\ufeff')
        if not s:
            continue
        if not re.fullmatch(r'76561[0-9]{12}', s):
            raise SystemExit('whitelist.txt, line %d: "%s" is not a Steam ID (17 digits, starting with 76561). The old picture stays.' % (n, s))
        if s not in ids:
            ids.append(s)
    if not ids:
        raise SystemExit('whitelist.txt has no Steam IDs. That would lock everyone out, so the old picture stays.')
    if len(ids) > MOST:
        raise SystemExit('whitelist.txt has %d Steam IDs, the most is %d.' % (len(ids), MOST))
    return ids


def picture(ids):
    digits = ''
    mark = '%012d' % (int(hashlib.sha256(' '.join(ids).encode()).hexdigest(), 16) % (10 ** 12 - 1) + 1)
    for e in ['421700%06d' % len(ids)] + [i[5:] for i in ids] + ['0' * 12] * (MOST - len(ids)) + [mark]:
        digits += e + '%03d' % sum(int(d) * (k + 1) for k, d in enumerate(e))
    rows = b''
    for y in range(64):
        rows += b'\0'
        for x in range(80):
            p = (y * 80 + x) * 3
            rows += bytes([int(d) * 25 + 12 for d in digits[p:p + 3]] + [255])

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 80, 64, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b'')


def read_back(png):
    """what the mod does, to check the picture"""
    raw = zlib.decompress(png[png.index(b'IDAT') + 4:-16])
    px = b''.join(raw[y * 321 + 1:y * 321 + 321] for y in range(64))
    d = ''.join(str(px[i] // 25) for i in range(len(px)) if i % 4 < 3)
    out = []
    for s in range(1 + int(d[6:12])):
        e, check = d[s * 15:s * 15 + 12], int(d[s * 15 + 12:s * 15 + 15])
        assert check == sum(int(c) * (k + 1) for k, c in enumerate(e))
        out.append(e)
    assert out[0][:6] == '421700'
    return ['76561' + e for e in out[1:]]


if __name__ == '__main__':
    if sys.argv[1:] == ['test']:
        many = ['76561%012d' % (198000000000 + k * 7919) for k in range(MOST)] + []
        for ids in (many, many[:1], many[:16], ['76561202255233023', '76561197960265729']):
            assert read_back(picture(ids)) == ids
        assert picture(many[:2]) == picture(many[:2]) != picture([many[0], many[2]])
        assert read_ids('# friends\n76561198000000001  # me\n\n76561198000000001\n') == ['76561198000000001']
        for bad in ('', '7656119800000000', 'https://steamcommunity.com/id/me'):
            try:
                read_ids(bad)
            except SystemExit:
                continue
            raise AssertionError(bad)
        print('ok')
    else:
        ids = read_ids(open('whitelist.txt', encoding='utf-8').read())
        with open('list.png', 'wb') as f:
            f.write(picture(ids))
        print('list.png holds %d Steam IDs' % len(ids))
