"""The `[tasks]` rule: a ticked task in a change's tasks.md names a test or opts out explicitly.

New, not ported -- the TypeScript reference this core was ported from has no such rule.
"""

import pytest

from _sdd_core import CheckDeps, ConfigError, check, parse_config, ticked_tasks_without_test, TasksConfig

OPT_IN = "---\ntasks-test-rule: on\n---\n\n# Tasks: demo\n\n"
TASKS = "changes/demo/tasks.md"


class _Deps(CheckDeps):
    def __init__(self, files: dict[str, str]):
        self._files = files

    def read_file(self, path: str):
        return self._files.get(path)

    def list_files(self):
        return list(self._files)


def run(body: str, tasks: dict | None = None, path: str = TASKS) -> list[str]:
    """The `task-no-test` details `sdd check` reports for one tasks.md, under a given [tasks]."""
    config = parse_config({"tasks": {"testRule": "opt-in", **(tasks or {})}})
    report = check(config, _Deps({path: body}))
    return [d for f in report.findings if f.check == "task-no-test" for d in f.detail]


class TestAPassingTask:
    def test_a_test_path_in_the_task_passes(self):
        assert run(OPT_IN + "- [x] T011 Cover it — `a/b.test.ts`\n") == []

    def test_each_default_pattern_counts(self):
        body = OPT_IN + "- [x] T011 One — `a/b.test.ts`\n- [x] T012 Two — `a/b.spec.tsx`\n- [x] T013 Three — `a/b_test.py`\n"
        assert run(body) == []

    def test_a_path_with_a_line_suffix_or_trailing_punctuation_counts(self):
        assert run(OPT_IN + "- [x] T011 Cover it (a/b.test.ts:42), then ship.\n") == []
        assert run(OPT_IN + "- [x] T012 Cover it in a/b.test.ts.\n") == []

    def test_a_test_path_on_a_wrapped_line_counts(self):
        body = OPT_IN + "- [x] T011 Cover the long case\n      — `a/b.test.ts`\n- [x] T012 Next — no-test: x\n"
        assert run(body) == []



class TestANestedCheckbox:
    def test_a_childs_test_path_is_not_credited_to_its_parent(self):
        body = OPT_IN + "- [x] T010 parent, no test\n  - [x] T011 child — `a.test.ts`\n"
        assert run(body) == [f"{TASKS}: T010 (line 7)"]

    def test_a_child_is_checked_on_its_own(self):
        body = OPT_IN + "- [x] T010 parent — `a.test.ts`\n  - [x] T011 child, no test\n"
        assert run(body) == [f"{TASKS}: T011 (line 8)"]

    def test_a_star_bullet_and_any_indent_start_a_task(self):
        body = OPT_IN + "- [x] T010 parent — `a.test.ts`\n    * [x] T011 space child\n\t- [x] T012 tab child\n"
        assert run(body) == [f"{TASKS}: T011 (line 8)", f"{TASKS}: T012 (line 9)"]

    def test_an_unticked_child_is_not_checked_and_takes_no_text_from_its_parent(self):
        body = OPT_IN + "- [x] T010 parent, no test\n  - [ ] T011 child — `a.test.ts`\n"
        assert run(body) == [f"{TASKS}: T010 (line 7)"]

    def test_a_child_with_no_id_is_named_by_line(self):
        body = OPT_IN + "- [x] T010 parent — `a.test.ts`\n  - [x] check the fixture\n"
        assert run(body) == [f'{TASKS}: line 8 "check the fixture"']


class TestAFailingTask:
    def test_no_test_fails_and_names_the_task_and_file(self):
        found = run(OPT_IN + "- [x] T010 Add the route — `a/b.ts`\n")
        assert found == [f"{TASKS}: T010 (line 7)"]

    def test_a_test_path_in_the_next_task_does_not_count(self):
        body = OPT_IN + "- [x] T010 Add the route — `a/b.ts`\n- [x] T011 Cover it — `a/b.test.ts`\n"
        assert run(body) == [f"{TASKS}: T010 (line 7)"]

    def test_a_test_path_after_a_blank_line_and_heading_does_not_count(self):
        body = OPT_IN + "- [x] T010 Add the route\n\n## Phase 2\n\nSee `a/b.test.ts`.\n"
        assert len(run(body)) == 1

    def test_a_glob_in_prose_is_not_a_test_file(self):
        assert len(run(OPT_IN + "- [x] T010 Teach the matcher about `*.test.*` globs\n")) == 1

    def test_the_finding_carries_the_configured_marker_in_its_message(self):
        config = parse_config({"tasks": {"testRule": "on", "noTestMarker": "waived:"}})
        report = check(config, _Deps({TASKS: "- [x] T010 Add it\n"}))
        assert "`waived: <reason>`" in report.findings[0].message


