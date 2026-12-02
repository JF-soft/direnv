# ADR-0002: Integrate upstream fixes through short-lived branches on main

Upstream bug fixes are ported only after they are merged upstream and reproduced in this clone; `docs/upstream-triage.md` is a backlog, not work ready to land. Each fix gets a temporary branch off `main`, one commit and a full acceptance-suite run, with an ephemeral integration branch verifying two or more ready fixes together before they land on `main`. `main` stays the only release line, tags are cut there at version sync, and merges are detected manually during that sync — a permanent `develop` branch would accumulate speculative fixes and complicate version and `pkgrel` bookkeeping.

## Considered Options

- **Permanent `develop` branch**: rejected; unmerged upstream PRs can still change or be rejected, and the branch would need ongoing synchronization with `main` plus its own release and tag policy.
- **Port every triaged candidate now**: rejected; most are open, unreviewed PRs, and the two `stdlib.sh` findings cannot be patched locally under the verbatim-stdlib policy.
- **Scheduled monitoring of upstream PRs**: rejected; the existing version-sync step already covers this, and a recurring check would add noise.

## Consequences

- No code is ported while upstream PRs remain open; the triage document records the candidates instead.
- A fix can still be dropped if it cannot be reproduced in the clone after upstream merges it.
- The integration branch carries no release tags and is deleted once the combined suite passes.
- One commit per fix keeps failures bisectable, while the combined run catches interactions between fixes.
