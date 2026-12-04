"""Bash and Zsh adapters."""

from __future__ import annotations

from ..runtime.bash import bash_escape
from .base import Shell


class BashShell(Shell):
    name = "bash"

    @staticmethod
    def quote(value: str) -> str:
        return bash_escape(value)

    def hook(self) -> str:
        return """_direnv_hook() {
  local previous_exit_status=$?;
  local previous_sigint_trap="$(trap -p SIGINT)";
  vars="$({{.BashSelfPath}} export bash)";
  trap -- '' SIGINT;
  eval "$vars";
  eval "${previous_sigint_trap:-trap - SIGINT}";
  return $previous_exit_status;
};
if [[ ${BLE_VERSION-} ]] && (( _ble_version >= 400 )); then
  blehook PRECMD!="_direnv_hook"
elif [[ ";${PROMPT_COMMAND[*]:-};" != *";_direnv_hook;"* ]]; then
  if [[ "$(declare -p PROMPT_COMMAND 2>&1)" == "declare -a"* ]]; then
    PROMPT_COMMAND=(_direnv_hook "${PROMPT_COMMAND[@]}")
  else
    PROMPT_COMMAND="_direnv_hook${PROMPT_COMMAND:+;$PROMPT_COMMAND}"
  fi
fi
"""

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            if value is None:
                out.append(f"unset {bash_escape(key)};")
            else:
                out.append(f"export {bash_escape(key)}={bash_escape(value)};")
        return "".join(out)

    def dump(self, env: dict[str, str]) -> str:
        return "".join(f"export {bash_escape(k)}={bash_escape(v)};" for k, v in env.items())


class ZshShell(BashShell):
    name = "zsh"

    def hook(self) -> str:
        return """_direnv_hook() {
  setopt localoptions localtraps
  if [[ ! -o interactive || $ZSH_SUBSHELL -ne 0 ]]; then
    return
  fi
  local vars="$({{.BashSelfPath}} export zsh)"
  trap -- '' SIGINT
  eval "$vars"
  trap - SIGINT
}
typeset -ag precmd_functions
if (( ! ${precmd_functions[(I)_direnv_hook]} )); then
  precmd_functions=(_direnv_hook $precmd_functions)
fi
typeset -ag chpwd_functions
if (( ! ${chpwd_functions[(I)_direnv_hook]} )); then
  chpwd_functions=(_direnv_hook $chpwd_functions)
fi
"""
