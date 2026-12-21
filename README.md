# RAIW image source for napari

Inspect the spatial signal behind an AI image source classification. The plugin
adds a translucent layer above the original and reports the model's source label
and image-level synthetic score. An unknown label means the classifier abstained.

## Install locally

Use a Python 3.12 environment with napari and a Qt binding. For a fresh environment,
run these commands in the unpacked project directory.

```sh
python -m pip install PyQt6 .
npe2 validate napari-raiw
napari
```

Open an image and select **Plugins > RAIW image source > AI source heatmap**
(the single widget may appear directly in Plugins). Select one 2D uint8 grayscale,
RGB or opaque RGBA layer and click **Analyze active image**. Select the source
again to repeat. Each run creates a new layer. Adjust its opacity or toggle
visibility to compare with the original. Leave contrast limits unchanged to
preserve the legend. The plugin uses raw pixels, ignoring display adjustments.

## Read the map

Purple indicates a low patch score and yellow a high one. The grid has 24 × 24
cells. Scores are local model responses, not calibrated probabilities of editing.
Transparent areas have no score. The plugin reverses the padded resize and center
crop used by the pinned classifier. Very wide or tall images may lose coverage
at both ends. Check this geometry before upgrading the classifier.

The map cannot locate precise edit boundaries, prove authorship or verify
watermarks. Scientific imagery can differ substantially from training images.
Treat results as exploratory. The plugin makes a pixel snapshot and allocates
a full-size float overlay, so large images require additional memory.

## Privacy and tests

Inference uses the public `raiw_source_classify.classify_source` API locally.
No image or result is uploaded. First use may fetch model weights. For offline
use, set `RAIW_SOURCE_CLASSIFY_WEIGHTS` to the absolute path of the
[local v12 bundle](https://huggingface.co/wiltodelta/raiw-source-classify/tree/main)
(`multi-provider-source-v12.npz`) before starting napari.

After installing, run the tests against the installed package.

```sh
python -m pip install pytest
QT_QPA_PLATFORM=offscreen python -B -m pytest -q
```

The live test runs only with the weights variable set. It uses synthetic pixels.
The other tests cover input validation, spatial alignment and installed widget
discovery with simulated inference.
