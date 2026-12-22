"""
SPADE similarity map rendering.
"""

from qgis.core import (
    QgsProject,
    QgsVectorLayer,
    QgsFeature,
    QgsField,
    QgsWkbTypes,
    QgsGraduatedSymbolRenderer,
    QgsRendererRange,
    QgsFillSymbol,
)

from qgis.PyQt.QtCore import QVariant


def render_similarity(reference, scores):

    project = QgsProject.instance()

    matches = project.mapLayersByName("spade_ecoregions")

    if not matches:
        raise RuntimeError("SPADE ecoregions are not loaded.")

    eco = matches[0]

    geometry_type = QgsWkbTypes.displayString(QgsWkbTypes.flatType(eco.wkbType()))

    result = QgsVectorLayer(
        f"{geometry_type}?crs={eco.crs().authid()}",
        f"SPADE similarity - {reference}",
        "memory",
    )

    provider = result.dataProvider()

    provider.addAttributes(
        [QgsField("eco_code", QVariant.String), QgsField("similarity", QVariant.Double)]
    )

    result.updateFields()

    features = []

    for source in eco.getFeatures():
        code = source["eco_code"]

        if code not in scores:
            continue

        feature = QgsFeature(result.fields())

        feature.setGeometry(source.geometry())

        feature.setAttributes([code, scores[code]])

        features.append(feature)

    provider.addFeatures(features)
    result.updateExtents()

    # Fixed 0-1 similarity classes
    breaks = [
        (0.0, 0.2, "#f7fbff"),
        (0.2, 0.4, "#c6dbef"),
        (0.4, 0.6, "#6baed6"),
        (0.6, 0.8, "#2171b5"),
        (0.8, 1.0, "#08306b"),
    ]

    ranges = []

    for lower, upper, color in breaks:
        symbol = QgsFillSymbol.createSimple(
            {"color": color, "outline_color": "#555555", "outline_width": "0.1"}
        )

        ranges.append(
            QgsRendererRange(lower, upper, symbol, f"{lower:.1f} - {upper:.1f}")
        )

    result.setRenderer(QgsGraduatedSymbolRenderer("similarity", ranges))

    project.addMapLayer(result)

    return result
