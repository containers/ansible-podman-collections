from __future__ import absolute_import, division, print_function

__metaclass__ = type

import pytest

from ansible_collections.containers.podman.plugins.module_utils.podman.common import (
    lower_keys,
    run_generate_systemd_command,
)


@pytest.mark.parametrize(
    "test_input, expected",
    [
        (["AAA", "BBB"], ["AAA", "BBB"]),
        ("AAQQ", "AAQQ"),
        (
            {"AAA": "AaaAa", "11": 22, "AbCdEf": None, "bbb": "aaaAA"},
            {"aaa": "AaaAa", "11": 22, "abcdef": None, "bbb": "aaaAA"},
        ),
    ],
)
def test_lower_keys(test_input, expected):
    print(lower_keys.__code__.co_filename)
    assert lower_keys(test_input) == expected


class _FakeModule:
    def __init__(self):
        self.params = {"debug": False}
        self.commands = []

    def run_command(self, command):
        self.commands.append(command)
        return 0, "{}", ""

    def fail_json(self, *args, **kwargs):
        raise AssertionError("fail_json called: %s %s" % (args, kwargs))


@pytest.mark.parametrize(
    "restart_policy, expected",
    [
        # Unquoted YAML `no` reaches the module as boolean False.
        (False, "no"),
        ("no", "no"),
        ("always", "always"),
    ],
)
def test_run_generate_systemd_command_restart_policy(restart_policy, expected):
    module = _FakeModule()
    module_params = {
        "executable": "podman",
        "debug": False,
        "generate_systemd": {"restart_policy": restart_policy},
    }
    run_generate_systemd_command(module, module_params, "ctr", "4.9.0")
    command = module.commands[0]
    assert "--restart-policy" in command
    assert command[command.index("--restart-policy") + 1] == expected


def test_run_generate_systemd_command_without_restart_policy():
    module = _FakeModule()
    module_params = {"executable": "podman", "debug": False, "generate_systemd": {}}
    run_generate_systemd_command(module, module_params, "ctr", "4.9.0")
    assert "--restart-policy" not in module.commands[0]
