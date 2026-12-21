import os
import time

import numpy as np
import pytest
from napari.components import ViewerModel
from npe2 import PluginManifest
from qtpy.QtWidgets import QApplication

from napari_raiw.core import project, snapshot


def test_geometry():
    grid = np.arange(576, dtype=np.float32).reshape(24, 24) / 576
    wide = project(grid, (768, 384))
    assert wide[0, 0] == grid[6, 0]
    assert wide[-1, -1] == grid[17, 23]
    tall = project(grid, (240, 1200))
    assert tall[0, 120] == -1
    assert tall[320, 125] == grid[0, 12]
    with pytest.raises(ValueError):
        project(None, (100, 100))


def test_inputs():
    viewer = ViewerModel()
    layer = viewer.add_image(np.zeros((32, 32), dtype=np.float32))
    with pytest.raises(ValueError, match="8-bit"):
        snapshot(layer)
    layer = viewer.add_image(np.zeros((32, 32, 4), dtype=np.uint8), rgb=True)
    with pytest.raises(ValueError, match="transparency"):
        snapshot(layer)


@pytest.mark.parametrize("live", [False, True])
@pytest.mark.parametrize("edit", [False, True])
def test_installed_widget(live, monkeypatch, edit):
    if live and not os.getenv("RAIW_SOURCE_CLASSIFY_WEIGHTS"):
        pytest.skip("Set RAIW_SOURCE_CLASSIFY_WEIGHTS for local model inference")
    app = QApplication.instance() or QApplication([])
    manifest = PluginManifest.from_distribution("napari-raiw")
    command = manifest.contributions.commands[0]
    from npe2.manifest.utils import import_python_name

    widget_type = import_python_name(command.python_name)
    if not live:
        monkeypatch.setattr(
            "napari_raiw.widget.analyze",
            lambda im: (np.ones((im.height, im.width), dtype="f"), "demo", 0.8),
        )
    viewer = ViewerModel()
    widget = widget_type(viewer)
    widget.resize(270, 320)
    widget.show()
    widget.run.click()
    assert "Select" in widget.status.text()
    data = np.random.default_rng(42).integers(0, 256, (384, 768, 3), dtype=np.uint8)
    original = data.copy()
    layer = viewer.add_image(
        data, name="Sample", scale=(2, 3), translate=(7, 9), rotate=15
    )
    widget.run.click()
    if edit:
        layer.data[0, 0, 0] ^= 1
    deadline = time.monotonic() + 40
    while not widget.run.isEnabled() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    if edit:
        assert len(viewer.layers) == 1, widget.status.text()
        widget.close()
        return
    assert len(viewer.layers) == 2, widget.status.text()
    overlay = viewer.layers[-1]
    assert overlay.data.shape == data.shape[:2]
    np.testing.assert_allclose(
        overlay.data_to_world((12, 37)), layer.data_to_world((12, 37))
    )
    np.testing.assert_array_equal(data, original)
    assert overlay.colormap.map([0])[0, 3] == 0
    assert "Synthetic score" in widget.status.text()
    if live and os.getenv("RAIW_CAPTURE"):
        app.processEvents()
        widget.grab().save(os.environ["RAIW_CAPTURE"])
    widget.close()
