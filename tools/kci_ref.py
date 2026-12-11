"""KCI-20 reference sketch, spec v0.5 (see the KCI-20 specification).

Independent check of the spec: reproduces every section 11 test vector (asserted below), and tools/gen_vectors.py builds
tests/kat_vectors.h from it. Experimental, unreviewed cipher.
Run:  python3 -I tools/kci_ref.py          (checks + section 11 vectors)
      python3 -I tools/kci_ref.py --search (re-derive the v0.3 loop rotation sets, kept as history; slow, ~1 min)
The v0.5 rotation table (FROZEN) comes from tools/analysis/kci_rotsearch.c (spec section 4.3, D-027, D-034..D-036).
"""
import os, random, struct, sys

M = 0xFFFFFFFF
rotl = lambda x, n: ((x << n) | (x >> (32 - n))) & M

# Per-iteration loop vectors (cd, mpil, msil, nmp, gat, tos, sos) measured from the 2023 Python (loop model of the 2023 Python cipher)
VEC = [(0,5,2,3,5,2,2), (1,10,10,0,10,6,4), (1,9,6,3,9,5,4), (1,7,7,0,8,5,3),
       (0,10,5,5,10,4,4), (2,13,9,4,13,8,5), (0,9,6,3,9,4,4), (0,7,7,0,9,4,4)]
PACKED = [sum(x << (4 * i) for i, x in enumerate(v)) for v in VEC]
PHI = 0x9E3779B9

# Rotation sets per loop: LOOP_ROT = FROZEN below (v0.5: output of tools/analysis/kci_rotsearch.c; rho1 = 8, rho3 = 16)

STACK_CONST = struct.unpack('<4I', b'KCI 256-bit loop')   # AEAD mode: MAC key block + message keystream
RAW_CONST   = struct.unpack('<4I', b'KCI 256-bit raw!')   # raw mode keystream (domain separation since v0.3, D-024)
DECK_CONST  = struct.unpack('<4I', b'KCI shuffle deck')   # key setup (domain separation)
CHACHA_CONST = struct.unpack('<4I', b'expand 32-byte k')  # cross-check build only
SETUP_SCHED = [r % 8 for r in range(20)]                  # fixed public schedule used only to deal the deck

def rc(r, s):
    return (PACKED[s] + (r + 1) * PHI) & M

def qr(x, a, b, c, d, p):
    x[a] = (x[a] + x[b]) & M; x[d] = rotl(x[d] ^ x[a], p[0])
    x[c] = (x[c] + x[d]) & M; x[b] = rotl(x[b] ^ x[c], p[1])
    x[a] = (x[a] + x[b]) & M; x[d] = rotl(x[d] ^ x[a], p[2])
    x[c] = (x[c] + x[d]) & M; x[b] = rotl(x[b] ^ x[c], p[3])

def perm(x, rots, rcs):
    """rots[r] = rotation set of round r, rcs[r] = round constant (0 disables)."""
    x = list(x)
    for r in range(len(rots)):
        x[r & 3] ^= rcs[r]
        p = rots[r]
        if r % 2 == 0:
            qr(x,0,4,8,12,p); qr(x,1,5,9,13,p); qr(x,2,6,10,14,p); qr(x,3,7,11,15,p)
        else:
            qr(x,0,5,10,15,p); qr(x,1,6,11,12,p); qr(x,2,7,8,13,p); qr(x,3,4,9,14,p)
    return x

def core(const, key, ctr, nonce, rots, rcs):
    s = list(const) + list(struct.unpack('<8I', key)) + [ctr] + list(struct.unpack('<3I', nonce))
    return [(a + b) & M for a, b in zip(perm(s, rots, rcs), s)]

