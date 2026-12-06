"""Time the 2023 Python v2 stream cipher (legacy/python/kci_cipher_v2_lite.py) for the historical baseline.
Run with: python3 -I bench/perf/legacy_py.py RUN  (from the repository root). CSV on stdout."""
import sys, time, random, io, contextlib
sys.path.insert(0, 'legacy/python')
with contextlib.redirect_stdout(io.StringIO()):
    import kci_cipher_v2_lite as v2
run = int(sys.argv[1]) if len(sys.argv) > 1 else 0
rng = random.Random(1000 + run)
print('columns,legacy,run,rep,size,seconds')
sizes = [16, 64, 256, 1024, 4096]
for rep in range(7):
    order = sizes[:]; rng.shuffle(order)
    for n in order:
        msg = ''.join(rng.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(n))
        key = rng.getrandbits(63) | 1
        t0 = time.perf_counter()
        with contextlib.redirect_stdout(io.StringIO()):
            ks, ct = v2.enc(key, msg)
        t = time.perf_counter() - t0
        assert v2.dec(ks, ct) == msg
        print(f'legacy,{run},{rep},{n},{t:.6f}', flush=True)
