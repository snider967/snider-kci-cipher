"""Independent Python reader/writer for KCI-20 file format 4 (spec v0.6 draft section 10), built only on tools/kci_ref.py
and hashlib. Used by tests/cli_test.sh to cross-check the C CLI. Slow (pure Python); small files only.

  python3 -I tools/kci_file.py dec (--key-file K | --password-file P) [--raw] IN OUT
  python3 -I tools/kci_file.py enc (--key-file K | --password-file P) [--iterations N] [--raw] IN OUT
Exit 0 = ok, 2 = authentication failed, 1 = other error.
"""
import hashlib, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kci_ref as K  # noqa: E402

MAGIC = b'KCI\x04'   # format 4 = KCI-20 v0.6 (D-052); format 3 was v0.5 (refused, D-055)
CHUNK = 65536        # AEAD chunk (D-050); header byte 6 = log2(CHUNK)

def keystream_xor(k, nonce, data, raw=False):
    out = bytearray()
    for i in range(0, len(data), 64):
        blk = (k.block_raw if raw else k.block)(1 + i // 64, nonce)
        out += bytes(a ^ b for a, b in zip(data[i:i + 64], blk))
    return bytes(out)

def key_from(args, salt, iterations):
    if '--key-file' in args:
        key = open(args[args.index('--key-file') + 1], 'rb').read()
        assert len(key) == 32, 'key file must be 32 bytes'
        return key
    pw = open(args[args.index('--password-file') + 1], 'rb').read().split(b'\n')[0].rstrip(b'\r')
    return hashlib.pbkdf2_hmac('sha256', pw, salt, iterations, 32)

def main(argv):
    cmd, args, src, dst = argv[0], argv[1:-2], argv[-2], argv[-1]
    data = open(src, 'rb').read()
    if cmd == 'enc':
        raw = '--raw' in args
        pw_mode = '--password-file' in args
        it = int(args[args.index('--iterations') + 1]) if '--iterations' in args else 600000
        salt = os.urandom(16) if (pw_mode or not raw) else bytes(16)
        if raw:
            nonce = os.urandom(12)
            hdr = MAGIC + bytes([1, 1 if pw_mode else 0, 0, 0]) + struct.pack('<I', it if pw_mode else 0) + salt + nonce
            k = K.Key(key_from(args, salt, it))
            open(dst, 'wb').write(hdr + keystream_xor(k, nonce, data, raw=True))
            return 0
        prefix = os.urandom(7)
        k = K.Key(K.file_subkey(key_from(args, salt, it), salt))
        hdr = MAGIC + bytes([0, 1 if pw_mode else 0, 16, 0]) + struct.pack('<I', it if pw_mode else 0) + salt + prefix + bytes(5)
        hdr += K.commitment(k, prefix)
        chunks = [data[i:i + CHUNK] for i in range(0, len(data) - len(data) % CHUNK, CHUNK)] + [data[len(data) - len(data) % CHUNK:]]
        body = b''.join(c + t for c, t in K.chunked_seal(k, prefix, chunks, hdr))
        open(dst, 'wb').write(hdr + body)
        return 0
    if cmd == 'dec':
        def refuse(why):
            print(f'kci_file.py: {why}', file=sys.stderr)
            return 1
        # Same header checks as cli/kci.c (cmd_dec), as explicit tests rather than asserts (python -O strips asserts).
        if len(data) < 40 or data[:4] != MAGIC:
            return refuse('not a KCI-20 format 4 file')
        mode, kdf, it = data[4], data[5], struct.unpack('<I', data[8:12])[0]
        salt = data[12:28]
        if (mode not in (0, 1) or kdf not in (0, 1) or data[7] or data[6] != (16 if mode == 0 else 0)
                or (mode == 0 and data[35:40] != bytes(5)) or (kdf == 0 and it != 0) or (kdf == 0 and mode == 1 and salt != bytes(16))):
            return refuse('unsupported or corrupt header')
        if kdf == 1 and not 100000 <= it <= 100000000:
            return refuse('header asks for an iteration count outside the accepted range')
        if (kdf == 1) != ('--password-file' in args):
            return refuse('key option does not match the file (password vs key file)')
        # A raw file only with --raw: flipping the mode byte of an AEAD file must not silently turn off authentication.
        if mode == 1 and '--raw' not in args:
            return refuse('raw (unauthenticated) file: pass --raw to accept it')
        if mode == 1:
            k = K.Key(key_from(args, salt, it))
            open(dst, 'wb').write(keystream_xor(k, data[28:40], data[40:], raw=True))
            return 0
        hdr, body, prefix = data[:72], data[72:], data[28:35]
        k = K.Key(K.file_subkey(key_from(args, salt, it), salt))
        def auth_fail():
            print('kci_file.py: authentication failed', file=sys.stderr)
            return 2
        if len(hdr) < 72 or K.commitment(k, prefix) != hdr[40:72]:
            return auth_fail()
        out, i, rec = b'', 0, CHUNK + 16
        while True:
            r = body[i * rec:(i + 1) * rec]
            last = len(r) < rec
            if len(r) < 16:
                return auth_fail()
            nonce = K.chunk_nonce(prefix, i, 1 if last else 0)
            pt = keystream_xor(k, nonce, r[:-16])
            if K.aead_encrypt(k.block, nonce, pt, hdr)[1] != r[-16:]:
                return auth_fail()
            out += pt; i += 1
            if last:
                break
        open(dst, 'wb').write(out)
        return 0
    print(__doc__, file=sys.stderr)
    return 1

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