class TestTheOptOut:
    def test_a_marker_with_a_reason_passes(self):
        assert run(OPT_IN + "- [x] T010 Rename a doc heading — no-test: prose only\n") == []

    def test_a_marker_without_a_reason_fails(self):
        assert len(run(OPT_IN + "- [x] T010 Rename — no-test:\n")) == 1

    def test_a_reason_on_the_wrapped_line_counts(self):
        assert run(OPT_IN + "- [x] T010 Rename —\n      no-test: prose only\n") == []

    def test_the_marker_is_configurable(self):
        body = OPT_IN + "- [x] T010 Rename — waived: prose\n- [x] T011 Other — no-test: prose\n"
        assert run(body, {"noTestMarker": "waived:"}) == [f"{TASKS}: T011 (line 8)"]


class TestWhichTasksAreChecked:
    def test_an_unticked_task_is_not_checked(self):
        assert run(OPT_IN + "- [ ] T010 Add the route — `a/b.ts`\n") == []

    def test_an_uppercase_tick_is_a_tick(self):
        assert len(run(OPT_IN + "- [X] T010 Add the route\n")) == 1

    def test_the_default_exempts_the_close_out_range(self):
        body = OPT_IN + "- [x] T900 Promote\n- [x] T910 sdd check passes\n- [x] T920 Gate passes\n"
        assert run(body) == []

    def test_t9xx_is_a_full_match_so_t9000_and_t90_are_not_exempt(self):
        body = OPT_IN + "- [x] T9000 Big\n- [x] T90 Small\n"
        assert len(run(body)) == 2

    def test_exempt_ids_is_configurable(self):
        body = OPT_IN + "- [x] T900 Promote\n- [x] Z1 Close\n"
        assert run(body, {"exemptIds": r"Z\d"}) == [f"{TASKS}: T900 (line 7)"]

    def test_an_empty_exempt_ids_exempts_nothing(self):
        assert len(run(OPT_IN + "- [x] T900 Promote\n", {"exemptIds": ""})) == 1


class TestATaskWithNoId:
    def test_it_is_checked_and_named_by_line_and_text(self):
        assert run(OPT_IN + "- [x] Add the route\n") == [f'{TASKS}: line 7 "Add the route"']

    def test_it_passes_with_a_test_path_or_a_marker(self):
        body = OPT_IN + "- [x] Cover the route in `a/b.test.ts`\n- [x] Reword help — no-test: prose\n"
        assert run(body) == []

    def test_it_is_never_exempt(self):
        assert len(run(OPT_IN + "- [x] Promote the change\n", {"exemptIds": ".*"})) == 1

    def test_a_long_text_is_cut_in_the_name(self):
        found = run(OPT_IN + "- [x] " + "word " * 40 + "\n")
        assert found[0].endswith('…"') and len(found[0]) < len(TASKS) + 80

    def test_other_bullet_markers_are_tasks_too(self):
        assert len(run(OPT_IN + "* [x] T010 Add it\n+ [x] T011 And this\n")) == 2


