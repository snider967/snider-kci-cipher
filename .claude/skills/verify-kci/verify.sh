#!/bin/sh
# Drive the real kci CLI the way a user does and keep the evidence. See SKILL.md next to this file.
#   sh .claude/skills/verify-kci/verify.sh launch            build build-verify/kci (own build dir; never touches build/)
#   sh .claude/skills/verify-kci/verify.sh doctor            is that binary current and healthy?
#   sh .claude/skills/verify-kci/verify.sh run FEATURE       drive one feature; prints the run folder; exit 0 = all checks passed
#   sh .claude/skills/verify-kci/verify.sh cleanup RUNDIR    delete the run's scratch files, keep its evidence
#   sh .claude/skills/verify-kci/verify.sh features          list the drivable features
# Run from the repository root. Needs sh, make, a C compiler, python3 (interop only), sha256sum or shasum.
set -u
ROOT=$(pwd)
[ -f "$ROOT/cli/kci.c" ] || { echo "verify.sh: run from the repository root" >&2; exit 1; }
BUILD=build-verify
KCI="$ROOT/$BUILD/kci"
EVROOT="$ROOT/.scratch/verify"   # git-ignored; evidence lives here and survives cleanup
FEATURES="keygen roundtrip-keyfile roundtrip-password tamper-refusal interop-python"

sha() { if command -v sha256sum >/dev/null; then sha256sum "$@"; else shasum -a 256 "$@"; fi; }
size() { wc -c < "$1" | tr -d ' '; }
mode() { stat -c %a "$1" 2>/dev/null || stat -f %Lp "$1"; }
commit() {   # short commit, or "unknown" where git cannot read the checkout (e.g. a Windows-made worktree seen from WSL)
    c=$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null) || { echo unknown; return; }
    git -C "$ROOT" diff --quiet 2>/dev/null && echo "$c" || echo "$c + uncommitted changes"
}

# step "what the user does" CMD...   runs CMD in the work dir, logs command, exit code and stderr to the transcript
step() {
    what=$1; shift
    printf '\n$ %s\n' "$*" >> "$EV/transcript.log"
    "$@" > "$EV/last.out" 2> "$EV/last.err"; rc=$?
    cat "$EV/last.out" "$EV/last.err" >> "$EV/transcript.log"
    printf '[exit %s] %s\n' "$rc" "$what" >> "$EV/transcript.log"
    return $rc
}
pass=0; failn=0
expect() {   # expect "claim" TEST-EXPRESSION
    if eval "$2"; then pass=$((pass + 1)); r=PASS; else failn=$((failn + 1)); r=FAIL; fi
    printf '%s: %s\n' "$r" "$1" | tee -a "$EV/result.txt" >> "$EV/transcript.log"
}
state() { { echo "--- files after: $1"; ls -l "$W"; } >> "$EV/transcript.log"; }

f_keygen() {
    step "generate a key file" "$KCI" keygen key; rc=$?
    expect "keygen exits 0" '[ $rc = 0 ]'
    expect "key file is 32 bytes" '[ "$(size key)" = 32 ]'
    expect "key file is private (0600)" '[ "$(mode key)" = 600 ]'
    cp key key.before
    step "keygen again without -f" "$KCI" keygen key; rc=$?
    expect "second keygen refused (exit 1), key unchanged" '[ $rc = 1 ] && cmp -s key key.before'
    step "keygen -f" "$KCI" keygen -f key; rc=$?
    expect "keygen -f replaces the key" '[ $rc = 0 ] && ! cmp -s key key.before'
    state keygen
}

f_roundtrip_keyfile() {
    "$KCI" keygen key >/dev/null
    head -c 200000 /dev/urandom > plain.bin   # > 3 chunks of 64 KiB
    step "encrypt with a key file" "$KCI" enc -k key plain.bin plain.kci; rc=$?
    expect "enc exits 0" '[ $rc = 0 ]'
    n=$(size plain.bin)   # format 4: 72-byte header, then 16-byte tag per 64 KiB chunk plus the short final chunk
    expect "ciphertext = plaintext + 72-byte header + 16 bytes per chunk" '[ "$(size plain.kci)" = $(( n + 72 + 16 * (n / 65536 + 1) )) ]'
    expect "file starts with magic KCI and format 4" '[ "$(head -c 4 plain.kci | od -An -tx1 | tr -d " ")" = 4b434904 ]'
    step "decrypt with the same key file" "$KCI" dec -k key plain.kci plain.out; rc=$?
    expect "dec exits 0 and output equals the original" '[ $rc = 0 ] && cmp -s plain.bin plain.out'
    expect "decrypted file is private (0600)" '[ "$(mode plain.out)" = 600 ]'
    step "decrypt again onto the existing output" "$KCI" dec -k key plain.kci plain.out; rc=$?
    expect "existing output refused without -f (exit 1)" '[ $rc = 1 ]'
    sha plain.bin plain.kci plain.out >> "$EV/transcript.log"
    state roundtrip-keyfile
}

f_roundtrip_password() {
    printf 'correct horse battery staple\n' > pw
    printf 'hello from verify-kci\n' > note.txt
    step "encrypt with a password file (minimum 100000 iterations, for speed)" "$KCI" enc --password-file pw -i 100000 note.txt note.kci; rc=$?
    expect "enc exits 0" '[ $rc = 0 ]'
    step "decrypt with the password file" "$KCI" dec --password-file pw note.kci note.out; rc=$?
    expect "dec exits 0 and output equals the original" '[ $rc = 0 ] && cmp -s note.txt note.out'
    printf 'wrong horse\n' > pw.bad
    step "decrypt with a wrong password" "$KCI" dec --password-file pw.bad note.kci wrong.out; rc=$?
    expect "wrong password: exit 2, no output file" '[ $rc = 2 ] && [ ! -e wrong.out ]'
    step "encrypt below the iteration minimum" "$KCI" enc --password-file pw -i 99999 note.txt low.kci; rc=$?
    expect "99999 iterations refused, no output" '[ $rc != 0 ] && [ ! -e low.kci ]'
    state roundtrip-password
}

