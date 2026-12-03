"""Common shell adapter contract and shared escape constants."""

from __future__ import annotations

from ..core.errors import DirenvError


# Character codes used by the shell escape helpers.
ACK = 6
TAB = 9
LF = 10
CR = 13
US = 31
SPACE = 32
AMPERSTAND = 38
SINGLE_QUOTE = 39
PLUS = 43
NINE = 57
QUESTION = 63
UPPERCASE_Z = 90
OPEN_BRACKET = 91
BACKSLASH = 92
UNDERSCORE = 95
CLOSE_BRACKET = 93
BACKTICK = 96
LOWERCASE_Z = 122
TILDE = 126
DEL = 127


class Shell:
    name = "shell"
    hook_only = False

    def hook(self) -> str:
        raise DirenvError("this feature is not supported")

    def export(self, export: dict[str, str | None]) -> str:
        raise NotImplementedError

    def dump(self, env: dict[str, str]) -> str:
        raise NotImplementedError


class BashShell(Shell):
    name = "bash"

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


class JsonShell(Shell):
    name = "json"

    def export(self, export: dict[str, str | None]) -> str:
        import json

        return json.dumps(export, indent=2, sort_keys=True)

    def dump(self, env: dict[str, str]) -> str:
        import json

        return json.dumps(env, indent=2, sort_keys=True)


class GzEnvShell(Shell):
    name = "gzenv"

    def export(self, export: dict[str, str | None]) -> str:
        return gzenv_marshal(export)

    def dump(self, env: dict[str, str]) -> str:
        return gzenv_marshal(env)


class ElvishShell(Shell):
    name = "elvish"

    def hook(self) -> str:
        return """## hook for direnv
set @edit:before-readline = $@edit:before-readline {
\ttry {
\t\tvar m = [("{{.SelfPath}}" export elvish | from-json)]
\t\tif (> (count $m) 0) {
\t\t\tset m = (all $m)
\t\t\tkeys $m | each { |k|
\t\t\t\tif $m[$k] {
\t\t\t\t\tset-env $k $m[$k]
\t\t\t\t} else {
\t\t\t\t\tunset-env $k
\t\t\t\t}
\t\t\t}
\t\t}
\t} catch e {
\t\techo $e
\t}
}
"""

    def export(self, export: dict[str, str | None]) -> str:
        import json

        return json.dumps(export, separators=(",", ":")) + "\n"

    def dump(self, env: dict[str, str]) -> str:
        import json

        return json.dumps(env, separators=(",", ":")) + "\n"


class FishShell(Shell):
    name = "fish"

    def hook(self) -> str:
        return """
    function __direnv_export_eval --on-event fish_prompt;
        "{{.SelfPath}}" export fish | source;
        __direnv_update_fish_complete_path;

        if test "$direnv_fish_mode" != "disable_arrow";
            function __direnv_cd_hook --on-variable PWD;
                if test "$direnv_fish_mode" = "eval_after_arrow";
                    set -g __direnv_export_again 0;
                else;
                    "{{.SelfPath}}" export fish | source;
                    __direnv_update_fish_complete_path;
                end;
            end;
        end;
    end;

    function __direnv_export_eval_2 --on-event fish_preexec;
        if set -q __direnv_export_again;
            set -e __direnv_export_again;
            "{{.SelfPath}}" export fish | source;
            __direnv_update_fish_complete_path;
            echo;
        end;

        functions --erase __direnv_cd_hook;
    end;

    function __direnv_update_fish_complete_path;
        set -l desired;
        for p in $fish_complete_path;
            contains -- $p $__direnv_fish_complete_paths;
            or set -a desired $p;
        end;

        set -l added;
        for dir in (string split ':' -- $XDG_DATA_DIRS);
            test -n "$dir"; or continue;
            # same normalisation as fish's share/config.fish, so contains matches its own entries
            set -l completions_dir (string replace -r '([^/])/$' '$1' -- $dir)/fish/vendor_completions.d;
            if test -d "$completions_dir"; and not contains -- $completions_dir $desired;
                set -a desired $completions_dir;
                set -a added $completions_dir;
            end;
        end;
        set -g __direnv_fish_complete_paths $added;

        # every assignment makes fish unload autoloaded completions (complete_invalidate_path)
        if test (count $desired) -ne (count $fish_complete_path); or test "$desired" != "$fish_complete_path";
            set -g fish_complete_path $desired;
        end;
    end;
"""

    @staticmethod
    def escape(value: str) -> str:
        raw = value.encode("utf-8", "surrogateescape")
        out = ["'"]
        for char in raw:
            if char == TAB:
                out.append("'\\t'")
            elif char == LF:
                out.append("'\\n'")
            elif char == CR:
                out.append("'\\r'")
            elif char <= US:
                out.append("'\\X%02x'" % char)
            elif char in (SINGLE_QUOTE, BACKSLASH):
                out.append("\\" + chr(char))
            elif char <= TILDE:
                out.append(chr(char))
            else:
                out.append("'\\X%02x'" % char)
        out.append("'")
        return "".join(out)

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            if value is None:
                out.append(f"set -e -g {self.escape(key)};")
            elif key == "PATH":
                paths = " ".join(self.escape(part) for part in value.split(":"))
                out.append(f"set -x -g PATH {paths};")
            else:
                out.append(f"set -x -g {self.escape(key)} {self.escape(value)};")
        return "".join(out)

    def dump(self, env: dict[str, str]) -> str:
        return self.export({k: v for k, v in env.items()})


