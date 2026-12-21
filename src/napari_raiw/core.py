"""Local inference and inverse mapping for the v12 spatial head."""

import numpy as np
from PIL import Image


def snapshot(layer):
    if layer.multiscale or layer.ndim != 2 or layer.metadata.get("raiw_overlay"):
        raise ValueError("Select a single 2D source image.")
    data = np.asarray(layer.data)
    if data.dtype != np.uint8:
        raise ValueError(
            "Use an 8-bit image. Display contrast does not change the input."
        )
    if layer.rgb and data.shape[-1] == 4:
        if np.any(data[..., 3] != 255):
            raise ValueError("Flatten transparency against a background first.")
        data = data[..., :3]
    image = Image.fromarray(data)
    return image if image.mode == "RGB" else image.convert("RGB")


def project(grid, size):
    """Map source pixel centers to v12 patches, reserving -1 for missing data."""
    scores = np.asarray(grid, dtype=np.float32)
    if scores.shape != (24, 24) or not np.all((scores >= 0) & (scores <= 1)):
        raise ValueError("The classifier returned no usable 24 × 24 heatmap.")
    w, h = size
    # Match the pinned model's center crop and 384-pixel padded canvas.
    cw, ch = w, h
    if w > h * 2.333333:
        cw = max(384, round(h * 2.333333))
    elif h > w * 2.333333:
        ch = max(384, round(w * 2.333333))
    scale = 384 / max(cw, ch)

    def axis(length, crop):
        resized = max(16, min(384, round(crop * scale)))
        pad = (384 - resized) // 2
        pos = np.arange(length) - (length - crop) // 2 + 0.5
        index = np.floor((pos * resized / crop + pad) / 16).astype(int)
        center = index * 16 + 8
        valid = (pos >= 0) & (pos < crop) & (center >= pad) & (center <= pad + resized)
        return np.where(valid, index, 24)

    return np.pad(scores, ((0, 1), (0, 1)), constant_values=-1)[
        np.ix_(axis(h, ch), axis(w, cw))
    ]


def analyze(image):
    from raiw_source_classify import classify_source

    result = classify_source(image, return_heatmap=True)
    return (
        project(result.patch_heatmap, image.size),
        result.label,
        result.synthetic_probability,
    )
