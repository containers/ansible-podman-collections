from __future__ import absolute_import, division, print_function

__metaclass__ = type

import copy
import os

import pytest

from ansible_collections.containers.podman.plugins.module_utils.podman.podman_container_lib import (
    ARGUMENTS_SPEC_CONTAINER,
    PodmanManager,
)
from ansible_collections.containers.podman.plugins.module_utils.podman.quadlet import (
    ContainerQuadlet,
    NetworkQuadlet,
)
from ansible_collections.containers.podman.plugins.modules.podman_containers import combine


def container_params(**overrides):
    params = {key: spec.get("default") for key, spec in ARGUMENTS_SPEC_CONTAINER.items()}
    params.update({"name": "testcont", "image": "testimage", "state": "quadlet"})
    params.update(overrides)
    return params


@pytest.mark.parametrize(
    "option, flag",
    [
        ("http_proxy", "--http-proxy"),
        ("sig_proxy", "--sig-proxy"),
        ("tls_verify", "--tls-verify"),
    ],
)
@pytest.mark.parametrize("value", [True, False])
def test_container_quadlet_bool_podman_args(option, flag, value):
    quadlet = ContainerQuadlet(container_params(**{option: value}))
    content = quadlet.create_quadlet_content()
    assert "PodmanArgs=%s=%s\n" % (flag, str(value).lower()) in content


@pytest.mark.parametrize("option, flag", [("http_proxy", "--http-proxy"), ("sig_proxy", "--sig-proxy")])
def test_container_quadlet_bool_podman_args_unset(option, flag):
    quadlet = ContainerQuadlet(container_params())
    assert flag not in quadlet.create_quadlet_content()


class FakeModule:
    """Minimal stand-in for AnsibleModule; params mimic the calling module's own argument spec."""

    check_mode = False

    def __init__(self, params):
        self.params = params

    def fail_json(self, **kwargs):
        raise AssertionError(kwargs)

    def set_mode_if_different(self, path, mode, changed, diff=None):
        return False


def make_quadlet_file(module_params, outer_params, tmp_path):
    manager = PodmanManager.__new__(PodmanManager)
    manager.module = FakeModule(outer_params)
    manager.module_params = module_params
    manager.results = {}
    manager.make_quadlet()
    return sorted(p.name for p in tmp_path.iterdir())


def test_podman_container_quadlet_filename(tmp_path):
    # podman_container: module.params and the per-container options are the same dict
    params = container_params(quadlet_dir=str(tmp_path), quadlet_filename="custom")
    assert make_quadlet_file(params, params, tmp_path) == ["custom.container"]


def test_podman_containers_quadlet_filename(tmp_path):
    # podman_containers: module.params only holds "containers"/"debug"
    params = container_params(quadlet_dir=str(tmp_path), quadlet_filename="custom")
    outer = {"containers": [params], "debug": False}
    assert make_quadlet_file(params, outer, tmp_path) == ["custom.container"]


def run_containers_quadlet(params, outer, tmp_path):
    """Mimic podman_containers main() for a single container: execute, then combine."""
    manager = PodmanManager.__new__(PodmanManager)
    manager.module = FakeModule(outer)
    manager.module_params = params
    manager.results = {"changed": False, "actions": [], "container": {}}
    manager.make_quadlet()
    return manager.results


