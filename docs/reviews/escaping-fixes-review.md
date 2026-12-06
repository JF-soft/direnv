# Code review: ported escaping fixes in the modular layout (historical)

- Reviewed change: the vim, systemd and tcsh escaping fixes ported to the
  modular layout and held on the `escaping-fixes` branch.
- Fixed point: the release line before the port.
- Commits in scope after integration (oldest first):
  - `bb28091` Port the vim escaping fix to the modular layout
  - `2067849` Port the systemd escaping fix to the modular layout
  - `d67800c` Port the tcsh escaping fix and raw-byte output to the modular layout
  - `1fa5b13` Format the ported vim changes with ruff
- Date: 2026-12-04.
- Status: historical record. The temporary branch used during the review was
  deleted; its findings are kept here as part of the project history. For
  `v2.38.2-15` the ports are held on `escaping-fixes` and `main` keeps upstream
  byte parity, so the ADR-0002 violation below is confined to that branch.
- Method: two independent sub-agents with fresh contexts, run in parallel. The Standards and Spec axes are reported separately and are deliberately not merged or reranked. The user is preparing a separate ChatGPT review for later comparison.

## Standards

### Hard violations (documented standards)

- **Whole diff** — `docs/adr/0002-integration-workflow.md` decides fixes are ported "only after they are merged upstream and reproduced in this clone" and "No code is ported while upstream PRs remain open". `docs/upstream-triage.md:9-11` explicitly records #1672 (tcsh), #1673 (vim) and #1678 (systemd) as open/unmerged and "waits for the merge"; line 3 says triage is "not a license to patch". Yet the hunks announce "Port of direnv/direnv#1678", "#1673", "#1672". The per-fix commits and ephemeral-branch shape otherwise fit ADR-0002, but the *readiness* condition is broken.
- **`shells/vim.py`, `shells/systemd.py`, `shells/tcsh.py`** — `AGENTS.md` "direnv compatibility: Replicate direnv behavior unless a test requires otherwise" / "Do not assume … direnv behavior: verify … by reading the tests and trying the real direnv". The `tools/*-escape-check.sh` comments themselves say main "keeps byte parity with upstream"; the new outputs come from unmerged PRs. The only "test requiring otherwise" is the self-updated expectation in `tests/test_direnv.py`, not an upstream requirement.

No breach found of the "never modify/skip upstream tests" rule (`tests/upstream/test` untouched) or the English-artifact rule (`AGENTS.md` ~272); the `ruff format` commit is tooling-enforced and skipped.

### Baseline smells (judgement calls only)

- **Duplicated Code** — `shells/tcsh.py` escape hunk repeats the identical `out += b'"' + bytes([char]) + b'"'` in ~10 branches (`ACK`, `<=US`, `<=AMPERSTAND`, `<=PLUS`, `<=QUESTION`, `[`, `<=CLOSE_BRACKET`, `<=BACKTICK`, `<=TILDE`, `DEL`/else). Extract one local `quoted(byte)` helper. The three `tools/*-escape-check.sh` hunks also repeat near-identical "this clone … the port on this branch passes everything" paragraphs.
- **Mysterious Name** — newly imported `ACK` in `tcsh.py`: it names an ASCII byte, not *why* byte 6 earns its own branch. If no honest name exists, fold it into the generic control-byte case.
- **Speculative Generality / Divergent Change** — `lib/direnv/main.py` globally reconfigures **both** streams (`if hasattr(stream, "reconfigure")`) solely to carry one adapter's raw bytes; the guard covers a stream the CLI never has. Handle encoding at the tcsh write boundary instead.
- **Primitive Obsession** (mild) — tcsh escaping still reasons over bare int byte constants; a small value type would make the quoted-vs-raw decision explicit.

## Spec

### (a) Missing or partial requirements

- **Port precondition unmet for all three fixes.** ADR-0002: *"Upstream bug fixes are ported only after they are merged upstream and reproduced in this clone"* and *"No code is ported while upstream PRs remain open; the triage document records the candidates instead."* `gh` confirms direnv/direnv#1673, #1678 and #1672 are all **open, unmerged**; PR #36 itself says *"Draft per ADR-0002: the upstream PRs are still open, so this must not be merged until they are accepted upstream."* Under the ADR, the code should not exist yet, not merely be held unmerged.
- **Vim CR case is absent and untested.** Issue #23: *"Their approach splices newlines/carriage returns from double-quoted literals between single-quoted segments, which also avoids emitting a raw CR inside the script line (our double-quoted-literal alternative would)."* `_escape` handles LF only; the PART B check tool added no CR value.

### (b) Behaviour not asked for (scope creep)

- **Validation auto-skip.** Issue #23: *"PART B round-trips `direnv export vim` byte-exactly through a real nvim for values with LF, quotes, UTF-8, control bytes, spaces, and an empty value."* The new probe skips *all* of PART B when the editor's `system()` uses cmd.exe, so the central round-trip check never runs on that platform.
- **Weakened tcsh check.** Issue #16: *"A real (unescaped) newline inside double quotes fails (`Unmatched '\"'`)".* A9 now accepts any failure whose text merely contains `"'` instead of the documented error.
- **Extra commit:** ADR-0002 says *"one commit per fix"*, but `1fa5b13` adds a standalone ruff-format commit.

### (c) Implemented but wrong

- **Vim uses the deficient alternative the spec warns about.** Same #23 line: the port emits the whole value as `"..."`, with only `\n` escaped (and `\`/`"` escaped); a CR is copied raw into the generated script line — exactly the failure mode the comment attributes to *"our double-quoted-literal alternative"*, and unlike upstream #1673, which splices both `\n` and `\r`.
- **Byte survival depends on locale.** Issue #16 comment: *"stdout/stderr are reconfigured with surrogateescape so the raw bytes survive the text stream."* `main.py` sets only `errors=`, not `encoding="utf-8"`; with a non-UTF-8 stdout encoding, tcsh's decoded non-ASCII bytes will not round-trip (and may raise `UnicodeEncodeError`). Worth verifying/fixing.

Systemd and tcsh escaping logic otherwise match upstream #1678/#1672 closely; no upstream test was modified.

## Summary

Standards: 6 findings (2 hard violations of documented standards, 4 judgement-call smells). Worst within this axis: the diff ports fixes while upstream PRs #1672/#1673/#1678 are still open, contrary to ADR-0002.

Spec: 7 findings (2 missing or partial requirements, 3 scope-creep items, 2 wrong implementations). Worst within this axis: the vim fix uses the double-quoted-literal alternative that issue #23 explicitly warns about, so a raw CR is emitted inside the Vim script line instead of splicing CR/LF from double-quoted literals as upstream #1673 does.
