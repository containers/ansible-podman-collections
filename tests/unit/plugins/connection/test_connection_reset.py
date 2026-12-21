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
