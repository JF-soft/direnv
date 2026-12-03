"""Fish adapter."""

from .base import (
    BACKSLASH,
    CR,
    LF,
    SINGLE_QUOTE,
    Shell,
    TAB,
    TILDE,
    US,
)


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


