#!/usr/bin/env bash
# systemd escaping verification for direnv (upstream defect in
# shell_systemd.go, tracked locally as issue #24 and upstream as
# direnv/direnv#1677).
#
# Documents — as executable tests with od -c byte dumps — how a real systemd
# (PID 1) parses EnvironmentFile entries, and whether `direnv export systemd`
# round-trips values byte-exactly through a transient service.
#
# Usage (needs the running user systemd manager; no root or polkit):
#   tools/systemd-escape-check.sh [PATH_TO_DIRENV]     (default: bin/direnv)
#
# Exit code 0: every check passed for the tested binary.
#
# Expected outcomes per binary (verified with systemd 257 on WSL2 Arch):
#   - real upstream direnv (<= 2.38.2, built from the unmodified Go sources):
#       PART A passes (documents systemd semantics), PART B fails: a value
#       containing a single quote that needs re-quoting arrives corrupted
#       (upstream emits `\'` inside single quotes and the EnvironmentFile
#       parser does not treat a backslash as an escape there).
#   - a fixed direnv (double-quote the value instead, where \" IS honored):
#       everything passes.
#   - this clone: keeps byte parity with upstream on main, so PART B is
#       expected to fail there the same way until the upstream fix is ported
#       to SystemdShell; the port on this branch passes everything.
#
# PART A also documents that a real newline inside a double-quoted value
# survives as a real newline, so multi-line values work in the double-quote
# form.
#
# Dependencies: a running user systemd manager, systemctl, systemd-run,
# printenv, od, a direnv binary.
set -u

DIRENV_BIN="${1:-$(dirname "$0")/../bin/direnv}"
DIRENV_BIN=$(realpath "$DIRENV_BIN")
if [ ! -x "$DIRENV_BIN" ]; then
  echo "error: $DIRENV_BIN is not an executable direnv binary" >&2
  exit 2
fi
for tool in systemctl systemd-run printenv od; do
  command -v "$tool" >/dev/null || { echo "error: $tool is required" >&2; exit 2; }
done
if ! systemctl --user show --property=Version >/dev/null 2>&1; then
  echo "error: this check needs a running user systemd manager (systemctl --user)" >&2
  exit 2
fi

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/project"
FAILURES=0

pass() { echo "PASS: $1"; }
fail() { echo "FAIL: $1"; FAILURES=$((FAILURES + 1)); }

# Apply the current $WORK/env through a real user transient service and dump the
# named variables' bytes (printenv adds one trailing newline per value).
apply() {
  systemd-run --user --pipe --quiet -p EnvironmentFile="$WORK/env" -- /bin/sh -c '
    printenv A1 > "'"$WORK"'/a1.actual" 2>/dev/null
    printenv A2 > "'"$WORK"'/a2.actual" 2>/dev/null
    printenv A3 > "'"$WORK"'/a3.actual" 2>/dev/null
    printenv A4 > "'"$WORK"'/a4.actual" 2>/dev/null
    printenv A5 > "'"$WORK"'/a5.actual" 2>/dev/null
    printenv A6 > "'"$WORK"'/a6.actual" 2>/dev/null
    printenv A7 > "'"$WORK"'/a7.actual" 2>/dev/null
    printenv A8 > "'"$WORK"'/a8.actual" 2>/dev/null
  ' >/dev/null 2>&1
}

check_bytes() {
  local name="$1" actual="$2" expected="$3"
  if cmp -s "$actual" "$expected"; then
    pass "$name"
  else
    fail "$name"
    echo "  expected: $(od -c "$expected" | head -3 | tr -s ' ')"
    echo "  actual:   $(od -c "$actual" | head -3 | tr -s ' ')"
  fi
}

echo "=== PART A: systemd EnvironmentFile semantics (independent of direnv) ==="

# Unquoted values keep inner spaces and are not subject to variable expansion.
cat > "$WORK/env" <<'EOF'
A1=hello big world
A2=$HOME not expanded
EOF
printf 'hello big world\n' > "$WORK/a1.expected"
printf '$HOME not expanded\n' > "$WORK/a2.expected"
apply
check_bytes 'A1 unquoted value keeps inner spaces' \
  "$WORK/a1.actual" "$WORK/a1.expected"
check_bytes 'A2 $VAR is not expanded in an EnvironmentFile' \
  "$WORK/a2.actual" "$WORK/a2.expected"

# Inside double quotes, \" is honored and a single quote is literal: this is
# the quoting a fix can rely on.
cat > "$WORK/env" <<'EOF'
A3="double quotes \" are the \"same\" way"
A4="it's"
EOF
printf 'double quotes " are the "same" way\n' > "$WORK/a3.expected"
printf "it's\n" > "$WORK/a4.expected"
apply
check_bytes 'A3 \" inside double quotes becomes a quote' \
  "$WORK/a3.actual" "$WORK/a3.expected"
check_bytes 'A4 a single quote is literal inside double quotes' \
  "$WORK/a4.actual" "$WORK/a4.expected"

