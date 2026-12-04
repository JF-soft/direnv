"""Characterization tests for the core behavior extracted in phase 1.

These tests use the same module loader as test_direnv, so they keep working
when the implementation is split behind the public ``direnv.main`` entry point.
They record observable behavior, not internal module layout.
"""

from __future__ import annotations

import unittest

from test_direnv import direnv_module as dm


class CoreCharacterizationTest(unittest.TestCase):
    def test_build_env_diff_records_additions_changes_and_removals(self):
        diff = dm.build_env_diff(
            {"OLD": "1", "KEEP": "same"},
            {"KEEP": "same", "NEW": "2"},
        )
        self.assertEqual(diff.prev, {"OLD": "1"})
        self.assertEqual(diff.next, {"NEW": "2"})
        self.assertTrue(diff.any())
        self.assertFalse(dm.build_env_diff({"A": "1"}, {"A": "1"}).any())

    def test_build_env_diff_ignores_shell_and_direnv_keys(self):
        diff = dm.build_env_diff(
            {"PS1": "prompt", "__fish_x": "1", "BASH_FUNC_f%%": "2"},
            {"PWD": "/a", "SHELL": "/bin/sh", "DIRENV_IN_ENVRC": "1"},
        )
        self.assertEqual(diff.prev, {})
        self.assertEqual(diff.next, {})

    def test_env_diff_patch_reverse_and_serialize_roundtrip(self):
        diff = dm.build_env_diff(
            {"A": "1", "B": "2"},
            {"B": "3", "C": "4"},
        )
        env = {"A": "1", "B": "2", "KEEP": "keep"}
        patched = diff.patch(env)
        self.assertEqual(patched, {"B": "3", "C": "4", "KEEP": "keep"})
        self.assertEqual(diff.reverse().patch(patched), env)
        restored = dm.load_env_diff(diff.serialize())
        self.assertEqual(restored.prev, diff.prev)
        self.assertEqual(restored.next, diff.next)
        with self.assertRaises(dm.DirenvError):
            dm.load_env_diff("not-a-gzenv-value")

    def test_clean_context_removes_direnv_state_keys(self):
        env = {
            "PATH": "/bin",
            dm.DIRENV_DIFF: "diff",
            dm.DIRENV_DIR: "/project",
            dm.DIRENV_FILE: "/project/.envrc",
            dm.DIRENV_WATCHES: "watches",
            dm.DIRENV_DUMP_FILE_PATH: "/tmp/dump",
        }
        dm.clean_context(env)
        self.assertEqual(env, {"PATH": "/bin"})

    def test_gzenv_marshal_roundtrip_with_unicode_and_empty_values(self):
        obj = {"text": "héllo ✓", "empty": "", "nested": [1, 2, {"k": "v"}]}
        self.assertEqual(dm.gzenv_unmarshal(dm.gzenv_marshal(obj)), obj)
        with self.assertRaises(dm.DirenvError):
            dm.gzenv_unmarshal("")

    def test_file_time_and_file_times_roundtrip(self):
        item = dm.FileTime("/tmp/example", 123, True)
        self.assertEqual(
            dm.FileTime.from_dict(item.to_dict()).to_dict(),
            item.to_dict(),
        )
        times = dm.FileTimes()
        times.new_time("a", 1, True)
        times.new_time("a", 2, True)
        self.assertEqual(len(times.list), 1)
        restored = dm.FileTimes.unmarshal(times.marshal())
        self.assertEqual(
            [entry.to_dict() for entry in restored.list],
            [entry.to_dict() for entry in times.list],
        )

    def test_parse_duration_accepts_go_style_units(self):
        self.assertEqual(dm.parse_duration("500ms"), 0.5)
        self.assertEqual(dm.parse_duration("1m30s"), 90.0)
        self.assertIsNone(dm.parse_duration("nope"))
        self.assertIsNone(dm.parse_duration(""))


if __name__ == "__main__":
    unittest.main()
