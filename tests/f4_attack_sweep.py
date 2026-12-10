#!/usr/bin/env python3
"""Format 4 attack sweep against the CLI (build-san/kci from `make sanitize`) and the Python reference: every-byte flips, every truncation,
multi-chunk flips, header fuzz, wrong key, C<->Python round trips, per-file freshness. Slow (~2 min); not run by CI.
usage: python3 -I tests/f4_attack_sweep.py REPO WORKDIR"""
import os, random, subprocess, sys, time

REPO, WD = sys.argv[1], sys.argv[2]
KCI = os.path.join(REPO, "build-san", "kci")
PY = [sys.executable, "-I", os.path.join(REPO, "tools", "kci_file.py")]
os.makedirs(WD, exist_ok=True)
os.chdir(WD)
rng = random.Random(20261210)
key = bytes(rng.randrange(256) for _ in range(32)); open("k", "wb").write(key)
key2 = bytes(rng.randrange(256) for _ in range(32)); open("k2", "wb").write(key2)
res = {}


def run(cmd):
    p = subprocess.run(cmd, capture_output=True)
    return p.returncode, p.stderr.decode(errors="replace")


def cdec(src, dst="out", k="k", raw=False):
    if os.path.exists(dst): os.remove(dst)
    rc, err = run([KCI, "dec", "-k", k] + (["--raw"] if raw else []) + ["-f", src, dst])
    return rc, err, os.path.exists(dst)


def bad(rc, err, made):
    """a rejection is good if: nonzero exit, not a crash/sanitizer report, no output left behind"""
    crash = rc < 0 or "runtime error" in err or "AddressSanitizer" in err or rc > 3
    return rc != 0 and not crash and not made, crash


def enc_c(src, dst, raw=False):
    rc, err = run([KCI, "enc", "-k", "k"] + (["--raw"] if raw else []) + ["-f", src, dst]); assert rc == 0, err


def write(name, n):
    data = bytes(rng.randrange(256) for _ in range(n)); open(name, "wb").write(data); return data


t0 = time.time()
# T1: every byte of a 1-chunk file (300 B), each bit position cycled, header included
p = write("p300", 300); enc_c("p300", "c300"); c = open("c300", "rb").read()
fails, crashes = [], 0
for o in range(len(c)):
    b = bytearray(c); b[o] ^= 1 << (o % 8); open("t", "wb").write(b)
    ok, cr = bad(*cdec("t")); crashes += cr
    if not ok: fails.append(o)
res["T1 every-byte flip, 1 chunk"] = (len(c), fails, crashes)

# T2: every truncation of the 1-chunk file, and appended garbage
fails, crashes = [], 0
for n in range(len(c)):
    open("t", "wb").write(c[:n]); ok, cr = bad(*cdec("t")); crashes += cr
    if not ok: fails.append(n)
for extra in (1, 15, 16, 17, 65552):
    open("t", "wb").write(c + bytes(extra)); ok, cr = bad(*cdec("t")); crashes += cr
    if not ok: fails.append(f"+{extra}")
res["T2 every truncation + appends"] = (len(c) + 5, fails, crashes)

# T3: 3-chunk file (2*64K + 1000): all header bytes, every chunk boundary +-20, 1500 random offsets
p3 = write("p3", 2 * 65536 + 1000); enc_c("p3", "c3"); c3 = open("c3", "rb").read()
offs = set(range(72))
for bnd in (72, 72 + 65552, 72 + 2 * 65552, len(c3)):
    offs |= {x for x in range(bnd - 20, bnd + 20) if 0 <= x < len(c3)}
offs |= {rng.randrange(len(c3)) for _ in range(1500)}
fails, crashes = [], 0
for o in sorted(offs):
    b = bytearray(c3); b[o] ^= 0x80; open("t", "wb").write(b)
    ok, cr = bad(*cdec("t")); crashes += cr
    if not ok: fails.append(o)
res["T3 multi-chunk flips"] = (len(offs), fails, crashes)

# T4: random header fuzz: random bytes, mutated valid headers, magic + random
fails, crashes = [], 0
N4 = 3000
for i in range(N4):
    mode = i % 3
    if mode == 0: b = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 200)))
    elif mode == 1:
        b = bytearray(c)
        for _ in range(rng.randrange(1, 6)): b[rng.randrange(72)] = rng.randrange(256)
        b = bytes(b)
    else: b = c[:6] + bytes(rng.randrange(256) for _ in range(rng.randrange(0, 400)))
    open("t", "wb").write(b)
    ok, cr = bad(*cdec("t")); crashes += cr
    if not ok and b != c: fails.append(i)
    rc, err, made = cdec("t", raw=True); crashes += ("runtime error" in err or "AddressSanitizer" in err or rc < 0)
res["T4 header fuzz (AEAD + --raw dec)"] = (N4, fails, crashes)

# T5: wrong key on every size class -> exit 2 at commitment, no output
fails, crashes = [], 0
for n in (0, 1, 65535, 65536, 65537):
    write("pw", n); enc_c("pw", "cw")
    rc, err, made = cdec("cw", k="k2"); ok, cr = bad(rc, err, made); crashes += cr
    if not ok or rc != 2: fails.append(n)
res["T5 wrong key, 5 sizes"] = (5, fails, crashes)

# T6: C <-> Python round trips at sizes around chunk boundaries and random
sizes = [0, 1, 15, 16, 17, 63, 64, 65, 65535, 65536, 65537, 131071, 131072, 131073, 196608] + [rng.randrange(1, 300000) for _ in range(10)]
fails = []
for n in sizes:
    d = write("px", n)
    enc_c("px", "cx")
    rc, err = run(PY + ["dec", "--key-file", "k", "cx", "py_out"])
    if rc != 0 or open("py_out", "rb").read() != d: fails.append(("C->Py", n))
    rc, err = run(PY + ["enc", "--key-file", "k", "px", "cy"])
    rc2, err2, made = cdec("cy")
    if rc or rc2 or open("out", "rb").read() != d: fails.append(("Py->C", n))
    rc, err = run(PY + ["dec", "--key-file", "k", "cy", "py_out"])
    if rc != 0 or open("py_out", "rb").read() != d: fails.append(("Py->Py", n))
res["T6 C<->Python round trips"] = (len(sizes) * 3, fails, 0)

# T7: Python reference also rejects flips: every header byte, then every 7th body byte
fails = []
t7 = sorted(set(range(72)) | set(range(72, len(c), 7)))
for o in t7:
    b = bytearray(c); b[o] ^= 1; open("t", "wb").write(b)
    if os.path.exists("py_out"): os.remove("py_out")
    rc, err = run(PY + ["dec", "--key-file", "k", "t", "py_out"])
    if rc == 0: fails.append(o)
res["T7 Python rejects flips"] = (len(t7), fails, 0)

# T8: same plaintext + key twice -> different salt, prefix, commitment, ciphertext
enc_c("p300", "ca"); enc_c("p300", "cb")
a, b = open("ca", "rb").read(), open("cb", "rb").read()
same = [n for n, sl in (("salt", slice(12, 28)), ("prefix", slice(28, 35)), ("commit", slice(40, 72)), ("body", slice(72, None))) if a[sl] == b[sl]]
res["T8 fresh salt/prefix/commit per file"] = (4, same, 0)

for k, (n, f, cr) in res.items():
    print(f"{k:40s} cases {n:6d}  failures {len(f):4d}  crashes {cr}" + (f"  e.g. {f[:8]}" if f else ""))
print(f"time {time.time() - t0:.0f}s")
