"""
SPADE site location marker.
"""

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsPointXY,
    QgsProject,
)

from qgis.gui import QgsVertexMarker
from qgis.PyQt.QtGui import QColor


class SpadeSiteMarker:
    def __init__(self, canvas):
        self.canvas = canvas
        self.marker = None

    def show(self, longitude, latitude):
        """Display a site marker from WGS84 coordinates."""

        self.clear()

        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:4326"),
            self.canvas.mapSettings().destinationCrs(),
            QgsProject.instance(),
        )

        point = transform.transform(QgsPointXY(longitude, latitude))

        self.marker = QgsVertexMarker(self.canvas)

        self.marker.setCenter(point)
        self.marker.setColor(QColor("#E53935"))
        self.marker.setIconSize(18)
        self.marker.setPenWidth(3)

        self.marker.show()

    def clear(self):
        """Remove the previous marker."""

        if self.marker is not None:
            self.canvas.scene().removeItem(self.marker)
            self.marker = None
