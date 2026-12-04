# ADR-0005: Runtime-driven environment and watch serialization

A first load currently starts `direnv watch` and `direnv dump json` as separate
Python processes; on MSYS2 they cost about 136 ms and 123 ms each. We will have
the evaluating shell write watch paths and its exported environment to files
provided by the core, using only builtins (`export -p` for POSIX sh, `compgen
-e` and `printf` for Bash), and the core will parse those files in-process. A
clone-owned overlay is loaded after the verbatim upstream `stdlib.sh` so the
upstream file stays byte-identical. The validated prototype reduced the first
load from 775 to 543 ms on MSYS2 and from 160 to 73 ms on WSL2, including the
`-S` launcher and fixed cache paths.

## Considered Options

- **Keep the two subprocesses**: rejected; they dominate the first-load cost
  and the profile shows the time in process creation and `waitpid`, not in our
  Python loops.
- **Modify `stdlib.sh` in place**: rejected; it must stay verbatim from the
  tracked upstream release.
- **Patch upstream `stdlib.sh` at version sync**: rejected; the installed
  library would no longer be verbatim and the patch could stop applying.
- **Cython**: rejected; profiling shows 227 ms in `waitpid`, 139 ms in imports
  and the rest in file and process I/O, with essentially no self time in our
  Python functions.

## Consequences

- Both runtimes gain a file-based watch channel and a file-based environment
  dump, which become part of the Compatibility contract.
- Environment keys that are not valid shell identifiers are preserved from the
  initial environment because `export -p` cannot represent them.
- `watch_dir` needs recursive expansion in the core to avoid its remaining
  subprocess.
- The Bash overlay, the launcher flag and the file protocols ship in the
  tarball and both packages; changing the overlay changes the runtime identity
  and requires re-authorization.
