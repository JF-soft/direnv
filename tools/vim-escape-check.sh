#!/usr/bin/env bash
# Vim escaping verification for direnv (upstream defect in shell_vim.go,
# tracked locally as issue #23 and upstream as direnv/direnv#1676).
#
# Documents — as executable tests with od -c byte dumps — how Vim script
# handles setenv() values, and whether `direnv export vim` round-trips values
# byte-exactly through a real nvim.
#
# Usage:
#   tools/vim-escape-check.sh [PATH_TO_DIRENV]     (default: bin/direnv)
#
# Exit code 0: every check passed for the tested binary.
#
# Expected outcomes per binary (verified with nvim 0.12.6):
#   - real upstream direnv (<= 2.38.2, built from the unmodified Go sources):
#       PART A passes (documents Vim semantics), PART B fails: a value
#       containing a real newline arrives as the literal sequence `\n`
#       (upstream emits `'a\nb'` and Vim script single-quoted strings do
#       not interpret escapes; upstream marks the function TODO).
#   - a fixed direnv (double-quoted strings, where "\n" is a NUL in the Vim
#       string that setenv exports as a real LF): everything passes.
#   - this clone: keeps byte parity with upstream, so PART B is expected to
#       fail the same way until the upstream fix is ported to VimShell.
#
# PART A also documents that a real newline inside a single-quoted string is
# a Vim parse error (E115), so a correct fix must use double-quoted strings.
#
# PART B compares the bytes the child environment really holds (through
# printenv), so it needs nvim to be able to run a POSIX shell; on Windows
# nvim (which runs cmd.exe for system()) it is skipped.
#
# Dependencies: nvim, od, printf, a direnv binary.
set -u

DIRENV_BIN="${1:-$(dirname "$0")/../bin/direnv}"
DIRENV_BIN=$(realpath "$DIRENV_BIN")
if [ ! -x "$DIRENV_BIN" ]; then
  echo "error: $DIRENV_BIN is not an executable direnv binary" >&2
  exit 2
fi
for tool in nvim od printf; do
  command -v "$tool" >/dev/null || { echo "error: $tool is required" >&2; exit 2; }
done

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/project"
FAILURES=0

pass() { echo "PASS: $1"; }
fail() { echo "FAIL: $1"; FAILURES=$((FAILURES + 1)); }
skip() { echo "SKIP: $1"; }