def deal_deck(key):
    """Key setup: the secret loop schedule s_0..s_19 (3 bits each from words 0 and 1)."""
    w = core(DECK_CONST, key, 0, bytes(12), [LOOP_ROT[s] for s in SETUP_SCHED],
             [rc(r, s) for r, s in enumerate(SETUP_SCHED)])
    return [(w[r // 10] >> (3 * (r % 10))) & 7 for r in range(20)]

class Key:
    def __init__(self, key):
        self.key = key
        self.deck = deal_deck(key)
        self.rots = [LOOP_ROT[s] for s in self.deck]
        self.rcs = [rc(r, s) for r, s in enumerate(self.deck)]
    def block(self, ctr, nonce):
        """AEAD-domain block (counter 0 = Poly1305 key, 1.. = message keystream)."""
        return struct.pack('<16I', *core(STACK_CONST, self.key, ctr, nonce, self.rots, self.rcs))
    def block_raw(self, ctr, nonce):
        """Raw-mode block: same deck, raw-mode constants, so it never equals an AEAD block."""
        return struct.pack('<16I', *core(RAW_CONST, self.key, ctr, nonce, self.rots, self.rcs))

# ---------- Poly1305 and AEAD (spec 7: RFC 8439 composition with KCI-20) ----------
P1305 = (1 << 130) - 5

def poly1305(key, msg):
    """Big-integer Poly1305 (RFC 8439 2.5): independent of the C 26-bit-limb version."""
    r = int.from_bytes(key[:16], 'little') & 0x0ffffffc0ffffffc0ffffffc0fffffff
    s = int.from_bytes(key[16:32], 'little')
    acc = 0
    for i in range(0, len(msg), 16):
        acc = (acc + int.from_bytes(msg[i:i + 16] + b'\x01', 'little')) * r % P1305
    return ((acc + s) % (1 << 128)).to_bytes(16, 'little')

def _pad16(b):
    return bytes(-len(b) % 16)

def aead_mac_data(aad, ct):
    return aad + _pad16(aad) + ct + _pad16(ct) + struct.pack('<QQ', len(aad), len(ct))

def aead_encrypt(block_fn, nonce, pt, aad):
    """block_fn(ctr, nonce) -> 64-byte block. Returns (ct, tag)."""
    otk = block_fn(0, nonce)[:32]
    ks = b''.join(block_fn(c, nonce) for c in range(1, 1 + (len(pt) + 63) // 64))
    ct = bytes(a ^ b for a, b in zip(pt, ks))
    return ct, poly1305(otk, aead_mac_data(aad, ct))

# ---------- rotation-set search (reproducible, seeded by the loop table) ----------
def _aval(rots, samples, seed=7):
    rnd = random.Random(seed); tot = n = 0; mn = 999
    for _ in range(samples):
        s = [rnd.getrandbits(32) for _ in range(16)]; b = perm(s, rots, [0] * len(rots))
        for bit in range(0, 512, 3):
            t = list(s); t[bit // 32] ^= 1 << (bit % 32); o = perm(t, rots, [0] * len(rots))
            d = sum(bin(u ^ v).count('1') for u, v in zip(b, o)); tot += d; n += 1; mn = min(mn, d)
    return tot / n, mn

def search_rotations():
    ref2 = _aval([(16, 12, 8, 7)] * 2, 3)[0]
    sets = []
    for s in range(8):
        rnd = random.Random(PACKED[s])
        while True:
            p = (8 * rnd.randrange(1, 4), rnd.randrange(1, 32), 8 * rnd.randrange(1, 4), rnd.randrange(1, 32))
            if p[0] == p[2] or p[1] == p[3] or p[1] % 8 == 0 or p[3] % 8 == 0: continue
            if not (p[1] % 2 or p[3] % 2): continue
            if p in sets: continue
            m3, mn3 = _aval([p] * 3, 3)
            if m3 >= 254 and mn3 >= 200 and _aval([p] * 2, 3)[0] >= 0.95 * ref2:
                break
        sets.append(p)
    return sets

# v0.3 table: output of search_rotations() above (weak 3-round starts, replaced in v0.4)
FROZEN_V03 = [(24, 4, 8, 13), (8, 11, 16, 25), (8, 5, 16, 10), (16, 3, 24, 31),
              (8, 29, 24, 10), (24, 25, 16, 18), (16, 21, 24, 30), (8, 22, 16, 27)]
# v0.4 table (D-027): every 3-loop deck start no weaker than ChaCha in 3-round bias; light 3-round trails (Session 03), replaced in v0.5
FROZEN_V04 = [(16, 3, 24, 27), (8, 11, 16, 25), (8, 5, 16, 10), (8, 13, 16, 2),
              (8, 14, 24, 17), (8, 3, 16, 14), (8, 4, 16, 25), (8, 12, 16, 1)]
# v0.5 table (D-034..D-036): rho1 = 8, rho3 = 16 for every loop; every 3-loop start at ChaCha's 3-round bias and trail weights.
# Loops 0, 4, 5 changed from v0.4.
FROZEN = [(8, 13, 16, 14), (8, 11, 16, 25), (8, 5, 16, 10), (8, 13, 16, 2),
          (8, 10, 16, 1), (8, 3, 16, 30), (8, 4, 16, 25), (8, 12, 16, 1)]
LOOP_ROT = FROZEN

# Spec section 11 test vectors (the hex is copied from the spec; check_spec_vectors() recomputes and asserts it)
SPEC11_KEY = bytes(range(32))
SPEC11_NONCE = bytes.fromhex('000000090000004a00000000')
SPEC11_DECK = [5, 6, 4, 3, 0, 5, 2, 1, 7, 5, 6, 7, 5, 4, 2, 7, 5, 7, 7, 0]
SPEC11_BLOCK1 = bytes.fromhex('b18642e2f33a05b3c62687aa24f1c7c2963df3dc16ac3decea789bdc74de883c'
                              '4eb58470baa1d08fdd5df38cad19a9bab15590231f180337c7f66197ce1e1d6e')
SPEC11_RAW128 = bytes.fromhex('9752f724cc0dbcda8e1083edec32153fc7c38a54bf98ccffb7d73cc0f13a91b3'
                              '189a7f75b71b121d0f2668796774c6bcf2d3e3c74a7d13ff82d388369e8be054'
                              '3447c9cfe6cd6c0c01eb8e8a714e0ea4235c6c4c48f733b68a94c5ac57ecb2d5'
                              'cf81fc7e4c562854ebe3bb6a0dfe6b016b02ef2f5b2a979f3971b9545e590806')
SPEC11_AEAD_NONCE = bytes.fromhex('a0a1a2a3a4a5a6a7a8a9aaab')
SPEC11_AEAD_AAD = b'KCI-20 v0.5'
SPEC11_AEAD_PT = b'Krark-Clan Ironworks: the key chooses the loops.'
SPEC11_AEAD_CT = bytes.fromhex('9ee4ff8a2b2f4a30f4b6e010b72c12a0f721f75e35aef807978a192e55eae54f'
                               'a2ea738a038be48cfb5b93b832501c6e')
SPEC11_AEAD_TAG = bytes.fromhex('5f9aa2068e1fde3178524ff424cf2fee')

def check_spec_vectors():
    """Recompute the section 11 vectors; raises AssertionError on any mismatch."""
    k = Key(SPEC11_KEY)
    assert k.deck == SPEC11_DECK, 'section 11 deck'
    assert k.block(1, SPEC11_NONCE) == SPEC11_BLOCK1, 'section 11 block'
    assert k.block_raw(1, SPEC11_NONCE) + k.block_raw(2, SPEC11_NONCE) == SPEC11_RAW128, 'section 11 raw stream'
    ct, tag = aead_encrypt(k.block, SPEC11_AEAD_NONCE, SPEC11_AEAD_PT, SPEC11_AEAD_AAD)
    assert (ct, tag) == (SPEC11_AEAD_CT, SPEC11_AEAD_TAG), 'section 11 AEAD'

if __name__ == '__main__':
    if '--search' in sys.argv:
        found = search_rotations()
        print('search result:', found, '| matches the v0.3 table:', found == FROZEN_V03)
        sys.exit(0)
    hw = lambda b: bin(int.from_bytes(b, 'big')).count('1')
    key = bytes(range(32)); nonce = bytes.fromhex('000000090000004a00000000')
    # 1. kernel cross-check: ChaCha rotations everywhere, no round constants, ChaCha constants == RFC 8439 2.3.2
    out = struct.pack('<16I', *core(CHACHA_CONST, key, 1, nonce, [(16, 12, 8, 7)] * 20, [0] * 20))
    print('RFC 8439 2.3.2 cross-check:', out.hex().startswith('10f1e7e4d13b5915500fdd1fa32071c4'))
    # 2. loop table, round constants per loop
    for s in range(8):
        print(f'  loop {s}: packed=0x{PACKED[s]:08x} rho={LOOP_ROT[s]}')
    # 3. zero state
    print('zero state fixed point with a loop schedule:', perm([0]*16, [LOOP_ROT[r % 8] for r in range(20)],
          [rc(r, r % 8) for r in range(20)]) == [0]*16)
    # 4. decks: distribution and per-key avalanche
    rnd = random.Random(3)
    counts = [0] * 8
    for _ in range(2000):
        for s in deal_deck(bytes(rnd.getrandbits(8) for _ in range(32))): counts[s] += 1
    print('loop pick counts over 2000 keys (ideal 5000 each):', counts)
    for R in (2, 3, 4, 20):
        tot = n = 0; mn = 512
        for t in range(12):
            k = Key(os.urandom(32)); nn = os.urandom(12); c = rnd.getrandbits(32)
            rots, rcs = k.rots[:R], k.rcs[:R]
            base = core(STACK_CONST, k.key, c, nn, rots, rcs)
            for bit in range(0, 256, 9):   # key bit flips with the SAME deck: tests the round function
                k2 = bytearray(k.key); k2[bit // 8] ^= 1 << (bit % 8)
                o = core(STACK_CONST, bytes(k2), c, nn, rots, rcs)
                d = sum(bin(u ^ v).count('1') for u, v in zip(base, o)); tot += d; n += 1; mn = min(mn, d)
        print(f'rounds={R:2}: mean flipped bits {tot/n:6.1f}/512 (ideal 256), min {mn}')
    k = Key(key)
    print('deck for key 00..1f:', k.deck)
    print('KCI-20 block, key 00..1f, nonce 000000090000004a00000000, ctr 1:')
    print(k.block(1, nonce).hex())
    check_spec_vectors()
    print('section 11 vectors (deck, block, raw stream, AEAD): all match')
