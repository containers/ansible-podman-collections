from __future__ import absolute_import, division, print_function

__metaclass__ = type

import importlib
from io import StringIO
from unittest.mock import patch

import pytest

from ansible.playbook.play_context import PlayContext


@pytest.mark.parametrize("plugin", ["podman", "buildah"])
def test_reset_is_noop_without_warning(plugin):
    """reset() must not fall back to ConnectionBase.reset(), which warns.

    wait_for_connection calls reset() before every attempt (issue #1088).
    """
    module = importlib.import_module("ansible_collections.containers.podman.plugins.connection." + plugin)
    conn = module.Connection(PlayContext(), StringIO())
    conn._connected = True
    conn._mount_point = "/var/lib/containers/storage/overlay/abc/merged/"

    with patch("ansible.plugins.connection.display.warning") as warning, patch.object(
        type(conn), "close"
    ) as close:
        conn.reset()

    warning.assert_not_called()
    close.assert_not_called()
    # State is kept so later file transfers can reuse the mount point
    assert conn._connected is True
    assert conn._mount_point == "/var/lib/containers/storage/overlay/abc/merged/"


@pytest.mark.parametrize(
    "executable, cmd",
    [
        ("/bin/sh", "echo a | tr a b"),
        ("/bin/bash", "wc -c /tmp/f | cut -d' ' -f1"),
        (None, "/bin/sh -c 'echo module'"),
    ],
)
def test_podman_exec_command_runs_through_shell(executable, cmd):
    """Raw commands are not wrapped by Ansible, so the shell must interpret them."""
    module = importlib.import_module("ansible_collections.containers.podman.plugins.connection.podman")
    conn = module.Connection(PlayContext(), StringIO())
    conn._play_context.executable = executable
    conn._connected = True
    conn._container_id = "ctr"

    with patch.object(type(conn), "_run_podman_command", return_value=(0, b"", b"")) as run, patch.object(
        type(conn), "get_option", return_value=None
    ):
        conn.exec_command(cmd)

    full_cmd = run.call_args.args[0]
    assert full_cmd[-4:] == ["ctr", executable or "/bin/sh", "-c", cmd]


@pytest.mark.parametrize(
    "executable, cmd",
    [
        ("/bin/sh", "echo a | tr a b"),
        ("/bin/bash", "wc -c /tmp/f | cut -d' ' -f1"),
        (None, "/bin/sh -c 'echo module'"),
    ],
)
def test_buildah_exec_command_runs_through_shell(executable, cmd):
    """Raw commands are not wrapped by Ansible, so the shell must interpret them."""
    module = importlib.import_module("ansible_collections.containers.podman.plugins.connection.buildah")
    conn = module.Connection(PlayContext(), StringIO())
    conn._play_context.executable = executable
    conn._connected = True
    conn._container_id = "ctr"

    with patch.object(type(conn), "_run_buildah_command", return_value=(0, b"", b"")) as run, patch.object(
        type(conn), "get_option", return_value=None
    ):
        conn.exec_command(cmd)

    full_cmd = run.call_args.args[0]
    assert full_cmd[-4:] == ["ctr", executable or "/bin/sh", "-c", cmd]
