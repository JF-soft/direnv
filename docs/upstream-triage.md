# Upstream bug triage (first pass)

Scope: snapshot 2026-12-02 against upstream direnv v2.38.2; bug candidates only (no features, docs, dependency bumps, Go internals, unsupported shells or third-party integrations). This is a source-level assessment of the vendored upstream issues/PRs and the clone code, not runtime reproduction: no `.envrc` was executed and no acceptance suite was run. "Accept" means worth porting after upstream merge or at the next version sync, not a license to patch `stdlib.sh` locally.

Line references to `lib/direnv/main.py` are historical: they point into the original single module before the `next` modularization. The symbols now live in `lib/direnv/core/`, `runtime/`, `shells/` and `commands/`.

## Already tracked

- **#16 — tcsh escaping**: upstream PR [#1672](https://github.com/direnv/direnv/pull/1672) is open and unmerged, last activity 2026-11-28; no maintainer review recorded (only a reproduction comment by the reporter). The port is held on `escaping-fixes` while `main` keeps upstream byte parity; see `PLANNING.md`.
- **#23 — vim** `\n`: upstream PR [#1673](https://github.com/direnv/direnv/pull/1673) is open and unmerged, last activity 2026-12-01; no maintainer review, only a verification comment noting that [#1676](https://github.com/direnv/direnv/issues/1676) was closed as its duplicate. The port is held on `escaping-fixes`, with the same release gate; see `PLANNING.md`.
- **#24 — systemd** `\'`: our report [#1677](https://github.com/direnv/direnv/issues/1677) and fix PR [#1678](https://github.com/direnv/direnv/pull/1678) are both open; PR last activity 2026-12-01, issue 2026-12-01, no maintainer review. The port is held on `escaping-fixes`, with the same release gate; see `PLANNING.md`.

## Accept candidates

