#!/bin/sh
# POSIX standard library for direnv.
#
# This file is owned by the clone. It is a separate implementation from the
# verbatim upstream stdlib.sh; both satisfy the same compatibility contract
# for the supported subset. Bash-only helpers are deliberately undefined.

direnv=${DIRENV_EXE_PATH:-$(command -v direnv)}
direnv_config_dir=${DIRENV_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/direnv}

# Ignored by the diff, like the upstream stdlib does.
export DIRENV_IN_ENVRC=1

direnv_layout_dir() {
  echo "${direnv_layout_dir:-$PWD/.direnv}"
}

log_status() {
  "$direnv" log -status "$*"
}

log_error() {
  "$direnv" log -error "$*"
}

has() {
  type "$1" >/dev/null 2>&1
}

direnv_version() {
  "$direnv" version "$@"
}

# Absolute path without arrays, arithmetic loops or Bash pattern expansion.
__direnv_absolute() {
  case $1 in
    /*) printf '%s\n' "$1" ;;
    *)
      (
        cd "${2:-$PWD}" || exit 1
        printf '%s/%s\n' "$(pwd)" "$1"
      )
      ;;
  esac
}

watch_file() {
  __direnv_watch_out=$("$direnv" watch posix "$@") || return $?
  eval "$__direnv_watch_out"
}

watch_dir() {
  __direnv_watch_out=$("$direnv" watch-dir posix "$1") || return $?
  eval "$__direnv_watch_out"
}

find_up() {
  (
    while :; do
      if [ -f "$1" ]; then
        printf '%s\n' "$PWD/$1"
        return 0
      fi
      case $PWD in
        / | //) return 1 ;;
      esac
      cd .. || return 1
    done
  )
}

source_env() {
  __direnv_rcpath=$1
  case $__direnv_rcpath in
    '~'/*) __direnv_rcpath=$HOME/${__direnv_rcpath#~/} ;;
  esac
  if has cygpath; then
    __direnv_rcpath=$(cygpath -u "$__direnv_rcpath")
  fi
  if [ -d "$__direnv_rcpath" ]; then
    __direnv_rcpath=$__direnv_rcpath/.envrc
  fi
  if [ ! -e "$__direnv_rcpath" ]; then
    log_status "referenced $__direnv_rcpath does not exist"
    return 1
  fi
  __direnv_rcpath_dir=$(dirname "$__direnv_rcpath")
  __direnv_rcpath_base=$(basename "$__direnv_rcpath")
  watch_file "$__direnv_rcpath" || return $?
  __direnv_oldpwd=$(pwd) || return 1
  cd "$__direnv_rcpath_dir" || return 1
  if [ -f "./$__direnv_rcpath_base" ]; then
    log_status "loading $__direnv_rcpath"
    . "./$__direnv_rcpath_base"
    __direnv_status=$?
  else
    log_status "referenced $__direnv_rcpath does not exist"
    __direnv_status=1
  fi
  cd "$__direnv_oldpwd" || return 1
  return "$__direnv_status"
}

source_env_if_exists() {
  watch_file "$1" || return $?
  if [ -f "$1" ]; then
    source_env "$1"
  fi
}

_source_up() {
  __direnv_file=${1:-.envrc}
  __direnv_ok=${2}
  __direnv_envrc=$(cd .. && (find_up "$__direnv_file" || true))
  if [ -n "$__direnv_envrc" ]; then
    source_env "$__direnv_envrc"
  elif "$__direnv_ok"; then
    return 0
  else
    log_error "No ancestor $__direnv_file found"
    return 1
  fi
}

source_up() {
  _source_up "${1:-}" false
}

source_up_if_exists() {
  _source_up "${1:-}" true
}

dotenv() {
  __direnv_path=${1:-}
  if [ -z "$__direnv_path" ]; then
    __direnv_path=$PWD/.env
  elif [ -d "$__direnv_path" ]; then
    __direnv_path=$__direnv_path/.env
  fi
  if [ ! -p "$__direnv_path" ]; then
    watch_file "$__direnv_path" || return $?
  fi
  if [ ! -f "$__direnv_path" ] && [ ! -p "$__direnv_path" ]; then
    log_error ".env at $__direnv_path not found"
    return 1
  fi
  __direnv_out=$("$direnv" dotenv posix "$@") || return $?
  eval "$__direnv_out"
}

dotenv_if_exists() {
  __direnv_path=${1:-}
  if [ -z "$__direnv_path" ]; then
    __direnv_path=$PWD/.env
  elif [ -d "$__direnv_path" ]; then
    __direnv_path=$__direnv_path/.env
  fi
  if [ ! -p "$__direnv_path" ]; then
    watch_file "$__direnv_path" || return $?
  fi
  if [ ! -f "$__direnv_path" ] && [ ! -p "$__direnv_path" ]; then
    return 0
  fi
  __direnv_out=$("$direnv" dotenv posix "$@") || return $?
  eval "$__direnv_out"
}

PATH_add() {
  path_add PATH "$@"
}

path_add() {
  __direnv_var=$1
  shift
  __direnv_old=$(eval "printf '%s' \"\${$__direnv_var-}\"")
  __direnv_new=
  for __direnv_item do
    __direnv_abs=$(__direnv_absolute "$__direnv_item") || return 1
    if [ -n "$__direnv_new" ]; then
      __direnv_new=$__direnv_new:$__direnv_abs
    else
      __direnv_new=$__direnv_abs
    fi
  done
  if [ -n "$__direnv_old" ]; then
    __direnv_new=$__direnv_new:$__direnv_old
  fi
  export "$__direnv_var=$__direnv_new"
}

MANPATH_add() {
  __direnv_old=${MANPATH:-$(man -w)}
  __direnv_dir=$(__direnv_absolute "$1") || return 1
  export "MANPATH=$__direnv_dir:$__direnv_old"
}

semver_search() {
  __direnv_dir=${1:-}
  __direnv_prefix=${2:-}
  __direnv_partial=${3:-}
  find "$__direnv_dir" -maxdepth 1 -mindepth 1 -type d \
    -name "${__direnv_prefix}${__direnv_partial}*" |
    while IFS= read -r __direnv_line; do
      __direnv_cut=${__direnv_dir%/}/$__direnv_prefix
      printf '%s\n' "${__direnv_line#"$__direnv_cut"}"
    done |
    sort -t . -k 1,1rn -k 2,2rn -k 3,3rn |
    head -1
}

layout() {
  __direnv_func="layout_$1"
  shift
  "$__direnv_func" "$@" || return $?
  __direnv_layout_dir=$(direnv_layout_dir)
  if [ -d "$__direnv_layout_dir" ] && [ ! -f "$__direnv_layout_dir/CACHEDIR.TAG" ]; then
    printf '%s\n' \
      'Signature: 8a477f597d28d172789f06886806bc55' \
      '# This file is a cache directory tag created by direnv.' \
      '# For information about cache directory tags, see:' \
      '#	http://www.brynosaurus.com/cachedir/' >"$__direnv_layout_dir/CACHEDIR.TAG"
  fi
}

__main__() {
  # Reserve stdout for the environment dump and move diagnostics to stderr.
  exec 3>&1
  exec 1>&2

  __direnv_dump_at_exit() {
    __direnv_ret=$?
    "$direnv" dump json "" >&3
    trap - 0
    exit "$__direnv_ret"
  }
  trap __direnv_dump_at_exit 0

  # Without nullglob an unmatched pattern survives as a literal string.
  for __direnv_lib in "$direnv_config_dir/lib/"*.sh; do
    [ -f "$__direnv_lib" ] || continue
    . "$__direnv_lib" >&2
  done
  if [ -f "$direnv_config_dir/direnvrc" ]; then
    . "$direnv_config_dir/direnvrc" >&2
  elif [ -f "$HOME/.direnvrc" ]; then
    . "$HOME/.direnvrc" >&2
  fi

  . "$1"
}
