#!/usr/bin/env bash
# PROTOTYPE ONLY (branch proto-watch-protocol).
# Loaded after the verbatim upstream stdlib.sh by the Bash runtime.
# Replaces watch_file/watch_dir so they append paths to a file provided by
# the core instead of starting a Python process per call.

watch_file() {
  [ -n "${DIRENV_PROTO_WATCH_FILE:-}" ] || return 1
  local path
  for path in "$@"; do
    printf '%s\000' "$path" >>"$DIRENV_PROTO_WATCH_FILE" || return 1
  done
}

