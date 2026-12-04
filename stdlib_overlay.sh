#!/usr/bin/env bash
# PROTOTYPE ONLY (branch proto-watch-protocol).
# Loaded after the verbatim upstream stdlib.sh by the Bash runtime.
# Replaces watch_file and __main__ so neither watch registration nor the
# environment dump starts a Python process.

watch_file() {
  [ -n "${DIRENV_PROTO_WATCH_FILE:-}" ] || return 1
  local path
  for path in "$@"; do
    printf '%s\000' "$path" >>"$DIRENV_PROTO_WATCH_FILE" || return 1
  done
}

__main__() {
  exec 1>&2

  __direnv_proto_dump_at_exit() {
    __direnv_proto_ret=$?
    for __direnv_proto_name in $(compgen -e); do
      printf '%s=%s\000' \
        "$__direnv_proto_name" "${!__direnv_proto_name}"
    done >"$DIRENV_PROTO_DUMP_FILE"
    trap - EXIT
    exit "$__direnv_proto_ret"
  }
  trap __direnv_proto_dump_at_exit EXIT

  for __direnv_proto_lib in "$direnv_config_dir/lib/"*.sh; do
    [[ -f $__direnv_proto_lib ]] || continue
    source "$__direnv_proto_lib"
  done
  if [[ -f $direnv_config_dir/direnvrc ]]; then
    source "$direnv_config_dir/direnvrc" >&2
  elif [[ -f $HOME/.direnvrc ]]; then
    source "$HOME/.direnvrc" >&2
  fi

  "$@"
}
