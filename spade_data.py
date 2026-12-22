"""
SPADE data access helpers.

Uses QGIS's existing vector data providers.
No additional Python packages required.
"""

from qgis.core import QgsProject


def get_ecoregion_layer():
    """Find the loaded SPADE ecoregion layer."""

    matches = QgsProject.instance().mapLayersByName("spade_ecoregions")

    if not matches:
        raise RuntimeError("SPADE ecoregions are not loaded in QGIS.")

    layer = matches[0]

    if not layer.isValid():
        raise RuntimeError("SPADE ecoregion layer is invalid.")

    if layer.fields().indexFromName("eco_code") < 0:
        raise RuntimeError("SPADE ecoregion layer lacks eco_code.")

    return layer


def get_reference_codes():
    """Return sorted unique ecoregion identifiers."""

    layer = get_ecoregion_layer()

    return sorted({str(feature["eco_code"]) for feature in layer.getFeatures()})
