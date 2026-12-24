from __future__ import absolute_import, division, print_function

__metaclass__ = type

from unittest.mock import Mock

import pytest

from ansible_collections.containers.podman.plugins.modules.podman_tag import create_full_qualified_image_name, tag


@pytest.mark.parametrize(
    "test_input, expected",
    [
        ("alpine", "localhost/alpine:latest"),
        ("alpine:3.19", "localhost/alpine:3.19"),
        ("docker.io/library/alpine", "docker.io/library/alpine:latest"),
        ("docker.io/alpine", "docker.io/library/alpine:latest"),
        ("docker.io/alpine@sha256:1234567890abcdef", "docker.io/library/alpine@sha256:1234567890abcdef"),
    ],
)
def test_create_full_qualified_image_name(test_input, expected):
    print(create_full_qualified_image_name.__code__.co_filename)
    assert create_full_qualified_image_name(test_input) == expected


def test_tag_fails_when_source_image_not_resolvable():
    """A dangling/missing source image must fail instead of silently no-op'ing."""
    module = Mock()
    module.params = {
        "image": "quay.io/example/missing:latest",
        "target_names": ["localhost/missing"],
    }
    module.check_mode = False
    # Defensive: an empty id from podman must also be treated as missing.
    module.run_command.return_value = (0, "", "")

    tag(module, "podman")

    assert module.fail_json.called
    assert "image not known" in module.fail_json.call_args.kwargs["msg"]
    module.run_command.assert_called_once()


def make_tag_module(ids):
    """Mock module whose "podman image inspect --format {{.Id}} <name>" returns ids[name]."""
    module = Mock()
    module.params = {"image": "docker.io/library/alpine", "target_names": ["openjdk8", "jdk8"]}
    module.check_mode = False

    def run_command(cmd):
        if cmd[1:3] == ["image", "inspect"]:
            name = cmd[-1]
            return (0, ids[name] + "\n", "") if name in ids else (125, "", "image not known")
        return (0, "", "")

    module.run_command.side_effect = run_command
    return module


def test_tag_is_idempotent_when_targets_point_to_source():
    # Other tags of the same repository (e.g. alpine:3.19) must not matter:
    # every name is resolved to exactly one image id.
    module = make_tag_module({"docker.io/library/alpine": "sha256:aaa", "openjdk8": "sha256:aaa", "jdk8": "sha256:aaa"})
    changed, out, err = tag(module, "podman")
    assert changed is False
    assert not any(c.args[0][1] == "tag" for c in module.run_command.call_args_list)


def test_tag_changes_when_a_target_is_missing_or_different():
    module = make_tag_module({"docker.io/library/alpine": "sha256:aaa", "openjdk8": "sha256:bbb"})
    changed, out, err = tag(module, "podman")
    assert changed is True
    assert ["podman", "tag", "docker.io/library/alpine", "openjdk8", "jdk8"] in [
        c.args[0] for c in module.run_command.call_args_list
    ]