def test_podman_containers_combine_quadlet_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(os, "geteuid", lambda: 1000, raising=False)
    params = container_params(quadlet_dir=str(tmp_path), quadlet_filename="custom")
    outer = {"containers": [params], "debug": False}

    first = combine([run_containers_quadlet(params, outer, tmp_path)], [params["name"]])
    assert first["changed"] is True
    assert first["containers"] == []
    assert "testcont:" in first["diff"]["after"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["custom.container"]

    second = combine([run_containers_quadlet(params, outer, tmp_path)], [params["name"]])
    assert second["changed"] is False
    assert "diff" not in second


def test_podman_containers_combine_quadlet_without_names(tmp_path, monkeypatch):
    # combine() must not crash on a quadlet result (empty "container") even without explicit names
    monkeypatch.setattr(os, "geteuid", lambda: 1000, raising=False)
    params = container_params(quadlet_dir=str(tmp_path), quadlet_filename="custom")
    outer = {"containers": [params], "debug": False}
    result = combine([run_containers_quadlet(params, outer, tmp_path)])
    assert result["changed"] is True
    assert "diff" in result


def test_combine_skips_empty_diff():
    result = combine([{"changed": False, "diff": {}}], ["c1"])
    assert "diff" not in result


def test_combine_podman_container_diff_keeps_container_name():
    diff = {"before": "a", "after": "b"}
    result = combine([{"changed": True, "container": {"Name": "c1"}, "diff": diff}], ["other"])
    assert result["diff"] == {"before": "c1: a\n", "after": "c1: b\n"}


def test_quadlet_dir_expands_user(tmp_path, monkeypatch):
    monkeypatch.setattr(os, "geteuid", lambda: 1000, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    params = container_params(quadlet_dir="~/q", quadlet_filename="custom")
    outer = {"containers": [params], "debug": False}
    run_containers_quadlet(params, outer, tmp_path)
    assert (tmp_path / "q" / "custom.container").exists()


def network_content(**overrides):
    params = dict.fromkeys(["debug", "driver", "label", "macvlan", "net_config", "opt", "quadlet_options", "route"])
    params.update({"name": "testnet"})
    params.update(overrides)
    return NetworkQuadlet(params).create_quadlet_content()


def test_network_quadlet_net_config():
    content = network_content(
        net_config=[
            {"subnet": "10.90.0.0/24", "gateway": "10.90.0.1", "ip_range": "10.90.0.128/25"},
            {"subnet": "fd00:90::/64", "gateway": "fd00:90::1", "ip_range": None},
        ]
    )
    assert content.splitlines() == [
        "[Network]",
        "NetworkName=testnet",
        "Gateway=10.90.0.1",
        "Gateway=fd00:90::1",
        "Subnet=10.90.0.0/24",
        "Subnet=fd00:90::/64",
        "IPRange=10.90.0.128/25",
    ]


def test_network_quadlet_ip_range_stays_with_its_subnet():
    params = dict.fromkeys(["debug", "label", "macvlan", "opt", "quadlet_options", "route", "subnet"])
    params.update(
        name="testnet",
        net_config=[
            {"subnet": "10.1.0.0/24", "gateway": "10.1.0.1", "ip_range": None},
            {"subnet": "10.2.0.0/24", "gateway": "10.2.0.1", "ip_range": "10.2.0.128/25"},
        ],
    )
    before = copy.deepcopy(params)
    assert NetworkQuadlet(params).create_quadlet_content().splitlines() == [
        "[Network]",
        "NetworkName=testnet",
        "Gateway=10.2.0.1",
        "Gateway=10.1.0.1",
        "Subnet=10.2.0.0/24",
        "Subnet=10.1.0.0/24",
        "IPRange=10.2.0.128/25",
    ]
    assert params == before


def test_network_quadlet_macvlan_keeps_other_options():
    content = network_content(macvlan="eth0", opt={"mtu": 1400, "parent": None})
    assert "Driver=macvlan" in content.splitlines()
    assert "Options=mtu=1400" in content.splitlines()
    assert "Options=parent=eth0" in content.splitlines()


@pytest.mark.parametrize(
    "option, value, lines",
    [
        ("macvlan", "eth0", ["Driver=macvlan", "Options=parent=eth0"]),
        (
            "route",
            ["10.1.0.0/16,10.90.0.2", "10.2.0.0/16,10.90.0.2,50"],
            ["PodmanArgs=--route 10.1.0.0/16,10.90.0.2", "PodmanArgs=--route 10.2.0.0/16,10.90.0.2,50"],
        ),
        ("debug", True, ["GlobalArgs=--log-level debug"]),
    ],
)
def test_network_quadlet_args(option, value, lines):
    content = network_content(**{option: value})
    assert content.splitlines() == ["[Network]", "NetworkName=testnet"] + lines
