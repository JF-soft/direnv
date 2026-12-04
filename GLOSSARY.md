# Direnv

direnv manages a shell's variables per directory: it evaluates a configuration
file found in the current directory or one of its parents, and the shell
applies the resulting changes. This glossary records the concepts of that
domain, independent of any implementation, shell, or file format.

## Core

**Project environment**:
The variables associated with the current project directory, applied to the
shell when entering it and removed when leaving it.
_Avoid_: environment, directory environment, global environment

**Configuration file**:
A file in the current or a parent directory whose content defines the
**Project environment**. It is either an **Envrc** file or a **Dotenv** file,
and it requires **Authorization** before it can be evaluated.
_Avoid_: RC, config

**Envrc**:
A **Configuration file** written as shell directives.
_Avoid_: RC file

**Dotenv**:
A **Configuration file** written as variable assignments rather than shell
directives.
_Avoid_: .env file

**Stdlib**:
The built-in library of helper functions available while evaluating an
**Envrc** file.
_Avoid_: stdlib.sh, shell library

**Runtime**:
The component that evaluates an authorized **Configuration file** and produces
the variables of the resulting **Project environment**.
_Avoid_: evaluator, interpreter

**User extension**:
A user-owned function loaded into the same context as the **Stdlib**, extending
it without being part of the built-in library.
_Avoid_: personal stdlib, custom stdlib

**Content-addressed storage**:
The store into which a remote script is fetched under a name derived from its
content, so it can be reused and verified.
_Avoid_: CAS, cache

## Runtime backends

**POSIX runtime**:
A **Runtime** that evaluates an **Envrc** with a POSIX `sh` interpreter rather
than Bash. Its interpreter is an implementation detail of the **Runtime**, not
a new **Shell adapter**.
_Avoid_: dash runtime, sh runtime, POSIX shell adapter

**POSIX stdlib**:
The clone-owned **Stdlib** available while an **Envrc** is evaluated by the
**POSIX runtime**. It is a separate implementation from the upstream
**Stdlib**, joined only by the **Compatibility contract**.
_Avoid_: POSIX library, sh stdlib

**Compatibility contract**:
The documented set of observable behaviours that each **Stdlib** must provide
so an **Envrc** produces the same variables, **Watch** list and exit status
under either **Runtime**.
_Avoid_: parity, equivalence layer, feature matrix

**Certified interpreter**:
A POSIX `sh` implementation on which the **Compatibility contract** has been
verified for the supported subset. Certification is per **Runtime** version,
not a promise about arbitrary `sh` implementations.
_Avoid_: supported shell, target shell

## Authorization and freshness

**Authorization**:
The user's trust decision that permits a specific **Configuration file** to be
evaluated. A change to its content invalidates the decision; "blocked" means
not authorized and "denied" means explicitly refused.
_Avoid_: approval, whitelist, allow-list

**Required file**:
An additional file whose change invalidates the **Authorization** of a
**Configuration file** that depends on it.
_Avoid_: allow-listed file

**Watch**:
A path registered so that a change to it invalidates the applied
**Project environment** and triggers a **Reload** on the next prompt.
_Avoid_: monitor, observe, watcher

**Watch list**:
The collection of paths registered by **Watch**.
_Avoid_: watched files, watch state

**State**:
The previously recorded **Project environment** together with its
**Authorization** and **Watch list**, which makes **Unload** and **Reload**
possible.
_Avoid_: state variables, dump

## Applying the environment

**Diff**:
The variables added, changed, or removed between the shell's current variables
and the computed **Project environment**.
_Avoid_: patch, environment diff, delta

**Export**:
The operation of emitting a **Diff** for the **Hook** to apply, rather than
applying it directly.
_Avoid_: patch, output, env dump

**Hook**:
The shell-side integration that triggers direnv when the directory changes and
applies what **Export** emits.
_Avoid_: shell integration, prompt hook

**Shell adapter**:
The component that produces the **Hook** and the **Export** for one interactive
shell.
_Avoid_: shell module, hook generator

**Load**:
Evaluating a **Configuration file** with **Authorization** into a
**Project environment** and applying it to the shell.
_Avoid_: source, evaluate

**Unload**:
Removing a previously applied **Project environment** when leaving its
directory.
_Avoid_: reset, clean

**Reload**:
Recomputing the applied **Project environment** after a **Watch** or
**Authorization** change.
_Avoid_: refresh
