from __future__ import absolute_import, division, print_function

__metaclass__ = type

from unittest.mock import Mock

import pytest

from ansible_collections.containers.podman.plugins.modules.podman_network import PodmanNetworkDiff


def opt_diff(driver, stored_options, opt):
    module = Mock()
    module.params = {"driver": driver, "opt": opt}
    info = {"driver": driver, "network_interface": "eth0", "options": stored_options}
    diff = PodmanNetworkDiff(module, info, "5.0.0")
    return diff.diffparam_opt(), diff.diff


@pytest.mark.parametrize("driver, mode", [("ipvlan", "l2"), ("macvlan", "bridge")])
def test_default_mode_given_explicitly_is_not_a_change(driver, mode):
    # Podman leaves "mode" out of the inspect options when it was not set.
    changed, diff = opt_diff(driver, {}, {"parent": "eth0", "mode": mode})
    assert changed is False
    assert diff == {"before": {}, "after": {}}


@pytest.mark.parametrize("driver, mode", [("ipvlan", "l3"), ("ipvlan", "l3s"), ("macvlan", "private")])
def test_non_default_mode_on_network_without_mode_is_a_change(driver, mode):
    changed, diff = opt_diff(driver, {}, {"parent": "eth0", "mode": mode})
    assert changed is True
    assert diff["after"] == {"opt": {"mode": mode}}


@pytest.mark.parametrize("stored, wanted, changed", [("l2", "l2", False), ("l3", "l3", False), ("l3", "l2", True)])
def test_stored_mode_is_compared(stored, wanted, changed):
    assert opt_diff("ipvlan", {"mode": stored}, {"parent": "eth0", "mode": wanted})[0] is changed


def test_bridge_mode_has_no_default():
    changed, diff = opt_diff("bridge", {}, {"mode": "unmanaged"})
    assert changed is True
    assert diff["before"] == {"opt": {"mode": None}}
