from __future__ import absolute_import, division, print_function

__metaclass__ = type

from unittest.mock import Mock

import pytest

from ansible_collections.containers.podman.plugins.module_utils.podman.common import (
    lower_keys,
    require_podman_version,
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


@pytest.mark.parametrize(
    "version_output, fails",
    [
        ("podman version 4.9.3", True),
        ("podman version 5.5.2", True),
        ("podman version 5.6.0", False),
        ("podman version 5.7.0-dev", False),
        ("podman version 6.3.0-dev", False),
    ],
)
def test_require_podman_version(version_output, fails):
    module = Mock()
    module.params = {"executable": "podman"}
    module.run_command.return_value = (0, version_output, "")
    require_podman_version(module, "5.6.0", "some_feature")
    assert module.fail_json.called is fails
    if fails:
        assert "some_feature requires Podman 5.6.0 or newer" in module.fail_json.call_args.kwargs["msg"]


def test_require_podman_version_unknown_version_does_not_fail():
    module = Mock()
    module.params = {"executable": "podman"}
    module.run_command.return_value = (127, "", "podman: not found")
    assert require_podman_version(module, "5.6.0", "some_feature") is None
    assert not module.fail_json.called