class TcshShell(Shell):
    name = "tcsh"

    @staticmethod
    def escape(value: str) -> str:
        if value == "":
            return "''"
        out = []
        for char in value.encode("utf-8", "surrogateescape"):
            if char == TAB:
                out.append("\\t")
            elif char == LF:
                out.append("\\n")
            elif char == CR:
                out.append("\\r")
            elif char == SPACE:
                out.append("\\ ")
            elif char <= US:
                out.append("\\x%02x" % char)
            elif char <= AMPERSTAND:
                out.append('"' + chr(char) + '"')
            elif char == SINGLE_QUOTE:
                out.append("\\'")
            elif char <= PLUS:
                out.append('"' + chr(char) + '"')
            elif char <= NINE:
                out.append(chr(char))
            elif char <= QUESTION:
                out.append('"' + chr(char) + '"')
            elif char <= UPPERCASE_Z:
                out.append(chr(char))
            elif char == OPEN_BRACKET:
                out.append('"' + chr(char) + '"')
            elif char == BACKSLASH:
                out.append("\\\\")
            elif char == UNDERSCORE:
                out.append(chr(char))
            elif char <= LOWERCASE_Z:
                out.append(chr(char))
            elif char <= CLOSE_BRACKET:
                out.append('"' + chr(char) + '"')
            elif char <= BACKTICK:
                out.append('"' + chr(char) + '"')
            elif char <= TILDE:
                out.append('"' + chr(char) + '"')
            elif char == DEL:
                out.append("\\x%02x" % char)
            else:
                out.append("\\x%02x" % char)
        return "".join(out)

    def hook(self) -> str:
        return "alias precmd 'eval `{{.SelfPath}} export tcsh`'"

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            if value is None:
                out.append(f"unsetenv {self.escape(key)} ;")
            elif key == "PATH":
                paths = " ".join(self.escape(part) for part in value.split(":"))
                out.append(f"set path = ( {paths} );")
            else:
                out.append(f"setenv {self.escape(key)} {self.escape(value)} ;")
        return "".join(out)

    def dump(self, env: dict[str, str]) -> str:
        return self.export({k: v for k, v in env.items()})


