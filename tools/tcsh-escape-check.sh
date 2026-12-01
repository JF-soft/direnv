#!/usr/bin/env bash
# tcsh escaping verification for direnv (issue #16, upstream PR direnv/direnv#1672)
#
# Documents — as executable tests with od -c byte dumps — how tcsh handles
# escapes, and whether `direnv export tcsh` round-trips values byte-exactly
# through a real tcsh.
#
# Usage:
#   tools/tcsh-escape-check.sh [PATH_TO_DIRENV]     (default: bin/direnv)
#
# Exit code 0: every check passed for the tested binary.
#
# Expected outcomes per binary (all verified on tcsh 6.24.16):
#   - real upstream direnv (<= 2.38.2, built from the unmodified Go sources):
#       PART A passes (documents tcsh semantics), PART B fails:
#       a value containing `"` makes the whole export unparseable
#       (`Unmatched '"'`), and control/UTF-8 bytes arrive corrupted.
#   - direnv-go fork @ fix-tcsh-escape (upstream PR direnv/direnv#1672):
#       everything passes.
#   - this clone: keeps byte parity with upstream on main, so PART B is
#       expected to fail there until the upstream fix is ported to
#       TcshShell.escape; the fix-vim-systemd-escape branch carries the fix
#       and passes everything.
#
# Dependencies: tcsh, od, a direnv binary.
set -u

DIRENV_BIN="${1:-$(dirname "$0")/../bin/direnv}"
DIRENV_BIN=$(realpath "$DIRENV_BIN")
if [ ! -x "$DIRENV_BIN" ]; then
  echo "error: $DIRENV_BIN is not an executable direnv binary" >&2
  exit 2
fi
for tool in tcsh od printf; do
  command -v "$tool" >/dev/null || { echo "error: $tool is required" >&2; exit 2; }
done

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/project"
FAILURES=0

pass() { echo "PASS: $1"; }
fail() { echo "FAIL: $1"; FAILURES=$((FAILURES + 1)); }

# Compare a tcsh-dumped file against the expected bytes.
check_bytes() {
  local name="$1" actual="$2" expected="$3"
  if cmp -s "$actual" "$expected"; then
    pass "$name"
  else
    fail "$name"
    echo "  expected: $(od -c "$expected" | head -2 | tr -s ' ')"
    echo "  actual:   $(od -c "$actual" | head -2 | tr -s ' ')"
  fi
}

# Run a tcsh snippet from $WORK; prints its output, returns its exit status.
# LC_ALL=C keeps the error messages in English for the greps below.
run_tcsh() {
  ( cd "$WORK" && TERM=dumb LC_ALL=C tcsh -f "$1" ) 2>&1
}

echo "=== PART A: tcsh quoting semantics (independent of direnv) ==="

# Outside double quotes, a backslash only escapes the next character: the
# \t \n \r and \xHH sequences collapse to literal characters.
cat > "$WORK/a1.csh" <<'EOF'
setenv T a\tb
echo -n "$T" > a1.actual
EOF
printf 'atb' > "$WORK/a1.expected"
run_tcsh "$WORK/a1.csh" >/dev/null
check_bytes "A1 bare \\t outside quotes collapses to literal 't'" \
  "$WORK/a1.actual" "$WORK/a1.expected"

cat > "$WORK/a2.csh" <<'EOF'
setenv N l1\nl2
echo -n "$N" > a2.actual
EOF
printf 'l1nl2' > "$WORK/a2.expected"
run_tcsh "$WORK/a2.csh" >/dev/null
check_bytes "A2 bare \\n outside quotes collapses to literal 'n'" \
  "$WORK/a2.actual" "$WORK/a2.expected"

cat > "$WORK/a3.csh" <<'EOF'
setenv W a\x1fb
echo -n "$W" > a3.actual
EOF
printf 'ax1fb' > "$WORK/a3.expected"
run_tcsh "$WORK/a3.csh" >/dev/null
check_bytes "A3 bare \\xHH outside quotes collapses to literal chars" \
  "$WORK/a3.actual" "$WORK/a3.expected"

# Inside double quotes tcsh DOES interpret \t \n \r, and passes raw bytes
# (control and UTF-8) through untouched.
cat > "$WORK/a4.csh" <<'EOF'
setenv Q "a\tb"
echo -n "$Q" > a4.actual
EOF
printf 'a\tb' > "$WORK/a4.expected"
run_tcsh "$WORK/a4.csh" >/dev/null
check_bytes "A4 \"\\\\t\" inside double quotes becomes a real TAB" \
  "$WORK/a4.actual" "$WORK/a4.expected"

cat > "$WORK/a5.csh" <<'EOF'
setenv R "a\nb"
echo -n "$R" > a5.actual
EOF
printf 'a\nb' > "$WORK/a5.expected"
run_tcsh "$WORK/a5.csh" >/dev/null
check_bytes "A5 \"\\\\n\" inside double quotes becomes a real LF" \
  "$WORK/a5.actual" "$WORK/a5.expected"

cat > "$WORK/a6.csh" <<'EOF'
setenv S "a\rb"
echo -n "$S" > a6.actual
EOF
printf 'a\rb' > "$WORK/a6.expected"
run_tcsh "$WORK/a6.csh" >/dev/null
check_bytes "A6 \"\\\\r\" inside double quotes becomes a real CR" \
  "$WORK/a6.actual" "$WORK/a6.expected"

