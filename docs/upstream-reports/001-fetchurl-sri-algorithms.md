# `fetchurl` accepts SHA-384/SHA-512 integrity but always verifies as SHA-256

**Describe the bug**

`direnv fetchurl <url> [<integrity-hash>]` parses integrity strings with the
`sha256-`, `sha384-` and `sha512-` prefixes: `pkg/sri/parse.go:17-26` switches on
all three algorithms and `pkg/sri/writer.go:21-28` implements all three hashers.
However `internal/cmd/cmd_fetchurl.go:32` sets `algo = sri.SHA256`
unconditionally and never uses the parsed algorithm for hashing. The writer
therefore always computes a SHA-256 digest, so a SHA-384/SHA-512 integrity can
never match.

There is a second consequence. The cache shortcut at `cmd_fetchurl.go:50-55`
looks up `$XDG_CACHE_HOME/direnv/cas/<integrityHash.Hex()>` using the
**requested** hash, while successful stores use the **calculated** hash at
`:119`. For non-SHA-256 integrities the two names have different lengths and
can never be equal, so the cache shortcut never hits either.

**To reproduce**

Built from the unmodified sources at tag `v2.38.2` (`CGO_ENABLED=0 go build`):

1. Serve a small file over local HTTP (any `python3 -m http.server` works).
2. Compute a SHA-512 SRI string for it:
   `sha512-<base64 of sha512 digest>`.
3. Run `direnv fetchurl http://127.0.0.1:$PORT/payload.sh "$INTEGRITY"`.
4. Run the same command a second time with the same integrity.

A ready-made script is pinned at JF-soft/direnv commit `56a9bbb`:
https://github.com/JF-soft/direnv/blob/56a9bbb/tools/upstream-fetchurl-sri-check.sh
Run it as `upstream-fetchurl-sri-check.sh /path/to/direnv`; it exits 0 when the
weakness is reproduced.

**Expected behavior**

Either reject `sha384-`/`sha512-` at parse time with `sri: unsupported algo`, or
hash with the requested algorithm and use the matching **Content-addressed
storage** key.

**Observed behavior**

Both invocations fail with:

```
direnv: error hash mismatch. Expected 'sha512-XScijHRlem04NrIXVHCbtAoOsSk7kowr0tqyQTF1qsDVSWs9PIo02Rmx45S+nGX6/Z1PyABpWP/lYYTP2f+/Vw==' but got 'sha256-3i6KVIIK8/O9C9kzoQht77lIjZmfJSLP0kv1geovZ84='
```

No `sha512`-named entry is ever created in the CAS directory.

**Environment**

- Linux 7.2.15-4-omarchy x86_64, Go 1.27.4, Python 3.14.8 for the local server
- Shell: GNU bash 5.3.20(1)-release
- `direnv version` reports `2.38.2`, built from `upstream/` at tag `v2.38.2`

**Impact**

`.envrc` files using `source_url` with a SHA-384/SHA-512 integrity always fail,
even when the downloaded content is correct. The misleading error compares two
different digest algorithms.

**Suggested fix**

Use the algorithm parsed from the integrity string when constructing the SRI
writer (the writer already supports all three), and derive the CAS path from a
hash computed with that same algorithm.

**Related**

- #1282 — cache keyed only by integrity, ignoring the URL (open).
- PR #1660 — "key the CAS cache entry by URL as well as integrity hash", closed
  without merge; it addresses #1282, not this algorithm mismatch.
- PR #930 — store CAS files as hex (merged); explains the filename format.
