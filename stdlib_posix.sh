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

# Append paths to a core-provided file instead of spawning a Python process.
__direnv_watch_append() {
  [ -n "${DIRENV_WATCH_FILE:-}" ] || return 1
  for __direnv_watch_path do
    printf '%s\000' "$__direnv_watch_path" >>"$DIRENV_WATCH_FILE" || return 1
  done
}

# A 'D:' marker asks the core to expand the directory recursively.
__direnv_watch_dir_append() {
  [ -n "${DIRENV_WATCH_FILE:-}" ] || return 1
  for __direnv_watch_path do
    printf 'D:%s\000' "$__direnv_watch_path" >>"$DIRENV_WATCH_FILE" || return 1
  done
}

watch_file() {
  __direnv_watch_append "$@"
}

watch_dir() {
  __direnv_watch_dir_append "$@"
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
  else
    log_status "referenced $__direnv_rcpath does not exist"
  fi
  # Like upstream, the final directory change decides the status.
  cd "$__direnv_oldpwd" || return 1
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

env_vars_required() {
  __direnv_ret=0
  __direnv_environment=$(env)
  for __direnv_var do
    case $__direnv_environment in
      *"$__direnv_var="*) ;;
      *)
        log_error "env var $__direnv_var is required but missing/empty"
        __direnv_ret=1
        continue
        ;;
    esac
    eval "__direnv_value=\${$__direnv_var-}"
    if [ -z "$__direnv_value" ]; then
      log_error "env var $__direnv_var is required but missing/empty"
      __direnv_ret=1
    fi
  done
  return "$__direnv_ret"
}

require_allowed() {
  watch_file "$@" || return $?
  __direnv_out=$("$direnv" check-required posix "$PWD/.envrc" "$@") || return $?
  eval "$__direnv_out"
}

PATH_rm() {
  path_rm PATH "$@"
}

path_rm() {
  __direnv_var=$1
  shift
  __direnv_rest=$(eval "printf '%s' \"\${$__direnv_var-}\"")
  __direnv_result=
  while [ -n "$__direnv_rest" ]; do
    __direnv_entry=${__direnv_rest%%:*}
    if [ "$__direnv_rest" = "$__direnv_entry" ]; then
      __direnv_rest=
    else
      __direnv_rest=${__direnv_rest#*:}
    fi
    __direnv_discard=false
    for __direnv_pattern do
      case $__direnv_entry in
        $__direnv_pattern) __direnv_discard=true; break ;;
      esac
    done
    if [ "$__direnv_discard" = false ]; then
      if [ -n "$__direnv_result" ]; then
        __direnv_result=$__direnv_result:$__direnv_entry
      else
        __direnv_result=$__direnv_entry
      fi
    fi
  done
  export "$__direnv_var=$__direnv_result"
}

# Usage: fetchurl <url> [<integrity-hash>]
#
# Fetches a URL and outputs a file with its content. If the <integrity-hash>
# is given it will also validate the content of the file before returning it.
fetchurl() {
  "$direnv" fetchurl "$@"
}

# Usage: source_url <url> <integrity-hash>
#
# Fetches a URL and evaluates its content. The fetched script must be
# POSIX-compatible. Translation of the upstream helper.
source_url() {
  __direnv_url=${1:-}
  __direnv_integrity_hash=${2:-}
  if [ -z "$__direnv_url" ]; then
    log_error "source_url: <url> argument missing"
    return 1
  fi
  if [ -z "$__direnv_integrity_hash" ]; then
    log_error "source_url: <integrity-hash> argument missing. Use \`direnv fetchurl $__direnv_url\` to find out the hash."
    return 1
  fi

  log_status "loading $__direnv_url ($__direnv_integrity_hash)"
  __direnv_path=$(fetchurl "$__direnv_url" "$__direnv_integrity_hash")
  . "$__direnv_path"
}

# Usage: direnv_load <command-generating-dump-output>
#   e.g: direnv_load opam-env exec -- "$direnv" dump
#
# Applies the environment generated by running <argv> as a command. The
# child writes a `direnv dump` file through DIRENV_DUMP_FILE_PATH; the dump
# is applied with the posix target. POSIX translation of the upstream flow.
direnv_load() {
  # Backup watches in case of `nix-shell --pure`
  __direnv_prev_watches=${DIRENV_WATCHES:-}

  # Prepare a temporary place for dumps and such.
  __direnv_temp_dir=$(mktemp -dt direnv.XXXXXX) || {
    log_error "Could not create temporary directory."
    return 1
  }
  __direnv_output_file=$__direnv_temp_dir/output
  __direnv_script_file=$__direnv_temp_dir/script
  __direnv_old_dump_path=${DIRENV_DUMP_FILE_PATH:-}
  __direnv_exit_code=

  # Chain the following commands explicitly so that we can capture the exit
  # code of the whole chain. Crucially this ensures that we don't return
  # early (via `set -e`, for example) and hence always remove the temporary
  # directory.
  touch "$__direnv_output_file" &&
    DIRENV_DUMP_FILE_PATH="$__direnv_output_file" "$@" &&
    {
      test -s "$__direnv_output_file" || {
        log_error "Environment not dumped; did you invoke 'direnv dump'?"
        false
      }
    } &&
    "$direnv" apply_dump "$__direnv_output_file" posix >"$__direnv_script_file" &&
    . "$__direnv_script_file" ||
    __direnv_exit_code=$?

  # Scrub temporary directory
  rm -rf "$__direnv_temp_dir"

  # Restore watches if the dump wiped them
  if [ -z "${DIRENV_WATCHES:-}" ]; then
    export DIRENV_WATCHES=$__direnv_prev_watches
  fi

  # Restore DIRENV_DUMP_FILE_PATH if needed
  if [ -n "$__direnv_old_dump_path" ]; then
    export DIRENV_DUMP_FILE_PATH=$__direnv_old_dump_path
  else
    unset DIRENV_DUMP_FILE_PATH
  fi

  # Exit accordingly
  return ${__direnv_exit_code:-0}
}

# Usage: direnv_apply_dump <file>
# Loads the output of `direnv dump` that was stored in a file. The posix
# target emits POSIX-safe statements, unlike the default Bash target.
direnv_apply_dump() {
  __direnv_out=$("$direnv" apply_dump "$1" posix)
  eval "$__direnv_out"
}

__main__() {
  # Diagnostics to stderr; the environment goes to a file via the export -p
  # builtin, so no Python process is needed at exit.
  exec 1>&2

  __direnv_dump_at_exit() {
    __direnv_ret=$?
    export -p >"$DIRENV_DUMP_FILE"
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

  "$@"
}