# Raw control byte inside double quotes (the byte is written literally into
# the script file with printf, not as a text escape).
printf 'setenv X "a\037b"\necho -n "$X" > a7.actual\n' > "$WORK/a7.csh"
printf 'a\037b' > "$WORK/a7.expected"
run_tcsh "$WORK/a7.csh" >/dev/null
check_bytes "A7 raw 0x1f inside double quotes passes through" \
  "$WORK/a7.actual" "$WORK/a7.expected"

cat > "$WORK/a8.csh" <<'EOF'
setenv V "café"
echo -n "$V" > a8.actual
EOF
printf 'caf\xc3\xa9' > "$WORK/a8.expected"
run_tcsh "$WORK/a8.csh" >/dev/null
check_bytes "A8 raw UTF-8 bytes inside double quotes pass through" \
  "$WORK/a8.actual" "$WORK/a8.expected"

# A real (unescaped) newline inside double quotes is a tcsh parse error.
# The message text is localized (tcsh NLS ignores LC_ALL), so the check
# greps the quoted '"%' part, which both the English ("Unmatched '\"'.")
# and other translations keep.
cat > "$WORK/a9.csh" <<'EOF'
setenv U "a
b"
EOF
if out=$(run_tcsh "$WORK/a9.csh"); then
  fail "A9 real newline inside double quotes should be a parse error"
else
  # Both messages contain the '"%' pair: English "Unmatched '\"'." and the
  # localized ones.
  if echo "$out" | grep -F "\"'"; then
    pass "A9 real newline inside double quotes fails with an unmatched-quote error"
  else
    fail "A9 failed, but not with the expected unmatched-quote error"
    echo "  got: $out"
  fi
fi

echo "=== PART B: direnv export tcsh round trip (binary: $DIRENV_BIN) ==="

# The .envrc is written with bash printf so every byte lands literally in
# the file; bash ANSI-C quoting ($'...') then yields the intended values.
printf "export MULTI=\$'l1\\nl2'\n" > "$WORK/project/.envrc"
printf "export CTRL=\$'\\037\\007esc'\n" >> "$WORK/project/.envrc"
printf "export DQVAL='a\"b'\n" >> "$WORK/project/.envrc"
printf 'export EACC=caf\xc3\xa9\n' >> "$WORK/project/.envrc"
printf 'export SPVAL=dos\\ palabras\n' >> "$WORK/project/.envrc"
printf 'export EMPTY=\n' >> "$WORK/project/.envrc"

envrc_args=(HOME="$WORK/home" XDG_CONFIG_HOME="$WORK/config" XDG_DATA_HOME="$WORK/data" TERM=dumb)
( cd "$WORK/project" && env "${envrc_args[@]}" "$DIRENV_BIN" allow ) >/dev/null 2>&1

if ! ( cd "$WORK/project" && env "${envrc_args[@]}" "$DIRENV_BIN" export tcsh ) \
     > "$WORK/out.tcsh" 2> "$WORK/export.err"; then
  fail "B0 'direnv export tcsh' exited with an error"
  sed 's/^/  /' "$WORK/export.err"
  echo "  PART B aborted."
  exit 1
fi

cat > "$WORK/source.csh" <<EOF
source $WORK/out.tcsh
echo -n "\$MULTI" > b1.actual
echo -n "\$CTRL" > b2.actual
echo -n "\$DQVAL" > b3.actual
echo -n "\$EACC" > b4.actual
echo -n "\$SPVAL" > b5.actual
echo -n "\$EMPTY" > b6.actual
EOF
if ! source_out=$(run_tcsh "$WORK/source.csh"); then
  fail "B0 sourcing the export output fails in tcsh"
  echo "  tcsh said: $source_out"
  echo "  (a value containing a double quote makes the whole export unparseable)"
  echo "  PART B aborted."
  exit 1
fi

printf 'l1\nl2' > "$WORK/b1.expected"
printf '\037\007esc' > "$WORK/b2.expected"
printf 'a"b' > "$WORK/b3.expected"
printf 'caf\xc3\xa9' > "$WORK/b4.expected"
printf 'dos palabras' > "$WORK/b5.expected"
: > "$WORK/b6.expected"

check_bytes "B1 LF round trip (MULTI)"           "$WORK/b1.actual" "$WORK/b1.expected"
check_bytes "B2 control bytes round trip (CTRL)" "$WORK/b2.actual" "$WORK/b2.expected"
check_bytes "B3 double quote round trip (DQVAL)" "$WORK/b3.actual" "$WORK/b3.expected"
check_bytes "B4 UTF-8 round trip (EACC)"         "$WORK/b4.actual" "$WORK/b4.expected"
check_bytes "B5 spaces round trip (SPVAL)"       "$WORK/b5.actual" "$WORK/b5.expected"
check_bytes "B6 empty value round trip (EMPTY)"  "$WORK/b6.actual" "$WORK/b6.expected"

echo "=== summary ==="
if [ "$FAILURES" -eq 0 ]; then
  echo "all checks passed for $DIRENV_BIN"
  exit 0
fi
echo "$FAILURES check(s) failed for $DIRENV_BIN"
exit 1
