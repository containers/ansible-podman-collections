from __future__ import absolute_import, division, print_function

__metaclass__ = type

from unittest.mock import Mock

import pytest

from ansible_collections.containers.podman.plugins.modules import podman_container_exec


@pytest.mark.parametrize("rc, failed", [(0, False), (1, True)])
def test_exec_sets_failed_from_rc(monkeypatch, rc, failed):
    """A non-zero exit code must be reported as failed by the module itself."""
    module = Mock()
    module.params = {
        "name": "repro",
        "argv": ["sh", "-c", "exit {0}".format(rc)],
        "command": None,
        "detach": False,
        "env": None,
        "privileged": False,
        "tty": False,
        "user": None,
        "workdir": None,
        "executable": "podman",
    }
    monkeypatch.setattr(podman_container_exec, "run_podman_command", Mock(return_value=(rc, "", "")))

    result = podman_container_exec.run_container_exec(module)

    assert result["rc"] == rc
    assert result.get("failed", False) is failed
