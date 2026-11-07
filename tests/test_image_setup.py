"""The Sphinx setup exception permits dependency pins, never source repairs."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from execloc.image_setup import is_sphinx_dependency_setup
from execloc import run


BASE = """# Sphinx setup
import sys
install_requires = [
    'sphinxcontrib-applehelp',
    'sphinxcontrib-devhelp',
    'sphinxcontrib-jsmath',
    'sphinxcontrib-htmlhelp',
    'sphinxcontrib-serializinghtml',
    'sphinxcontrib-qthelp',
    'Jinja2>=2.3',
    'alabaster>=0.7,<0.8',
    'packaging',
]
def application():
    return 1
"""

HEAD = BASE.replace("'sphinxcontrib-applehelp'", "'sphinxcontrib-applehelp<=1.0.7'").replace(
    "'sphinxcontrib-devhelp'", "'sphinxcontrib-devhelp<=1.0.5'"
).replace("'sphinxcontrib-htmlhelp'", "'sphinxcontrib-htmlhelp<=2.0.4'").replace(
    "'sphinxcontrib-serializinghtml'", "'sphinxcontrib-serializinghtml<=1.1.9'"
).replace("'sphinxcontrib-qthelp'", "'sphinxcontrib-qthelp<=1.0.6'").replace(
    "'Jinja2>=2.3'", "'Jinja2<3.0'"
).replace("'alabaster>=0.7,<0.8'", "'alabaster>=0.7,<0.7.12'").replace(
    "'packaging',", "'packaging', 'markupsafe<=2.0.1',"
)


def raw(path="setup.py", old_mode="100644", new_mode="100644", status="M"):
    old_blob = "0" * 40 if old_mode == "000000" else "a" * 40
    new_blob = "0" * 40 if new_mode == "000000" else "b" * 40
    return f":{old_mode} {new_mode} {old_blob} {new_blob} {status}\0{path}\0"


def test_known_pins_preserve_all_other_text_and_line_numbers():
    assert is_sphinx_dependency_setup(BASE, HEAD)
    assert is_sphinx_dependency_setup("# café\n" + BASE, "# café\n" + HEAD)


def test_sphinx_41_lower_bound_constraints_are_retained():
    before = BASE.replace("'sphinxcontrib-htmlhelp'", "'sphinxcontrib-htmlhelp>=2.0.0'").replace(
        "'sphinxcontrib-serializinghtml'", "'sphinxcontrib-serializinghtml>=1.1.5'"
    )
    after = HEAD.replace("'sphinxcontrib-htmlhelp<=2.0.4'", "'sphinxcontrib-htmlhelp>=2.0.0,<=2.0.4'").replace(
        "'sphinxcontrib-serializinghtml<=1.1.9'", "'sphinxcontrib-serializinghtml>=1.1.5,<=1.1.9'"
    )
    assert is_sphinx_dependency_setup(before, after)


@pytest.mark.parametrize("candidate", [
    HEAD.replace("return 1", "return 2"),
    HEAD + "# patch hint\n",
    HEAD.replace("import sys", "import os"),
    HEAD.replace("'Jinja2<3.0'", "'Jinja2==99'"),
    HEAD.replace("'sphinxcontrib-jsmath'", "'arbitrary-package'"),
    HEAD.replace("'packaging', 'markupsafe<=2.0.1'", "'packaging', dangerous()"),
    HEAD.replace("install_requires = [", "install_requires = [\n"),
    HEAD.replace("# Sphinx setup", "# other comment"),
    HEAD.replace("    'sphinxcontrib-applehelp", "  'sphinxcontrib-applehelp"),
    BASE,
])
def test_unrecognized_source_or_dependency_changes_fail_closed(candidate):
    assert not is_sphinx_dependency_setup(BASE, candidate)


@pytest.mark.parametrize("before", [
    BASE + "install_requires = []\n",
    BASE.replace("install_requires = [", "install_requires = other = ["),
    BASE.replace("'sphinxcontrib-jsmath'", "dangerous()"),
    BASE.replace("'sphinxcontrib-jsmath'", "123"),
    BASE.replace("'packaging'", "'other'"),
    "not valid python ???",
])
def test_nonliteral_ambiguous_and_malformed_base_is_not_exempt(before):
    assert not is_sphinx_dependency_setup(before, HEAD)


def test_history_accepts_only_exact_sphinx_dependency_pins_then_trims():
    env = SimpleNamespace(execute=Mock(side_effect=[
        {"returncode": 0, "output": raw()},
        {"returncode": 0, "output": BASE},
        {"returncode": 0, "output": HEAD},
        {"returncode": 0, "output": ""},
    ]))
    run.trim_exec_history(env, "base-sha", "sphinx-doc/sphinx")
    assert "git reflog expire" in env.execute.call_args_list[-1].args[0]["command"]


@pytest.mark.parametrize("diff,repo", [
    (raw(), "other/repo"),
    (raw() + raw("sphinx/application.py"), "sphinx-doc/sphinx"),
    (raw(old_mode="000000", status="A"), "sphinx-doc/sphinx"),
    (raw(new_mode="000000", status="D"), "sphinx-doc/sphinx"),
    (raw(new_mode="120000", status="T"), "sphinx-doc/sphinx"),
    (raw(old_mode="120000", status="T"), "sphinx-doc/sphinx"),
    (raw(path="nested/setup.py"), "sphinx-doc/sphinx"),
])
def test_unsafe_git_paths_types_or_repo_never_reach_exception(diff, repo):
    env = SimpleNamespace(execute=Mock(return_value={"returncode": 0, "output": diff}))
    with pytest.raises(run.RunError, match="changes .py files"):
        run.trim_exec_history(env, "base-sha", repo)
    assert env.execute.call_count == 1


def test_unreadable_base_setup_still_stops_before_hiding_history():
    env = SimpleNamespace(execute=Mock(side_effect=[
        {"returncode": 0, "output": raw()},
        {"returncode": 1, "output": "missing"},
        {"returncode": 0, "output": HEAD},
    ]))
    with pytest.raises(run.RunError, match="changes .py files"):
        run.trim_exec_history(env, "base-sha", "sphinx-doc/sphinx")
    assert env.execute.call_count == 3
