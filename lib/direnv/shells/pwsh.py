"""PowerShell 7.2+ adapter."""

from .base import Shell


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


