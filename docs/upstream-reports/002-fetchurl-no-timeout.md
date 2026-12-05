# `fetchurl` has no HTTP timeout and can hang a `.envrc`

**Describe the bug**

`internal/cmd/cmd_fetchurl.go:83` fetches the URL with `http.Get(url)` using the
default HTTP client, which has no overall timeout. A server that accepts the
connection but never sends a response keeps `fetchurl` blocked indefinitely.
Because `source_url` runs `fetchurl` while evaluating an `.envrc`, the shell
prompt never returns.

**To reproduce**

Built from the unmodified sources at tag `v2.38.2` (`CGO_ENABLED=0 go build`):

1. Start a local HTTP server whose handler sleeps instead of replying.
2. Run `timeout 3 direnv fetchurl http://127.0.0.1:$PORT/never`.

A ready-made script is pinned at JF-soft/direnv commit `56a9bbb`:
https://github.com/JF-soft/direnv/blob/56a9bbb/tools/upstream-fetchurl-timeout-check.sh
Run it as `upstream-fetchurl-timeout-check.sh /path/to/direnv`; it exits 0 when
the weakness is reproduced. The script also checks the source:
`cmd_fetchurl.go` uses `http.Get` and mentions no `Timeout`.

**Expected behavior**

The request is bounded by a finite timeout and fails with an error such as
`fetchurl: request timed out`, allowing the `.envrc` to finish (or fail) with a
diagnostic instead of hanging.

**Observed behavior**

`fetchurl` produced no output and was still waiting when the external `timeout`
killed it:

```
$ timeout --kill-after=1 3 direnv fetchurl http://127.0.0.1:$PORT/never
$ echo $?
124
```

**Environment**

- Linux 7.2.15-4-omarchy x86_64, Go 1.27.4, Python 3.14.8 for the local server
- Shell: GNU bash 5.3.20(1)-release
- `direnv version` reports `2.38.2`, built from `upstream/` at tag `v2.38.2`

**Impact**

A slow or malicious URL in `source_url` blocks direnv startup until the user
interrupts it. There is no `warn_timeout` interaction: that option only controls
log messages.

**Suggested fix**

Use an `http.Client` with a finite `Timeout` (with a sensible default and, if
desired, a configuration knob). Set `Timeout` per request rather than relying on
the global default client.

**Related**

No existing upstream issue or PR was found for a `fetchurl` HTTP timeout; #854
("`direnv fetchurl` segfaults", closed) is unrelated. `warn_timeout` reports
(#578, #1440) and PR #1681 (background `.envrc` loads) are different concerns
and should not be used as duplicates for this report.