class TestWhenTheRuleApplies:
    def test_off_checks_nothing_even_with_the_front_matter(self):
        assert run(OPT_IN + "- [x] T010 Add the route\n", {"testRule": "off"}) == []

    def test_the_default_is_off(self):
        config = parse_config({})
        report = check(config, _Deps({TASKS: OPT_IN + "- [x] T010 Add the route\n"}))
        assert [f.check for f in report.findings] == []

    def test_opt_in_skips_a_file_without_the_front_matter(self):
        assert run("# Tasks: old\n\n- [x] T010 Add the route\n") == []

    def test_opt_in_ignores_the_flag_outside_front_matter(self):
        assert run("# Tasks\n\ntasks-test-rule: on\n\n- [x] T010 Add the route\n") == []

    def test_opt_in_ignores_a_flag_in_a_front_matter_that_never_closes(self):
        assert run("---\ntitle: x\n\n- [x] T010 Add it\ntasks-test-rule: on\n") == []

    def test_opt_in_needs_the_flag_to_say_on(self):
        assert run("---\ntasks-test-rule: off\n---\n- [x] T010 Add the route\n") == []

    def test_on_checks_a_file_without_the_front_matter(self):
        assert len(run("# Tasks\n\n- [x] T010 Add the route\n", {"testRule": "on"})) == 1

    def test_only_a_change_directorys_tasks_md_is_read(self):
        body = OPT_IN + "- [x] T010 Add the route\n"
        assert run(body, {"testRule": "on"}, path="changes/demo/plan.md") == []
        assert run(body, {"testRule": "on"}, path="docs/tasks.md") == []
        assert run(body, {"testRule": "on"}, path="changes/demo/sub/tasks.md") == []
        assert len(run(body, {"testRule": "on"}, path="changes/other/tasks.md")) == 1

    def test_it_follows_changes_root(self):
        config = parse_config({"changesRoot": "docs/changes", "tasks": {"testRule": "on"}})
        report = check(config, _Deps({"docs/changes/demo/tasks.md": "- [x] T010 Add it\n", "changes/demo/tasks.md": "- [x] T010 Add it\n"}))
        assert [d for f in report.findings for d in f.detail] == ["docs/changes/demo/tasks.md: T010 (line 1)"]


class TestWhatCountsAsAnExample:
    def test_a_marker_or_task_in_an_html_comment_or_fence_is_not_read(self):
        body = (
            OPT_IN
            + "<!--\n- [x] T001 example with no test\n-->\n"
            + "```\n- [x] T002 fenced example with no test\n```\n"
            + "- [x] T010 Add it <!-- no-test: hidden --> — `a/b.ts`\n"
        )
        assert run(body) == [f"{TASKS}: T010 (line 13)"]

    def test_the_shipped_template_opts_in_and_exempts_only_its_close_out_tasks(self):
        from pathlib import Path

        template = (Path(__file__).resolve().parent.parent / "templates" / "tasks.md").read_text(encoding="utf-8")
        ticked = template.replace("- [ ]", "- [x]")
        found = ticked_tasks_without_test(ticked, TasksConfig(testRule="opt-in"))
        # T001/T010 name only `path/to/file.ts`; T011's placeholder is a test path; T9xx are exempt.
        assert [f.split(" ")[0] for f in found] == ["T001", "T010"]


class TestCustomTestPaths:
    def test_a_basename_glob_matches_the_file_name_anywhere(self):
        assert run(OPT_IN + "- [x] T010 Cover it — `tests/x/test_route.py`\n", {"testPaths": ["test_*.py"]}) == []

    def test_a_glob_with_a_slash_matches_the_whole_path(self):
        paths = {"testPaths": ["tests/*"]}
        assert run(OPT_IN + "- [x] T010 Cover it — `tests/x/route.py`\n", paths) == []
        assert len(run(OPT_IN + "- [x] T010 Cover it — `src/tests/route.py`\n", paths)) == 1

    def test_the_defaults_no_longer_apply_once_testpaths_is_set(self):
        assert len(run(OPT_IN + "- [x] T010 Cover it — `a/b.test.ts`\n", {"testPaths": ["test_*.py"]})) == 1


class TestTasksConfig:
    def test_defaults(self):
        t = parse_config({}).tasks
        assert t == TasksConfig()
        assert (t.testRule, t.testPaths, t.noTestMarker, t.exemptIds) == (
            "off",
            ("*.test.*", "*.spec.*", "*_test.*"),
            "no-test:",
            r"T9\d\d",
        )

    def test_every_key_parses(self):
        t = parse_config(
            {"tasks": {"testRule": "on", "testPaths": ["t_*"], "noTestMarker": " waived: ", "exemptIds": "X\\d"}}
        ).tasks
        assert (t.testRule, t.testPaths, t.noTestMarker, t.exemptIds) == ("on", ("t_*",), "waived:", "X\\d")

    @pytest.mark.parametrize(
        "bad",
        [
            "nope",
            {"testRule": "always"},
            {"testRule": True},
            {"testPaths": []},
            {"testPaths": "*.test.*"},
            {"testPaths": ["ok", ""]},
            {"noTestMarker": ""},
            {"noTestMarker": "  "},
            {"noTestMarker": 3},
            {"exemptIds": 3},
            {"exemptIds": "("},
            {"unknownKey": 1},
        ],
    )
    def test_rejects_a_malformed_table(self, bad):
        with pytest.raises(ConfigError):
            parse_config({"tasks": bad})