# Inside single quotes, systemd does not honor backslash escapes at all:
# the backslash stays literal and the quote closes the string, so the
# upstream form is corrupted (note the swallowed leading space of the
# unquoted remainder). Doubled quotes are not doubled either.
cat > "$WORK/env" <<'EOF'
A5='single quotes \' works like that'
A6='it''s'
EOF
printf "single quotes \\\\works like that'\n" > "$WORK/a5.expected"
printf 'its\n' > "$WORK/a6.expected"
apply
check_bytes 'A5 \\ inside single quotes is NOT an escape (corruption)' \
  "$WORK/a5.actual" "$WORK/a5.expected"
check_bytes 'A6 doubled quotes inside single quotes are NOT doubled (corruption)' \
  "$WORK/a6.actual" "$WORK/a6.expected"

# A literal \n sequence inside double quotes stays literal; a real newline
# inside double quotes survives as a real newline.
printf 'A7="quotes\\nallow multi lines"\n' > "$WORK/env"
printf 'quotes\\nallow multi lines\n' > "$WORK/a7.expected"
apply
check_bytes 'A7 literal \\n inside double quotes stays literal' \
  "$WORK/a7.actual" "$WORK/a7.expected"

printf 'A8="l1\nl2"\n' > "$WORK/env"
printf 'l1\nl2\n' > "$WORK/a8.expected"
apply
check_bytes 'A8 a real newline inside double quotes survives' \
  "$WORK/a8.actual" "$WORK/a8.expected"

echo "=== PART B: direnv export systemd round trip (binary: $DIRENV_BIN) ==="

# The .envrc is written verbatim so every byte lands literally in the file;
# bash quoting then yields the intended values.
cat > "$WORK/project/.envrc" <<'ENVRC'
export PLAIN='hello big world'
export DQUOTES='double quotes " are the "same" way'
export SINGLE="'single quotes ' works like that'"
export MONEY='$HOME not expanded'
export EACC=café
export EMPTY=
ENVRC

envrc_args=(HOME="$WORK/home" XDG_CONFIG_HOME="$WORK/config" XDG_DATA_HOME="$WORK/data" TERM=dumb)
( cd "$WORK/project" && env "${envrc_args[@]}" "$DIRENV_BIN" allow ) >/dev/null 2>&1

if ! ( cd "$WORK/project" && env "${envrc_args[@]}" "$DIRENV_BIN" export systemd ) \
     > "$WORK/out.env" 2> "$WORK/export.err"; then
  fail "B0 'direnv export systemd' exited with an error"
  sed 's/^/  /' "$WORK/export.err"
  echo "  PART B aborted."
  exit 1
fi

if systemd-run --user --pipe --quiet -p EnvironmentFile="$WORK/out.env" -- /bin/sh -c '
    printenv PLAIN > "'"$WORK"'/b1.actual"
    printenv DQUOTES > "'"$WORK"'/b2.actual"
    printenv SINGLE > "'"$WORK"'/b3.actual"
    printenv MONEY > "'"$WORK"'/b4.actual"
    printenv EACC > "'"$WORK"'/b5.actual"
    printenv EMPTY > "'"$WORK"'/b6.actual"
  ' >/dev/null 2>&1; then
  : # the comparison below reports the mismatches
else
  fail 'B0 the user transient service could not parse the export output'
  echo "  PART B aborted."
  exit 1
fi

printf 'hello big world\n' > "$WORK/b1.expected"
printf 'double quotes " are the "same" way\n' > "$WORK/b2.expected"
# The .envrc yields the value with its own outer single quotes, and a fixed
# binary emits it in full inside double quotes, so they survive.
printf "%s\n" "'single quotes ' works like that'" > "$WORK/b3.expected"
printf '$HOME not expanded\n' > "$WORK/b4.expected"
printf 'caf\xc3\xa9\n' > "$WORK/b5.expected"
printf '\n' > "$WORK/b6.expected"

check_bytes 'B1 spaces round trip (PLAIN)'       "$WORK/b1.actual" "$WORK/b1.expected"
check_bytes 'B2 double quotes round trip (DQUOTES)' "$WORK/b2.actual" "$WORK/b2.expected"
check_bytes 'B3 single quotes round trip (SINGLE)' "$WORK/b3.actual" "$WORK/b3.expected"
check_bytes 'B4 $VAR round trip (MONEY)'         "$WORK/b4.actual" "$WORK/b4.expected"
check_bytes 'B5 UTF-8 round trip (EACC)'         "$WORK/b5.actual" "$WORK/b5.expected"
check_bytes 'B6 empty value round trip (EMPTY)'  "$WORK/b6.actual" "$WORK/b6.expected"

echo "=== summary ==="
if [ "$FAILURES" -eq 0 ]; then
  echo "all checks passed for $DIRENV_BIN"
  exit 0
fi
echo "$FAILURES check(s) failed for $DIRENV_BIN"
exit 1
