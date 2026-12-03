direnv/aur next  ✗ makepkg -sCf
==> Making package: direnv 2.38.2-11 (Thu 03 Dec 2026 08:04:33 PM -03)
==> Checking runtime dependencies...
==> Checking buildtime dependencies...
==> Retrieving sources...
  -> Found direnv-2.38.2.tar.gz
==> Validating source files with sha256sums...
    direnv-2.38.2.tar.gz ... Passed
==> Removing existing $srcdir/ directory...
==> Extracting sources...
  -> Extracting direnv-2.38.2.tar.gz with bsdtar
==> Starting prepare()...
==> Removing existing $pkgdir/ directory...
==> Starting check()...
test_build_env_diff_ignores_shell_and_direnv_keys (test_core_characterization.CoreCharacterizationTest.test_build_env_diff_ignores_shell_and_direnv_keys) ... ok
test_build_env_diff_records_additions_changes_and_removals (test_core_characterization.CoreCharacterizationTest.test_build_env_diff_records_additions_changes_and_removals) ... ok
test_clean_context_removes_direnv_state_keys (test_core_characterization.CoreCharacterizationTest.test_clean_context_removes_direnv_state_keys) ... ok
test_env_diff_patch_reverse_and_serialize_roundtrip (test_core_characterization.CoreCharacterizationTest.test_env_diff_patch_reverse_and_serialize_roundtrip) ... ok
test_file_time_and_file_times_roundtrip (test_core_characterization.CoreCharacterizationTest.test_file_time_and_file_times_roundtrip) ... ok
test_gzenv_marshal_roundtrip_with_unicode_and_empty_values (test_core_characterization.CoreCharacterizationTest.test_gzenv_marshal_roundtrip_with_unicode_and_empty_values) ... ok
test_parse_duration_accepts_go_style_units (test_core_characterization.CoreCharacterizationTest.test_parse_duration_accepts_go_style_units) ... ok
test_allow_export_reload_unload (test_direnv.DirenvTestCase.test_allow_export_reload_unload) ... ok
test_bash_escape (test_direnv.DirenvTestCase.test_bash_escape) ... ok
test_check_required_security (test_direnv.DirenvTestCase.test_check_required_security) ... ok
test_deny_unloads (test_direnv.DirenvTestCase.test_deny_unloads) ... ok
test_disable (test_direnv.DirenvTestCase.test_disable) ... ok
test_dotenv (test_direnv.DirenvTestCase.test_dotenv) ... ok
test_dump_apply_dump (test_direnv.DirenvTestCase.test_dump_apply_dump) ... ok
test_edit_allows_after_change (test_direnv.DirenvTestCase.test_edit_allows_after_change) ... ok
test_edit_directory_argument (test_direnv.DirenvTestCase.test_edit_directory_argument) ... ok
test_edit_editor_failure_does_not_allow (test_direnv.DirenvTestCase.test_edit_editor_failure_does_not_allow) ... ok
test_edit_falls_back_to_default_editor (test_direnv.DirenvTestCase.test_edit_falls_back_to_default_editor) ... ok
test_exec_loads_the_environment (test_direnv.DirenvTestCase.test_exec_loads_the_environment) ... ok
test_exec_missing_command (test_direnv.DirenvTestCase.test_exec_missing_command) ... ok
test_exec_refuses_unauthorized_envrc (test_direnv.DirenvTestCase.test_exec_refuses_unauthorized_envrc) ... ok
test_exec_with_a_command_file (test_direnv.DirenvTestCase.test_exec_with_a_command_file) ... ok
test_export_bash (test_direnv.DirenvTestCase.test_export_bash) ... ok
test_export_gha (test_direnv.DirenvTestCase.test_export_gha) ... ok
test_export_murex (test_direnv.DirenvTestCase.test_export_murex) ... ok
test_export_pwsh (test_direnv.DirenvTestCase.test_export_pwsh) ... ok
test_export_systemd (test_direnv.DirenvTestCase.test_export_systemd) ... ok
test_export_vim (test_direnv.DirenvTestCase.test_export_vim) ... ok
test_export_without_envrc_does_not_start_bash (test_direnv.DirenvTestCase.test_export_without_envrc_does_not_start_bash)
The no-.envrc, no-state fast path must not spawn bash. ... ok
test_hook_bash (test_direnv.DirenvTestCase.test_hook_bash) ... ok
test_hook_json_unsupported (test_direnv.DirenvTestCase.test_hook_json_unsupported) ... ok
test_hook_murex (test_direnv.DirenvTestCase.test_hook_murex) ... ok
test_hook_pwsh (test_direnv.DirenvTestCase.test_hook_pwsh) ... ok
test_hook_systemd_is_not_supported (test_direnv.DirenvTestCase.test_hook_systemd_is_not_supported) ... ok
test_hook_vim_is_not_supported (test_direnv.DirenvTestCase.test_hook_vim_is_not_supported) ... ok
test_hook_xonsh (test_direnv.DirenvTestCase.test_hook_xonsh) ... ok
test_launcher_uses_system_python (test_direnv.DirenvTestCase.test_launcher_uses_system_python)
A python3 earlier in PATH must not replace the interpreter. ... ok
test_prune_keeps_valid_allow_records (test_direnv.DirenvTestCase.test_prune_keeps_valid_allow_records) ... ok
test_prune_removes_orphan_allowed_required_dirs (test_direnv.DirenvTestCase.test_prune_removes_orphan_allowed_required_dirs) ... ok
test_prune_removes_records_for_missing_files (test_direnv.DirenvTestCase.test_prune_removes_records_for_missing_files) ... ok
test_prune_removes_stale_allowed_required_files (test_direnv.DirenvTestCase.test_prune_removes_stale_allowed_required_files) ... ok
test_requires_file_approval (test_direnv.DirenvTestCase.test_requires_file_approval) ... ok
test_status_after_loading (test_direnv.DirenvTestCase.test_status_after_loading) ... ok
test_status_json (test_direnv.DirenvTestCase.test_status_json) ... ok
test_status_text (test_direnv.DirenvTestCase.test_status_text) ... ok
test_stdlib_replaces_path (test_direnv.DirenvTestCase.test_stdlib_replaces_path) ... ok
test_version (test_direnv.DirenvTestCase.test_version) ... ok
test_xonsh_hook_integration (test_direnv.DirenvTestCase.test_xonsh_hook_integration)
Real integration test through the generated hook (issue #15/#13). ... ok
test_dump_lists_every_variable (test_direnv.GhaShellTest.test_dump_lists_every_variable) ... ok
test_each_export_uses_a_fresh_delimiter (test_direnv.GhaShellTest.test_each_export_uses_a_fresh_delimiter) ... ok
test_hook_is_not_supported (test_direnv.GhaShellTest.test_hook_is_not_supported) ... ok
test_invalid_keys_are_skipped_with_a_warning (test_direnv.GhaShellTest.test_invalid_keys_are_skipped_with_a_warning) ... ok
test_multiline_values_round_trip (test_direnv.GhaShellTest.test_multiline_values_round_trip) ... ok
test_removals_are_a_no_op (test_direnv.GhaShellTest.test_removals_are_a_no_op) ... ok
test_dump_matches_the_export_form (test_direnv.MurexShellTest.test_dump_matches_the_export_form) ... ok
test_export_escapes_html_characters_like_go (test_direnv.MurexShellTest.test_export_escapes_html_characters_like_go) ... ok
test_export_is_compact_sorted_json_with_removals (test_direnv.MurexShellTest.test_export_is_compact_sorted_json_with_removals) ... ok
test_hook_parses_and_applies_the_diff (test_direnv.MurexShellTest.test_hook_parses_and_applies_the_diff) ... ok
test_utf8_stays_literal (test_direnv.MurexShellTest.test_utf8_stays_literal) ... ok
test_dump_reuses_the_export_form (test_direnv.PwshShellTest.test_dump_reuses_the_export_form) ... ok
test_empty_keys_are_skipped (test_direnv.PwshShellTest.test_empty_keys_are_skipped) ... ok
test_hook_requires_powershell_7_2 (test_direnv.PwshShellTest.test_hook_requires_powershell_7_2) ... ok
test_keys_map_unusable_characters (test_direnv.PwshShellTest.test_keys_map_unusable_characters) ... ok
test_unset_doubles_quotes (test_direnv.PwshShellTest.test_unset_doubles_quotes) ... ok
test_unsets_come_first_and_use_literal_path (test_direnv.PwshShellTest.test_unsets_come_first_and_use_literal_path) ... ok
test_values_use_verbatim_strings (test_direnv.PwshShellTest.test_values_use_verbatim_strings) ... ok
test_dump_matches_the_export_form (test_direnv.SystemdShellTest.test_dump_matches_the_export_form) ... ok
test_export_matches_the_upstream_table (test_direnv.SystemdShellTest.test_export_matches_the_upstream_table) ... ok
test_hook_is_not_supported (test_direnv.SystemdShellTest.test_hook_is_not_supported) ... ok
test_removals_are_skipped (test_direnv.SystemdShellTest.test_removals_are_skipped) ... ok
test_dump_lists_every_variable (test_direnv.VimShellTest.test_dump_lists_every_variable) ... ok
test_export_emits_setenv_calls (test_direnv.VimShellTest.test_export_emits_setenv_calls) ... ok
test_hook_points_at_the_plugin (test_direnv.VimShellTest.test_hook_points_at_the_plugin) ... ok
test_quotes_are_doubled_and_newlines_escaped (test_direnv.VimShellTest.test_quotes_are_doubled_and_newlines_escaped) ... ok
test_unsets_use_v_null (test_direnv.VimShellTest.test_unsets_use_v_null) ... ok

----------------------------------------------------------------------
Ran 75 tests in 2.782s

OK
== upstream acceptance suite ==
These are direnv's own tests, run unmodified against this clone. They
deliberately exercise failure paths (missing files, unauthorized .envrc,
scripts that exit non-zero), so red "direnv: ..." messages below are
expected. A suite fails only if it exits non-zero.
== stdlib ==
--- dotenv
direnv: .env at .env.non_existing_file not found
--- dotenv_if_exists
--- dotenv_fifo
--- find_up
--- source_up
direnv: loading /tmp/tmp.YksSgKkQQS/test/.envrc
--- eval_propagates_failure
--- direnv_apply_dump
--- PATH_rm
--- path_rm
--- expand_path
--- semver_search
--- use_julia
--- use_guix
--- source_env_if_exists
direnv: loading /tmp/tmp.RMhKkUdz2e/existing_file
--- env_vars_required
--- require_allowed_security
--- layout_uv
Using CPython 3.14.8 interpreter at: /usr/bin/python
warning: No `requires-python` value found in the workspace. Defaulting to `>=3.14`.
Resolved 1 package in 1ms
Using CPython 3.14.8 interpreter at: /usr/bin/python
Creating virtual environment at: .venv
Checked in 0.00ms
--- global_lib_noglob
OK (5 tests)
OK
== stdlib: passed ==
== bash ==
direnv: loading /tmp/tmp.YksSgKkQQS/test/.envrc
## Testing base ##
Setting up
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/base/.envrc
direnv: export +HELLO
Reloading (should be no-op)
Updating envrc and reloading (should reload)
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/base/.envrc
direnv: export +HELLO
Leaving dir (should clear env set by dir's envrc)
direnv: loading /tmp/tmp.YksSgKkQQS/test/.envrc

## Testing rm ##
direnv: loading /tmp/tmp.Ce2FwVb50I/rm/.envrc
direnv: export +HELLO
Removing .envrc (should unload)
direnv: unloading
## Testing disable ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/disable/.envrc
direnv: export +HELLO
direnv: loading /tmp/tmp.YksSgKkQQS/test/.envrc
## Testing inherit ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/inherit/.envrc
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/inherited/.envrc
world
direnv: export +HELLO
HELLO should be world: world
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/inherit/.envrc
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/inherited/.envrc
goodbye
direnv: export +HELLO
direnv: unloading
## Testing ruby-layout ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/ruby-layout/.envrc
direnv: export +BUNDLE_BIN +GEM_HOME ~PATH
direnv: unloading
## Testing uv-layout ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/uv-layout/.envrc
Using CPython 3.14.8 interpreter at: /usr/bin/python
Creating virtual environment at: .venv
Checked in 0.00ms
direnv: export +UV_PROJECT_ENVIRONMENT +VIRTUAL_ENV ~PATH
direnv: unloading
## Testing space dir ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/space dir/.envrc
direnv: export +SPACE_DIR ~PATH
direnv: unloading
## Testing child-env ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/child-env/.envrc
direnv: export +CHILD +PARENT_POST +PARENT_PRE
direnv: unloading
## Testing special-vars ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/special-vars/.envrc
## Testing dump ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/dump/.envrc
to stdout
to stderr
direnv: direnv_load would previously hang if DIRENV_DUMP_FILE_PATH was not opened.
direnv: Expect the following to emit an error (which we suppress).
direnv: As long as it doesn't hang, we're okay.
direnv: Environment not dumped; did you invoke 'direnv dump'?
direnv: export +LESSOPEN +LS_COLORS +THREE_BACKSLASHES
direnv: unloading
## Testing empty-var ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/empty-var/.envrc
direnv: export +FOO
direnv: unloading
## Testing empty-var-unset ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/empty-var-unset/.envrc
direnv: export -FOO
direnv: unloading
## Testing in-envrc ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/.envrc
## Testing missing-file-source-env ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/missing-file-source-env/.envrc
direnv: referenced /tmp/30660.ENS91i6R/.envrc does not exist
## Testing symlink-changed ##
direnv: loading /tmp/tmp.YksSgKkQQS/test/scenarios/symlink-changed/.envrc
direnv: export +STATE
FAILED: 'A' == 'B'
== bash: FAILED (exit 1) ==
==> ERROR: A failure occurred in check().
    Aborting...
    