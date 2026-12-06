#!/usr/bin/env bash
# Loaded after the verbatim upstream stdlib.sh by the Bash runtime.
# Replaces watch_file, watch_dir and __main__ so neither watch registration
# nor the environment dump starts a Python process.

watch_file() {
  [ -n "${DIRENV_WATCH_FILE:-}" ] || return 1
  local path
  for path in "$@"; do
    printf '%s\000' "$path" >>"$DIRENV_WATCH_FILE" || return 1
  done
}

watch_dir() {
  [ -n "${DIRENV_WATCH_FILE:-}" ] || return 1
  local path
  for path in "$@"; do
    printf 'D:%s\000' "$path" >>"$DIRENV_WATCH_FILE" || return 1
  done
}

__main__() {
  exec 1>&2

  __direnv_dump_at_exit() {
    __direnv_ret=$?
    for __direnv_name in $(compgen -e); do
      printf '%s=%s\000' \
        "$__direnv_name" "${!__direnv_name}"
    done >"$DIRENV_DUMP_FILE"
    trap - EXIT
    exit "$__direnv_ret"
  }
  trap __direnv_dump_at_exit EXIT

  for __direnv_lib in "$direnv_config_dir/lib/"*.sh; do
    [[ -f $__direnv_lib ]] || continue
    source "$__direnv_lib"
  done
  if [[ -f $direnv_config_dir/direnvrc ]]; then
    source "$direnv_config_dir/direnvrc" >&2
  elif [[ -f $HOME/.direnvrc ]]; then
    source "$HOME/.direnvrc" >&2
  fi

  "$@"
}
