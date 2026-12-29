"""
SPADE optional basemap support.
"""

from qgis.core import QgsProject, QgsRasterLayer


BASEMAP_NAME = "OpenStreetMap"


def add_osm_basemap():
    """Add OpenStreetMap as an XYZ tile layer."""

    project = QgsProject.instance()

    existing = project.mapLayersByName(BASEMAP_NAME)

    if existing:
        return existing[0]

    url = "type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png"

    layer = QgsRasterLayer(url, BASEMAP_NAME, "wms")

    if not layer.isValid():
        raise RuntimeError("Could not load OpenStreetMap basemap.")

    # Register the layer without automatically inserting it.
    project.addMapLayer(layer, False)

    # Insert it at the bottom of the layer tree.
    root = project.layerTreeRoot()
    root.addLayer(layer)

    return layer
