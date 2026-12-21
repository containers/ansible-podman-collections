from __future__ import absolute_import, division, print_function

__metaclass__ = type

import pytest

from ansible_collections.containers.podman.plugins.module_utils.podman.podman_container_lib import (
    ARGUMENTS_SPEC_CONTAINER,
    PodmanManager,
)
from ansible_collections.containers.podman.plugins.module_utils.podman.quadlet import (
    ContainerQuadlet,
)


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