f_tamper_refusal() {
    "$KCI" keygen key >/dev/null; "$KCI" keygen other >/dev/null
    head -c 70000 /dev/urandom > plain.bin
    "$KCI" enc -k key plain.bin good.kci
    for off in 5 40 1000 -1; do   # header byte, key-commitment byte, body, last tag byte
        cp good.kci t$off.kci
        python3 -I -c "import sys; p,o=sys.argv[1],int(sys.argv[2]); b=bytearray(open(p,'rb').read()); b[o]^=1; open(p,'wb').write(b)" t$off.kci $off
        step "decrypt a file with one bit flipped at offset $off" "$KCI" dec -k key t$off.kci out$off; rc=$?
        expect "flip at $off refused (nonzero exit), no output" '[ $rc != 0 ] && [ ! -e out$off ]'
    done
    step "decrypt with the wrong key" "$KCI" dec -k other good.kci wrongkey.out; rc=$?
    expect "wrong key: exit 2 (authentication), no output" '[ $rc = 2 ] && [ ! -e wrongkey.out ]'
    head -c 100 good.kci > short.kci
    step "decrypt a truncated file" "$KCI" dec -k key short.kci short.out; rc=$?
    expect "truncated file refused, no output" '[ $rc != 0 ] && [ ! -e short.out ]'
    expect "no temporary files left behind" '! ls -a | grep -q kci-tmp'
    state tamper-refusal
}

f_interop_python() {
    "$KCI" keygen key >/dev/null
    head -c 5000 /dev/urandom > x   # 5000 bytes: the AVX2 path where available
    step "C tool encrypts" "$KCI" enc -k key x x.kci
    step "independent Python tool decrypts" python3 -I "$ROOT/tools/kci_file.py" dec --key-file key x.kci x.py; rc=$?
    expect "C enc -> Python dec gives the original" '[ $rc = 0 ] && cmp -s x x.py'
    step "Python tool encrypts" python3 -I "$ROOT/tools/kci_file.py" enc --key-file key x y.kci
    step "C tool decrypts" "$KCI" dec -k key y.kci y.c; rc=$?
    expect "Python enc -> C dec gives the original" '[ $rc = 0 ] && cmp -s x y.c'
    state interop-python
}

case ${1:-} in
launch)
    make -s BUILD=$BUILD "$BUILD/kci" || exit 1
    "$KCI" selftest > /dev/null && echo "ready: $KCI ($("$KCI" --help | head -1 | cut -c1-40))" ;;
doctor)
    [ -x "$KCI" ] || { echo "doctor: no $KCI; run launch"; exit 1; }
    if make -q BUILD=$BUILD "$BUILD/kci"; then echo "doctor: binary is current with the sources"; else echo "doctor: STALE binary; run launch"; exit 1; fi
    "$KCI" selftest > /dev/null || { echo "doctor: selftest FAILED"; exit 1; }
    echo "doctor: selftest ok; $("$KCI" --help | head -1)"; echo "doctor: commit $(commit)" ;;
run)
    feat=${2:-}; fn="f_$(echo "$feat" | tr - _)"
    case " $FEATURES " in *" $feat "*) ;; *) echo "unknown feature '$feat'; one of: $FEATURES" >&2; exit 1 ;; esac
    [ -x "$KCI" ] || { echo "run launch first" >&2; exit 1; }
    RUN="$EVROOT/$(date -u +%Y%m%dT%H%M%SZ)-$feat-$$"; EV="$RUN/evidence"
    # scratch files go to a native temp dir: a Windows drive under WSL (/mnt/c) keeps no Unix modes, so 0600 checks would lie
    W=$(mktemp -d "${TMPDIR:-/tmp}/verify-kci.XXXXXX") || exit 1
    mkdir -p "$EV" && echo "$W" > "$RUN/workdir" && cd "$W" || exit 1
    { echo "verify-kci $feat"; date -u; echo "commit $(commit)"; echo "work dir $W"; "$KCI" --help | head -1; } > "$EV/transcript.log"
    : > "$EV/result.txt"
    $fn
    rm -f "$EV/last.out" "$EV/last.err"
    echo "$feat: $pass passed, $failn failed" | tee -a "$EV/result.txt"
    echo "evidence: $EV"; echo "run folder: $RUN"
    [ $failn = 0 ] ;;
cleanup)
    RUN=${2:?cleanup RUNDIR}
    case $RUN in "$EVROOT"/*) ;; *) echo "cleanup: only run folders under $EVROOT" >&2; exit 1 ;; esac
    [ -f "$RUN/workdir" ] || { echo "cleanup: $RUN has no workdir record (already cleaned?)"; exit 0; }
    W=$(cat "$RUN/workdir")
    case $W in "${TMPDIR:-/tmp}"/verify-kci.*) rm -rf "$W" && rm -f "$RUN/workdir" ;; *) echo "cleanup: refusing to remove '$W'" >&2; exit 1 ;; esac
    echo "removed $W; evidence kept in $RUN/evidence" ;;
features) echo "$FEATURES" ;;
*) sed -n '2,8p' "$0"; exit 1 ;;
esac