# Run one nvim headless script; echoes nvim's output. Returns 0 when the
# script ran (the caller checks for the output file itself).
run_nvim() {
  local script=$1
  ( cd "$WORK" && nvim --headless -u NONE \
      -c "source $(cygpath -w "$script" 2>/dev/null || printf %s "$script")" \
      -c 'qa!' ) 2>&1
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

echo "=== PART A: Vim script setenv semantics (independent of direnv) ==="

# Inside single quotes, backslashes are literal: the \n sequence stays the
# two characters backslash and n.
cat > "$WORK/a1.vim" <<'EOF'
call setenv('A1', 'a\nb')
call writefile([$A1], 'a1.actual', 'b')
EOF
printf 'a\\nb' > "$WORK/a1.expected"
out=$(run_nvim "$WORK/a1.vim")
if [ -f "$WORK/a1.actual" ]; then
  check_bytes 'A1 \n inside single quotes stays literal' \
    "$WORK/a1.actual" "$WORK/a1.expected"
else
  fail "A1 script did not run"
  echo "  nvim said: $out"
fi

# Doubling a quote is the only escape inside single quotes.
cat > "$WORK/a2.vim" <<'EOF'
call setenv('A2', 'it''s')
call writefile([$A2], 'a2.actual', 'b')
EOF
printf "it's" > "$WORK/a2.expected"
run_nvim "$WORK/a2.vim" >/dev/null
check_bytes 'A2 doubled quote inside single quotes becomes one quote' \
  "$WORK/a2.actual" "$WORK/a2.expected"

# Raw bytes pass through inside single quotes.
printf "call setenv('A3', 'a\037b')\ncall writefile([\$A3], 'a3.actual', 'b')\n" \
  > "$WORK/a3.vim"
printf 'a\037b' > "$WORK/a3.expected"
run_nvim "$WORK/a3.vim" >/dev/null
check_bytes 'A3 raw control byte inside single quotes passes through' \
  "$WORK/a3.actual" "$WORK/a3.expected"

cat > "$WORK/a4.vim" <<'EOF'
call setenv('A4', 'café')
call writefile([$A4], 'a4.actual', 'b')
EOF
printf 'caf\xc3\xa9' > "$WORK/a4.expected"
run_nvim "$WORK/a4.vim" >/dev/null
check_bytes 'A4 raw UTF-8 bytes inside single quotes pass through' \
  "$WORK/a4.actual" "$WORK/a4.expected"

# A real (unescaped) newline inside single quotes is a parse error: the
# single-quote form therefore cannot represent multi-line values.
cat > "$WORK/a5.vim" <<'EOF'
call setenv('A5', 'a
b')
call writefile([$A5], 'a5.actual', 'b')
EOF
out=$(run_nvim "$WORK/a5.vim")
if echo "$out" | grep -q "E115"; then
  pass 'A5 real newline inside single quotes fails with E115'
else
  fail 'A5 real newline inside single quotes should fail with E115'
  echo "  nvim said: $out"
fi

# Inside double quotes "\n" is a NUL in the Vim string (Vim strings cannot
# hold a NL; it is stored as NUL), and setenv exports that NUL as a real LF.
cat > "$WORK/a6.vim" <<'EOF'
call setenv('A6', "a\nb")
call writefile([$A6], 'a6.actual', 'b')
call system('printenv A6 > a6.env.actual')
EOF
printf 'a\0b' > "$WORK/a6.expected"
printf 'a\nb\n' > "$WORK/a6.env.expected"
out=$(run_nvim "$WORK/a6.vim")
if [ -f "$WORK/a6.actual" ]; then
  check_bytes 'A6 \n inside double quotes is a NUL in the Vim string' \
    "$WORK/a6.actual" "$WORK/a6.expected"
  if [ -s "$WORK/a6.env.actual" ]; then
    check_bytes 'A6 setenv exports that NUL as a real LF' \
      "$WORK/a6.env.actual" "$WORK/a6.env.expected"
  else
    skip 'A6 environment check (nvim could not run printenv)'
  fi
else
  fail "A6 script did not run"
  echo "  nvim said: $out"
fi

cat > "$WORK/a7.vim" <<'EOF'
call setenv('A7', "a\"b")
call writefile([$A7], 'a7.actual', 'b')
EOF
printf 'a"b' > "$WORK/a7.expected"
run_nvim "$WORK/a7.vim" >/dev/null
check_bytes 'A7 \" inside double quotes becomes a quote' \
  "$WORK/a7.actual" "$WORK/a7.expected"

echo "=== PART B: direnv export vim round trip (binary: $DIRENV_BIN) ==="

# The .envrc is written with bash printf so every byte lands literally in
# the file; bash ANSI-C quoting ($'...') then yields the intended values.
printf "export MULTI=\$'l1\\nl2'\n" > "$WORK/project/.envrc"
printf "export DQVAL='it'\"'\"'s'\n" >> "$WORK/project/.envrc"
printf 'export EACC=caf\xc3\xa9\n' >> "$WORK/project/.envrc"
printf 'export SPVAL=dos\\ palabras\n' >> "$WORK/project/.envrc"
printf "export CTRL=\$'\\037\\007esc'\n" >> "$WORK/project/.envrc"
printf 'export EMPTY=\n' >> "$WORK/project/.envrc"

envrc_args=(HOME="$WORK/home" XDG_CONFIG_HOME="$WORK/config" XDG_DATA_HOME="$WORK/data" TERM=dumb)
( cd "$WORK/project" && env "${envrc_args[@]}" "$DIRENV_BIN" allow ) >/dev/null 2>&1

if ! ( cd "$WORK/project" && env "${envrc_args[@]}" "$DIRENV_BIN" export vim ) \
     > "$WORK/out.vim" 2> "$WORK/export.err"; then
  fail "B0 'direnv export vim' exited with an error"
  sed 's/^/  /' "$WORK/export.err"
  echo "  PART B aborted."
  exit 1
fi

# Dump the child environment's real bytes: printenv appends one newline,
# which the expected files include. Sourcing the export sets the variables
# in the nvim process, so the children inherit them.
cat > "$WORK/source.vim" <<EOF
source $WORK/out.vim
call system('printenv MULTI > b1.actual')
call system('printenv DQVAL > b2.actual')
call system('printenv EACC > b3.actual')
call system('printenv SPVAL > b4.actual')
call system('printenv CTRL > b5.actual')
call system('printenv EMPTY > b6.actual')
EOF
out=$(run_nvim "$WORK/source.vim")
if [ ! -s "$WORK/b3.actual" ]; then
  fail "B0 sourcing the export output fails in nvim"
  echo "  nvim said: $out"
  echo "  PART B aborted."
  exit 1
fi

printf 'l1\nl2\n' > "$WORK/b1.expected"
printf "it's\n" > "$WORK/b2.expected"
printf 'caf\xc3\xa9\n' > "$WORK/b3.expected"
printf 'dos palabras\n' > "$WORK/b4.expected"
printf '\037\007esc\n' > "$WORK/b5.expected"
printf '\n' > "$WORK/b6.expected"

check_bytes 'B1 LF round trip (MULTI)'           "$WORK/b1.actual" "$WORK/b1.expected"
check_bytes 'B2 quote round trip (DQVAL)'        "$WORK/b2.actual" "$WORK/b2.expected"
check_bytes 'B3 UTF-8 round trip (EACC)'         "$WORK/b3.actual" "$WORK/b3.expected"
check_bytes 'B4 spaces round trip (SPVAL)'       "$WORK/b4.actual" "$WORK/b4.expected"
check_bytes 'B5 control bytes round trip (CTRL)' "$WORK/b5.actual" "$WORK/b5.expected"
check_bytes 'B6 empty value round trip (EMPTY)'  "$WORK/b6.actual" "$WORK/b6.expected"

echo "=== summary ==="
if [ "$FAILURES" -eq 0 ]; then
  echo "all checks passed for $DIRENV_BIN"
  exit 0
fi
echo "$FAILURES check(s) failed for $DIRENV_BIN"
exit 1
