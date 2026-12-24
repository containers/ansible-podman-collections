from __future__ import absolute_import, division, print_function

__metaclass__ = type

from unittest.mock import Mock

import pytest

from ansible_collections.containers.podman.plugins.modules.podman_network import (
    PodmanNetworkDiff,
    PodmanNetworkModuleParams,
)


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


def create_args(**params):
    params = dict({"name": "testnet", "driver": None, "macvlan": None, "opt": None}, **params)
    cmd = PodmanNetworkModuleParams("create", params, "5.0.0", Mock()).construct_command_from_params()
    return [i.decode() for i in cmd]


@pytest.mark.parametrize(
    "params, expected",
    [
        ({}, ["--driver", "macvlan", "--opt", "parent=eth0"]),
        ({"driver": "macvlan"}, ["--driver", "macvlan", "--opt", "parent=eth0"]),
        (
            {"opt": {"parent": "eth0", "mode": "private"}},
            ["--driver", "macvlan", "--opt", "parent=eth0", "--opt", "mode=private"],
        ),
    ],
)
def test_macvlan_uses_native_options(params, expected):
    # "podman network create --macvlan" was removed in podman 6.0
    args = create_args(macvlan="eth0", **params)
    assert "--macvlan" not in args
    assert sorted(args[2:]) == sorted(expected)
    assert args.count("--driver") == 1
    assert args.count("parent=eth0") == 1


def macvlan_diff(macvlan, driver, interface, version="5.0.0"):
    module = Mock()
    module.params = {"macvlan": macvlan, "driver": None}
    info = {"driver": driver, "network_interface": interface}
    diff = PodmanNetworkDiff(module, info, version)
    return diff.diffparam_macvlan()


@pytest.mark.parametrize(
    "macvlan, driver, interface, changed",
    [
        ("eth0", "macvlan", "eth0", False),
        ("eth1", "macvlan", "eth0", True),
        ("eth0", "bridge", "podman1", True),
        (None, "bridge", "podman1", False),
    ],
)
def test_macvlan_diff(macvlan, driver, interface, changed):
    assert macvlan_diff(macvlan, driver, interface) is changed