| Issue/PR | Area | Upstream status | Clone surface | Why it qualifies | Source |
| --- | --- | --- | --- | --- | --- |
| [#1606](https://github.com/direnv/direnv/issues/1606) / [#1675](https://github.com/direnv/direnv/pull/1675) | Watch registration survives a failed load | Open, unmerged; last activity 2026-11-30; no maintainer review | `Config.env_from_rc` (`lib/direnv/main.py:785`), `RC.load` (`:872`) | A failing `.envrc` can call `watch_file` before exiting, but the clone discards the dumped watch list on failure (`:930-940`), so fixing the file never triggers a reload. Source-level assessment only. | [#1675](https://github.com/direnv/direnv/pull/1675) diff to `internal/cmd/rc.go`; `lib/direnv/main.py:881`, `:937` |
| [#1657](https://github.com/direnv/direnv/issues/1657) / [#1658](https://github.com/direnv/direnv/pull/1658) | pwsh `$LASTEXITCODE` preserved by hook | Open, unmerged; last activity 2026-10-22; no maintainer review | `PwshShell.hook` (`lib/direnv/main.py:1304-1328`) | The generated `LocationChangedAction` calls `export pwsh` without saving/restoring the previous exit code, so a `cd` loses the status of the preceding native command. Source-level assessment only; pwsh 7.2+ is supported here. | [#1658](https://github.com/direnv/direnv/pull/1658); `lib/direnv/main.py:1312-1319` |
| [#1588](https://github.com/direnv/direnv/issues/1588) / [#1654](https://github.com/direnv/direnv/pull/1654) | `reload` exit status when not allowed | Open, unmerged; last activity 2026-11-12; only an author nudge, no maintainer decision | `cmd_reload` (`lib/direnv/main.py:2152-2158`) | It rejects only `DENIED`; a never-allowed or changed `.envrc` returns success, so scripts cannot detect the failed reload. Source-level assessment only. | [#1654](https://github.com/direnv/direnv/pull/1654); `lib/direnv/main.py:2156` |
| [#1551](https://github.com/direnv/direnv/issues/1551) / [#1651](https://github.com/direnv/direnv/pull/1651) | ANSI color on `TERM=dumb` | Open, unmerged; last activity 2026-10-17; no maintainer review | `log_error` (`lib/direnv/main.py:621-625`), `main` (`:2782-2786`) | `Config.log_color` already honors `TERM=dumb` (`:658`), but the top-level error printer always emits `ERROR_COLOR`, so the final error stays colored. Source-level assessment only. | [#1651](https://github.com/direnv/direnv/pull/1651); `lib/direnv/main.py:658`, `:2783` |
| [#1441](https://github.com/direnv/direnv/issues/1441) / [#1650](https://github.com/direnv/direnv/pull/1650) | Whitespace in unquoted dotenv values | Open, unmerged; last activity 2026-10-17; no maintainer review | `_LINE_PATTERN` (`lib/direnv/main.py:2452-2467`), `dotenv_parse` (`:2487`) | The unquoted branch is `[^\s\#\n]+`, so a JSON-like value is rejected as an invalid line. Reproduced with a pure `dotenv_parse` call (no `.envrc` executed): it raises `DirenvError invalid line`. | [#1650](https://github.com/direnv/direnv/pull/1650); `lib/direnv/main.py:2467` |
| [#1668](https://github.com/direnv/direnv/pull/1668) | Blank lines in quoted multiline dotenv values | Open, unmerged; last activity 2026-11-16; no maintainer review | `dotenv_parse` (`lib/direnv/main.py:2492`) | Splitting on `[\r\n]+` collapses blank lines; reproduced with a pure call: `SINGLE='first\n\nsecond'` parses as `first\nsecond`. | [#1668](https://github.com/direnv/direnv/pull/1668); `lib/direnv/main.py:2492` |
| [#1487](https://github.com/direnv/direnv/issues/1487) / [#1646](https://github.com/direnv/direnv/pull/1646) | Closing quote with trailing text in dotenv | Open, unmerged; last activity 2026-10-29; no maintainer decision | `dotenv_parse` (`lib/direnv/main.py:2497-2505`) | Close detection is `line.rstrip().endswith(quote_char)`, so a trailing comment makes the whole file fail; reproduced with a pure call: `unclosed quoted value in .env file`. | [#1646](https://github.com/direnv/direnv/pull/1646); `lib/direnv/main.py:2500` |
| [#1663](https://github.com/direnv/direnv/pull/1663) | `watch_dir` records symlink metadata inconsistently | Open, unmerged; last activity 2026-10-30; no maintainer review | `cmd_watch_dir` (`lib/direnv/main.py:1892-1923`), `FileTime.check` (`:507`), `get_latest_stat` (`:586-596`) | Registration uses `os.lstat`, checking follows the target and takes the newer mtime, so a newer or dangling target looks changed on every prompt. Source-level assessment only. | [#1663](https://github.com/direnv/direnv/pull/1663); `lib/direnv/main.py:1908` |
| [#1653](https://github.com/direnv/direnv/issues/1653) / [#1665](https://github.com/direnv/direnv/pull/1665) | CTRL+C during load leaves stale watches | Open, unmerged; last activity 2026-11-13; reviewer `ncfavier` requested a change then approved, no maintainer merge | `BashShell.hook` (`lib/direnv/main.py:982-991`) | The export runs before any SIGINT trap is installed in the hook; an interrupted load drops `eval "$vars"` and retries forever. A no-op trap around the export is the proposed fix. Source-level assessment only. | [#1665](https://github.com/direnv/direnv/pull/1665) and its review thread; `lib/direnv/main.py:985-988` |
| [#1306](https://github.com/direnv/direnv/pull/1306) | tcsh hook discards a pre-existing `precmd` | Open, unmerged since 2024-07-29; no maintainer review | `TcshShell.hook` (`lib/direnv/main.py:1247-1248`) | The hook emits a bare `alias precmd`, clobbering other tools' hooks (see [#1304](https://github.com/direnv/direnv/issues/1304)). Source-level assessment only. | [#1306](https://github.com/direnv/direnv/pull/1306); `lib/direnv/main.py:1248` |
| [#1666](https://github.com/direnv/direnv/pull/1666) | `semver_search` prefix matches longer versions | Open, unmerged; last activity 2026-11-10; no maintainer review | `stdlib.sh:771-780` (`semver_search`) | A plain `${prefix}${partial_version}*` find pattern selects `1.4.10` for `1.4.1` and `1.40.0` for `1`. **stdlib.sh must stay verbatim**: no local patch; this can only arrive when the tracked stdlib is replaced at version sync. Reproduced by reading the find pattern, not by running `.envrc`. | [#1666](https://github.com/direnv/direnv/pull/1666); `stdlib.sh:780` |
| [#1648](https://github.com/direnv/direnv/pull/1648) | `on_git_branch` with `strict_env` | Open, unmerged; last activity 2026-10-29; AI-assisted, no human review or maintainer decision | `stdlib.sh:1607-1629` (`on_git_branch`) | Omitted optional `$1`/`$2` are read as unbound parameters under `set -u` (issue [#1097](https://github.com/direnv/direnv/issues/1097)). **stdlib.sh must stay verbatim**: no local patch; only a version sync can bring it. Source-level assessment only. | [#1648](https://github.com/direnv/direnv/pull/1648); `stdlib.sh:1615`, `:1625` |

## Watch

| Issue/PR | Area | Upstream status | Clone surface | Why it qualifies | Source |
| --- | --- | --- | --- | --- | --- |
| [#1282](https://github.com/direnv/direnv/issues/1282) | `fetchurl` cache ignores the URL | Open since 2024-05-26, no comments, no fix PR or maintainer decision | `cmd_fetchurl` (`lib/direnv/main.py:2203-2264`) | A cache hit is decided by the integrity digest alone (`:2215-2220`), so changing the URL silently reuses old bytes; genuine but with no accepted upstream fix to port. Source-level assessment only. | [#1282](https://github.com/direnv/direnv/issues/1282); `lib/direnv/main.py:2217` |
| [#1313](https://github.com/direnv/direnv/pull/1313) | stdlib helpers with file descriptors | Open, unmerged since 2024-08-19; no maintainer review | `stdlib.sh:408-410`, `:243`, `:264` | `source_env_if_exists` still tests `-f` (`:410`), excluding process substitutions; the `dotenv` helpers were partially fixed upstream with `-f || -p`. **stdlib.sh must stay verbatim**: no local patch; source-level assessment only. | [#1313](https://github.com/direnv/direnv/pull/1313); `stdlib.sh:410` |
| [#1488](https://github.com/direnv/direnv/issues/1488) | pwsh unload corrupts environment variables | Open, last activity 2025-11-18; one corroborating comment, no fix or maintainer decision for this issue | `PwshShell._unset` (`lib/direnv/main.py:1350-1352`), `ignored_env` (`:417`) | Plausible Windows-only case-insensitive key/unset interaction, but not reproduced under Linux/MSYS2 Python; upstream's broader Windows rewrite [#1501](https://github.com/direnv/direnv/pull/1501) is still open. Not reproduced, source-level assessment only. | [#1488](https://github.com/direnv/direnv/issues/1488); `lib/direnv/main.py:1352` |
| [#1104](https://github.com/direnv/direnv/issues/1104) / [#1656](https://github.com/direnv/direnv/pull/1656) | `edit` ignores `$VISUAL` | PR open, unmerged; last activity 2026-10-22; PR itself states it is AI-generated and not human-reviewed; no maintainer decision | `cmd_edit` (`lib/direnv/main.py:2364-2367`) | `$EDITOR` is the only variable read, so a `$VISUAL`-only setup falls back to a built-in editor; behavior is clear but the upstream fix is unreviewed, so wait for a decision. Source-level assessment only. | [#1656](https://github.com/direnv/direnv/pull/1656); `lib/direnv/main.py:2364` |

## Discard

| Issue/PR | Reason | Source |
| --- | --- | --- |
| [#1669](https://github.com/direnv/direnv/pull/1669) | Already handled here: `detect_shell` returns `None` and every shell-taking command raises "unknown target shell"; no nil-shell panic is possible in Python. | [#1669](https://github.com/direnv/direnv/pull/1669); `lib/direnv/main.py:1640`, `:1665`, `:2025` |
| [#1639](https://github.com/direnv/direnv/issues/1639) / [#1641](https://github.com/direnv/direnv/pull/1641) | Homebrew fish `vendor_conf.d` install-path problem; fix is in upstream `GNUmakefile`, no clone surface. | [#1641](https://github.com/direnv/direnv/pull/1641) |
| [#1647](https://github.com/direnv/direnv/pull/1647) | Security enhancement that makes `use_nix`/`use_flake` require `require_allowed`; a feature, and stdlib-only. | [#1647](https://github.com/direnv/direnv/pull/1647) |
| [#1595](https://github.com/direnv/direnv/pull/1595) | Go/native-Windows `cygpath` conversion and `xdg` home fallback; the clone runs under MSYS2 Python with POSIX paths. | [#1595](https://github.com/direnv/direnv/pull/1595) |
| [#1501](https://github.com/direnv/direnv/pull/1501) / [#1274](https://github.com/direnv/direnv/issues/1274) | Broad native-Windows/cmd.exe integration rewrite; maintainer redirected #1274 here and noted a separate master change (#1622). The clone has no cmd.exe target and already uses `Remove-Item -LiteralPath` for pwsh unsets. | [#1501](https://github.com/direnv/direnv/pull/1501), [#1274](https://github.com/direnv/direnv/issues/1274); `lib/direnv/main.py:1352` |
| [#1548](https://github.com/direnv/direnv/issues/1548) | No evidence at v2.38.2: the clone unloads when no RC is found, including after deletion. | [#1548](https://github.com/direnv/direnv/issues/1548); `lib/direnv/main.py:1675-1701` |
| [#1519](https://github.com/direnv/direnv/issues/1519) | Could not be reproduced by a third party on master or v2.35.0; no evidence. | [#1519](https://github.com/direnv/direnv/issues/1519) |
| [#1440](https://github.com/direnv/direnv/issues/1440) | No upstream response and no clone path linking `warn_timeout` to blocked-message suppression (`log_error` is ungated). | [#1440](https://github.com/direnv/direnv/issues/1440); `lib/direnv/main.py:621`, `:629` |
| [#1344](https://github.com/direnv/direnv/issues/1344) | Nix/NixOS packaging sets `DIRENV_CONFIG` to `/etc/direnv`; third-party configuration, not a clone defect. | [#1344](https://github.com/direnv/direnv/issues/1344) |
| [#1292](https://github.com/direnv/direnv/issues/1292) | Maintainer points to the proposed `source_up_secure` feature (PR #1556), not a bug fix. | [#1292](https://github.com/direnv/direnv/issues/1292) |
| [#1280](https://github.com/direnv/direnv/issues/1280) | Repro passes a filename to `show_dump`, which expects gzenv text; the clone has the same contract. | [#1280](https://github.com/direnv/direnv/issues/1280); `lib/direnv/main.py:2014-2020` |
| [#1249](https://github.com/direnv/direnv/issues/1249) | Maintainer asked for evidence; the reporter's own `direnvrc` was the likely cause, no confirmed defect. | [#1249](https://github.com/direnv/direnv/issues/1249) |
| [#1210](https://github.com/direnv/direnv/issues/1210) | Stale `.envrc` parse error from an older release; `.envrc` is executed by bash in the tracked version. | [#1210](https://github.com/direnv/direnv/issues/1210); `lib/direnv/main.py:897-910` |
| [#1173](https://github.com/direnv/direnv/issues/1173) | Already fixed in v2.38.2 (`BashEscape` on the RC path) and in the clone via `bash_escape(rc_path)`. | [#1173](https://github.com/direnv/direnv/issues/1173); `upstream/internal/cmd/rc.go:273`; `lib/direnv/main.py:899` |
| [#1135](https://github.com/direnv/direnv/issues/1135) | Maintainer explicitly declined: changing `nullglob` behavior would break back-compat. | [#1135](https://github.com/direnv/direnv/issues/1135) |

## Possible upstream bugs from the `next` review (2026-12-05)

An independent review of `docs/reviews/code-review-next-claude.md` flagged four
behaviours that look like bugs but are **identical in upstream v2.38.2**, verified
source by source against the read-only `upstream/` clone. The clone keeps them
for parity. All four were reported upstream:
[direnv/direnv#1688](https://github.com/direnv/direnv/issues/1688) (SRI),
[#1689](https://github.com/direnv/direnv/issues/1689) (timeout),
[#1690](https://github.com/direnv/direnv/issues/1690) (whitelist prefix) and
[#1691](https://github.com/direnv/direnv/issues/1691) (Watch granularity).
No local fix was applied for any of them.

- **SRI algorithms in `fetchurl`**: `pkg/sri/parse.go:9-36` accepts `sha256`,
  `sha384` and `sha512`, but `internal/cmd/cmd_fetchurl.go:32` fixes the writer
  algorithm to `SHA256` and only uses the parsed hash for the CAS path
  (`:51`, `:119`, `:160-163`). A `sha512-…` integrity downloads the body and
  then fails; the cache lookup can never hit for non-SHA-256 names. The clone
  reproduces this exactly (`lib/direnv/commands/fetchurl.py:26,42,57,60,81-93`).
  Reported as [direnv/direnv#1688](https://github.com/direnv/direnv/issues/1688).
- **No timeout and non-HTTP schemes in `fetchurl`**: upstream uses `http.Get`
  (`cmd_fetchurl.go:83`) with no timeout and only http/https; the clone uses
  `urlopen(url)` with no timeout and also accepts `file://`/`ftp://`
  (`fetchurl.py:45`). The missing timeout was reported as
  [direnv/direnv#1689](https://github.com/direnv/direnv/issues/1689); the scheme
  difference is a local divergence, kept out of that report.
- **Whitelist prefix boundary**: upstream `internal/cmd/rc.go:171-188` uses
  `strings.HasPrefix(path, prefix)` without a directory boundary, so
  `/home/u/work` also authorizes `/home/u/workshop/.envrc`. The clone matches
  (`lib/direnv/core/authorization.py:95-101`). Documented as a warning in
  `README.md`; not hardened locally. Reported as
  [direnv/direnv#1690](https://github.com/direnv/direnv/issues/1690).
- **Watch timestamp granularity**: upstream `internal/cmd/file_times.go:135`
  compares `stat.ModTime().Unix()`, so two edits within one second do not reload.
  The clone compares `int(st.st_mtime)` (`lib/direnv/core/watches.py:42`).
  Documented in `docs/posix-stdlib-contract.md`; not changed locally. Reported
  as [direnv/direnv#1691](https://github.com/direnv/direnv/issues/1691).

`bash_escape("abc")` returning `$'abc'` was also flagged: upstream
`internal/cmd/shell_bash.go:148-195` has no lowercase branch, so this is
deliberate parity and is now commented in `lib/direnv/runtime/bash.py`.

## Method and limitations

- Commands used: `gh api repos/direnv/direnv/issues/<n>` for titles, states and activity dates; `gh api repos/direnv/direnv/pulls/<n>` plus `/reviews`, `/comments` and `/files` for merge state, maintainer/reviewer responses and changed files; and `gh pr diff -R direnv/direnv <n>` for exact patches. No blog posts or secondary summaries were used.
- Local primary sources read: `lib/direnv/main.py`, `stdlib.sh`, `PLANNING.md`, and read-only files under `upstream/` pinned at v2.38.2 (for example `internal/cmd/rc.go`, `internal/cmd/log.go`, `internal/cmd/commands.go` and `internal/cmd/cmd_show_dump.go`). `direnv-go/` was not used as evidence.
- Issue and PR bodies and diffs were read; runtime reproduction was not attempted. The only executable check was a read-only Python snippet importing `lib/direnv/main.py` and calling pure functions (`VimShell._escape`, `SystemdShell._sanitize`, `TcshShell.escape`, `dotenv_parse`) on literal strings. No `.envrc` was evaluated, no full suite was run, and no authorization or configuration directory was touched.
- Most candidates have no maintainer review at all; this is reported explicitly rather than inferred as acceptance. The exceptions above are #1665 (reviewer requested a change, then approved, still unmerged), #1135 (maintainer declined), and #1292/#1274 (maintainer redirected to other PRs).
- Policy constraints: `stdlib.sh` must remain verbatim from the tracked upstream tag and upstream tests under `tests/upstream/test/` must not be modified. Consequently, every `stdlib.sh` finding is marked as landing only through a future version sync, even where the defect is confirmed.
- No files other than `docs/upstream-triage.md` were created or changed; nothing was committed.
