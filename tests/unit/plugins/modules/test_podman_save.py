from __future__ import absolute_import, division, print_function

__metaclass__ = type

from unittest.mock import Mock

import pytest

from ansible_collections.containers.podman.plugins.modules.podman_save import save


def make_module(dest, force, check_mode=False):
    module = Mock()
    module.params = {
        "image": ["registry.k8s.io/pause"],
        "dest": str(dest),
        "force": force,
        "compress": None,
        "format": None,
        "multi_image_archive": None,
    }
    module.check_mode = check_mode
    module.run_command.return_value = (0, "", "")
    return module


@pytest.mark.parametrize("check_mode", [False, True])
def test_existing_dest_without_force_is_kept(tmp_path, check_mode):
    # podman save fails on an existing docker-archive, so it must not run at all
    dest = tmp_path / "image.tar"
    dest.write_text("existing")
    module = make_module(dest, force=False, check_mode=check_mode)
    assert save(module, "podman") == (False, "", "")
    assert not module.run_command.called
    assert dest.read_text() == "existing"


def test_missing_dest_without_force_is_saved(tmp_path):
    module = make_module(tmp_path / "image.tar", force=False)
    changed, out, err = save(module, "podman")
    assert changed is True
    module.run_command.assert_called_once()


def test_existing_dest_with_force_is_replaced(tmp_path):
    dest = tmp_path / "image.tar"
    dest.write_text("existing")
    module = make_module(dest, force=True)
    changed, out, err = save(module, "podman")
    assert changed is True
    assert not dest.exists()
    module.run_command.assert_called_once()
