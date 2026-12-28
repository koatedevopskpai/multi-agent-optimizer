"""Naming contract for LLM tools.

Tool names are prompt surface and observability contract: they must use
snake_case verb_noun form, be unique, and come with a description that says
when to use the tool and whether it has side effects.
"""
from __future__ import annotations

import re

from delivery_recovery.workflow.tools import TOOL_SPECS

NAME = re.compile(r"^[a-z][a-z0-9_]{2,63}$")
BANNED = {"get", "search", "run", "process", "handle", "execute", "update", "tool", "call_api"}
VERBS = (
    "get_", "read_", "search_", "find_", "list_", "compare_", "explain_", "check_",
    "draft_", "create_", "approve_", "escalate_", "send_", "validate_",
)


def test_tool_names_follow_convention():
    names = [spec.name for spec in TOOL_SPECS.values()]
    assert len(names) == len(set(names))
    assert set(TOOL_SPECS) == set(names)
    for name in names:
        assert NAME.match(name), name
        assert name not in BANNED, name
        assert name.startswith(VERBS), name


def test_every_tool_has_usage_description_and_read_only_flag():
    for spec in TOOL_SPECS.values():
        assert len(spec.description) >= 40, spec.name
        assert "Read-only." in spec.description, spec.name
        assert "Use " in spec.description, spec.name
        assert spec.read_only is True, spec.name
        assert spec.arguments_model is not None, spec.name
