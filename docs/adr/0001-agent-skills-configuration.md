# ADR-0001: Configure the engineering skills for this repository

The Matt Pocock engineering skills need to know where tickets live, which labels express triage state, and how domain docs are laid out. We configured `JF-soft/direnv` to use GitHub Issues via `gh`, the five canonical triage labels, and a single-context `GLOSSARY.md` plus `docs/adr/`, with pointers in `docs/agents/` and an `## Agent skills` block at the end of `AGENTS.md`. The domain docs were created now rather than left to `/domain-modeling`, so every consuming skill has a stable place to read from. GitHub was chosen because the remote is the maintainer's own repository and pending work is already mirrored there in `../PLANNING.md`.

## Considered Options

- **Local markdown in `.scratch/`**: rejected; issue tracking already lives on GitHub and `../PLANNING.md` mirrors pending items into issues.
- **Custom triage label names**: rejected; the canonical names let `triage` apply existing labels instead of creating duplicates.
- **Lazy domain docs**: rejected; the maintainer wants the files present now. `/domain-modeling` still populates the glossary, and this ADR is `0001`, so later ADRs start at `0002`.
- **Multi-context glossary**: rejected; `upstream/` and `direnv-go/` are read-only reference clones, not separate contexts.
- **Trimmed copies of the seed docs**: rejected; the installed `wayfinder` skill consumes the wayfinding and sub-issue sections.

## Consequences

- Skills operate on `JF-soft/direnv` and assume `gh` is authenticated as `JF-soft`.
- `wontfix` already existed with a white colour and a different description; it was normalized to "Will not be actioned" / `b3bac5`. The four created labels keep their chosen colours and descriptions.
- `docs/agents/*.md` are byte-identical to the skill seeds; re-running the setup skill is only useful for switching trackers or restarting.
- Documentation and configuration only: no code changed, so the acceptance suite was not re-run.