class PwshShell(Shell):
    """PowerShell 7.2+ support (upstream internal/cmd/shell_pwsh.go).

    Values are PowerShell verbatim strings, so only a single quote needs
    doubling. Keys are wrapped in ``${env:...}``; the characters PowerShell
    does not allow in such names (``* ? : = [ ]``) become ``\\xHH``, and the
    braces are backtick-escaped. Unsets use ``Remove-Item -LiteralPath`` so
    the key is never interpreted as a wildcard.
    """

    name = "pwsh"

    @staticmethod
    def _escape_verbatim(value: str) -> str:
        return value.replace("'", "''")

    @staticmethod
    def _escape_env_key(key: str) -> str:
        if not key:
            return "__DiReNv_UnReAcHaBlE__"
        out = []
        for char in key:
            if char in "*:=?[]":
                out.append(f"\\x{ord(char):02x}")
            elif char == "{":
                out.append("`{")
            elif char == "}":
                out.append("`}")
            else:
                out.append(char)
        return "".join(out)

    @staticmethod
    def _escape_verbatim_env_key(key: str) -> str:
        if not key:
            return "__DiReNv_UnReAcHaBlE__"
        return key.replace("'", "''")

    def hook(self) -> str:
        return """using namespace System;
using namespace System.Management.Automation;

if ($PSVersionTable.PSVersion.Major -lt 7 -or ($PSVersionTable.PSVersion.Major -eq 7 -and $PSVersionTable.PSVersion.Minor -lt 2)) {
    throw "direnv: PowerShell version $($PSVersionTable.PSVersion) does not meet the minimum required version 7.2!"
}

$hook = [EventHandler[LocationChangedEventArgs]] {
  param([object] $source, [LocationChangedEventArgs] $eventArgs)
  end {
    $export = (& '{{.PwshSelfPath}}' export pwsh) -join [Environment]::NewLine;
    if ($export) {
      Invoke-Expression -Command $export;
    }
  }
};
$currentAction = $ExecutionContext.SessionState.InvokeCommand.LocationChangedAction;
if ($currentAction) {
  $ExecutionContext.SessionState.InvokeCommand.LocationChangedAction = [Delegate]::Combine($currentAction, $hook);
}
else {
  $ExecutionContext.SessionState.InvokeCommand.LocationChangedAction = $hook;
};
"""

    def export(self, export: dict[str, str | None]) -> str:
        unsets = []
        exports = []
        for key, value in export.items():
            if not key:
                continue
            if value is None:
                unsets.append(self._unset(key))
            else:
                exports.append(self._export(key, value))
        return "".join(unsets) + "".join(exports)

    def dump(self, env: dict[str, str]) -> str:
        return "".join(self._export(key, value) for key, value in env.items())

    def _export(self, key: str, value: str) -> str:
        key = self._escape_env_key(key)
        value = self._escape_verbatim(value)
        return f"${{env:{key}}}='{value}';"

    def _unset(self, key: str) -> str:
        key = self._escape_verbatim_env_key(key)
        return f"Remove-Item -LiteralPath 'env:/{key}';"


class GhaShell(Shell):
    """GitHub Actions ``$GITHUB_ENV`` support (upstream shell_gha.go).

    Each value is written as a heredoc-style ``KEY<<DELIMITER`` block with a
    random delimiter, so multi-line values reach the Actions runner intact.
    Removals are a no-op: the runner overwrites the environment file.
    """

    name = "gha"

    @staticmethod
    def _valid_key(key: str) -> bool:
        """Go's ``^[A-Za-z_][A-Za-z0-9_]*$`` without importing ``re``."""
        if not key:
            return False
        first = key[0]
        if first != "_" and not ("A" <= first <= "Z") and not ("a" <= first <= "z"):
            return False
        for char in key[1:]:
            if (
                char != "_"
                and not ("0" <= char <= "9")
                and not ("A" <= char <= "Z")
                and not ("a" <= char <= "z")
            ):
                return False
        return True

    def hook(self) -> str:
        raise DirenvError("Hook not implemented for GitHub Actions shell")

    @staticmethod
    def _generate_delimiter() -> str:
        return "ghadelimiter_" + os.urandom(16).hex()

    def _export(self, key: str, value: str) -> str:
        delimiter = self._generate_delimiter()
        if delimiter in key or delimiter in value:
            sys.stderr.write(
                f"direnv: Delimiter collision detected for key {key}, "
                "regenerating delimiter\n"
            )
            delimiter = self._generate_delimiter()
            if delimiter in key or delimiter in value:
                raise DirenvError(
                    f"delimiter collision after regeneration for key {key}"
                )
        return f"{key}<<{delimiter}\n{value}\n{delimiter}\n"

    def _check_key(self, key: str) -> bool:
        if self._valid_key(key):
            return True
        sys.stderr.write(f"direnv: Skipping invalid environment variable key: {key}\n")
        return False

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            if not self._check_key(key):
                continue
            if value is None:
                continue
            out.append(self._export(key, value))
        return "".join(out)

    def dump(self, env: dict[str, str]) -> str:
        out = []
        for key, value in env.items():
            if not self._check_key(key):
                continue
            out.append(self._export(key, value))
        return "".join(out)


class VimShell(Shell):
    """Vim support for the direnv.vim plugin (upstream shell_vim.go).

    The output is Vim script: ``call setenv('KEY', 'value')`` per variable and
    ``v:null`` for removals. There is no hook; use the plugin instead.
    """

    name = "vim"

    def hook(self) -> str:
        raise DirenvError(
            "this feature is not supported. Install the direnv.vim plugin instead"
        )

    @staticmethod
    def _escape(value: str) -> str:
        return "'" + value.replace("\n", "\\n").replace("'", "''") + "'"

    def _export(self, key: str, value: str) -> str:
        return f"call setenv({self._escape(key)},{self._escape(value)})\n"

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            if value is None:
                out.append(f"call setenv({self._escape(key)},v:null)\n")
            else:
                out.append(self._export(key, value))
        return "".join(out)

    def dump(self, env: dict[str, str]) -> str:
        return "".join(self._export(key, value) for key, value in env.items())


