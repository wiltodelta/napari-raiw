import napari
import numpy as np
from napari.layers import Image
from napari.qt.threading import thread_worker
from napari.utils.colormaps import Colormap
from qtpy.QtCore import Qt
from qtpy.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from .core import analyze, snapshot


class SourceWidget(QWidget):
    def __init__(self, napari_viewer: napari.Viewer):
        super().__init__()
        self.viewer = napari_viewer
        layout = QVBoxLayout(self)
        self.run = QPushButton("Analyze active image")
        self.run.clicked.connect(self.start)
        layout.addWidget(self.run)
        self.status = QLabel(
            "Select a 2D, 8-bit image. First use may download model weights."
        )
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(4 * self.status.fontMetrics().lineSpacing())
        layout.addWidget(self.status)
        layout.addWidget(QLabel("Patch score"))
        legend = QLabel()
        legend.setFixedHeight(12)
        legend.setStyleSheet(
            "background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #30123b,stop:0.5 #ed5050,stop:1 #ffef70);"
        )
        layout.addWidget(legend)
        layout.addWidget(QLabel("0  Low                                High  1"))
        note = QLabel(
            "24 × 24 patches. Bright areas show stronger model signals. "
            "Transparent areas lack scores. This cannot verify origin, "
            "detect watermarks or trace exact edit boundaries."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()

    def start(self):
        layer = self.viewer.layers.selection.active
        if not isinstance(layer, Image):
            self.status.setText("Select one image layer.")
            return
        try:
            image = snapshot(layer)
        except (ValueError, TypeError, RuntimeError, OSError, MemoryError) as exc:
            self.failed(exc)
            return
        self.source = layer
        self.data = np.array(layer.data, copy=True)
        self.run.setEnabled(False)
        self.status.setText(f"Analyzing {layer.name} locally…")
        self.worker = thread_worker(analyze, ignore_errors=True)(image)
        self.worker.returned.connect(self.display)
        self.worker.errored.connect(self.failed)
        self.worker.finished.connect(self.finish)
        self.worker.start()

    def finish(self):
        self.run.setEnabled(True)
        self.source = self.data = self.worker = None

    def failed(self, exc):
        self.status.setText(f"Analysis failed. {exc}")

    def display(self, output):
        layer = self.source
        if layer not in self.viewer.layers or not np.array_equal(layer.data, self.data):
            self.status.setText("Source removed or changed. Run again.")
            return
        scores, label, probability = output
        palette = Colormap(
            ["transparent", "#30123b", "#ed5050", "#ffef70"],
            controls=[0, 0.5, 0.75, 1],
            name="RAIW",
        )
        try:
            self.viewer.add_image(
                scores,
                name=f"{layer.name} · RAIW",
                rgb=False,
                scale=layer.scale,
                translate=layer.translate,
                rotate=layer.rotate,
                shear=layer.shear,
                affine=layer.affine.affine_matrix.copy(),
                units=layer.units,
                opacity=0.55,
                blending="translucent",
                interpolation2d="nearest",
                colormap=palette,
                contrast_limits=(-1, 1),
                metadata={
                    "raiw_overlay": True,
                    "source_label": label,
                    "synthetic_probability": probability,
                },
            )
        except (ValueError, TypeError, RuntimeError, OSError, MemoryError) as exc:
            self.failed(exc)
            return
        self.status.setText(
            f"{layer.name}\nSource: {label}\nSynthetic score: {probability:.1%}"
        )
