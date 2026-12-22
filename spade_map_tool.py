"""
SPADE map-based reference ecoregion selection.
"""

from qgis.core import QgsCoordinateTransform, QgsGeometry, QgsPointXY, QgsProject

from qgis.gui import QgsMapToolEmitPoint
from qgis.PyQt.QtCore import pyqtSignal


class SpadeReferenceMapTool(QgsMapToolEmitPoint):
    """Identify a SPADE ecoregion by clicking the map."""

    referenceSelected = pyqtSignal(str)

    def __init__(self, canvas, ecoregion_layer):
        super().__init__(canvas)

        self.canvas = canvas
        self.ecoregion_layer = ecoregion_layer

        self.canvasClicked.connect(self.identify_ecoregion)

    def identify_ecoregion(self, point, button):
        """Find the ecoregion containing the clicked point."""

        layer = self.ecoregion_layer

        if not layer.isValid():
            return

        # Transform map coordinates into the layer CRS.
        transform = QgsCoordinateTransform(
            self.canvas.mapSettings().destinationCrs(),
            layer.crs(),
            QgsProject.instance(),
        )

        layer_point = transform.transform(point)

        point_geometry = QgsGeometry.fromPointXY(QgsPointXY(layer_point))

        # Only 170 ecoregions, so a direct search is fine.
        for feature in layer.getFeatures():
            if feature.geometry().intersects(point_geometry):
                code = str(feature["eco_code"])

                self.referenceSelected.emit(code)

                return