class MurexShell(Shell):
    """Murex shell support (upstream shell_murex.go).

    Both `export` and `dump` emit a single JSON document; the hook (installed
    with `direnv hook murex`) parses it with `formap` and applies it with
    `export`. The output matches Go's encoding/json, which upstream uses:
    compact, sorted keys, literal UTF-8, HTML-escaped ``<``, ``>`` and ``&``,
    plus a trailing newline.
    """

    name = "murex"

    def hook(self) -> str:
        return """event: onPrompt direnv_hook=before {
	"{{.SelfPath}}" export murex -> set exports
	if { $exports != "" } {
		$exports -> :json: formap key value {
			if { is-null value } then {
				!export "$key"
			} else {
				$value -> export "$key"
			}
		}
	}
}"""

    @staticmethod
    def _json_document(items: dict[str, str | None]) -> str:
        import json

        body = json.dumps(
            dict(sorted(items.items())),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        for char, escape in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026")):
            body = body.replace(char, escape)
        return body + "\n"

    def export(self, export: dict[str, str | None]) -> str:
        return self._json_document(export)

    def dump(self, env: dict[str, str]) -> str:
        return self._json_document(env)


class SystemdShell(Shell):
    """systemd EnvironmentFile support (upstream shell_systemd.go).

    Not a shell: the output is a systemd ``EnvironmentFile`` and there is no
    hook. Removals are skipped because the format cannot unset variables.
    Values keep upstream's sanitizer: if the value contains a newline, a
    backslash or a quote it is re-quoted, stripping any quoting already
    present in the value itself.
    """

    name = "systemd"

    def hook(self) -> str:
        raise DirenvError("this feature is not supported")

    @staticmethod
    def _cut_encapsulated(value: str, quote: str) -> tuple[str, bool]:
        if value.startswith(quote):
            inner = value[len(quote):]
            if inner.endswith(quote):
                return inner[:-len(quote)], True
        return value, False

    @classmethod
    def _sanitize(cls, value: str) -> str:
        if not any(char in value for char in "\n\\\"'"):
            return value
        inner, encapsulated = cls._cut_encapsulated(value, "'")
        if encapsulated:
            return "'" + inner.replace("'", "\\'") + "'"
        inner, _ = cls._cut_encapsulated(value, '"')
        return '"' + inner.replace('"', '\\"') + '"'

    def _export(self, key: str, value: str) -> str:
        return f"{key}={self._sanitize(value)}\n"

    def export(self, export: dict[str, str | None]) -> str:
        return "".join(
            self._export(key, value)
            for key, value in export.items()
            if value is not None
        )

    def dump(self, env: dict[str, str]) -> str:
        return "".join(self._export(key, value) for key, value in env.items())


class XonshShell(Shell):
    """xonsh support: the hook applies `export json` through XSH.env."""

    name = "xonsh"
    hook_only = True

    def hook(self) -> str:
        return '''# direnv xonsh hook (generated by `direnv hook xonsh`)
import json
import subprocess

from xonsh.events import events

_DIRENV_EXE = {{.PySelfPath}}


def _direnv_update():
    from xonsh.built_ins import XSH

    r = subprocess.run(
        [_DIRENV_EXE, "export", "json"],
        capture_output=True,
        text=True,
        env=XSH.env.detype(),
    )
    if r.stderr.strip():
        print(r.stderr, end="")
    if r.returncode == 0 and r.stdout.strip():
        for key, value in json.loads(r.stdout).items():
            if value is None:
                XSH.env.pop(key, None)
            else:
                XSH.env[key] = value


@events.on_chdir
def _direnv_on_chdir(olddir, newdir, **kw):
    _direnv_update()


_direnv_update()
'''

    def export(self, export: dict[str, str | None]) -> str:
        raise DirenvError(
            "the xonsh target does not have an export format; use 'export json'"
        )

    def dump(self, env: dict[str, str]) -> str:
        raise DirenvError(
            "the xonsh target does not have a dump format; use 'dump json'"
        )


