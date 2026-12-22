"""
SPADE similarity map rendering.

Creates or updates a single QGIS memory layer and
highlights the selected reference ecoregion.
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
    QgsRuleBasedRenderer,
)

from qgis.PyQt.QtCore import QVariant


LAYER_NAME = "SPADE Environmental Similarity"


def render_similarity(reference, scores):
    """Create or update the SPADE similarity map."""

    project = QgsProject.instance()

    matches = project.mapLayersByName("spade_ecoregions")

    if not matches:
        raise RuntimeError("SPADE ecoregions are not loaded.")

    eco = matches[0]

    # Remove the previous SPADE result layer.
    # This prevents accumulating duplicate layers.
    for layer in project.mapLayersByName(LAYER_NAME):
        project.removeMapLayer(layer.id())

    geometry_type = QgsWkbTypes.displayString(QgsWkbTypes.flatType(eco.wkbType()))

    result = QgsVectorLayer(
        f"{geometry_type}?crs={eco.crs().authid()}", LAYER_NAME, "memory"
    )

    provider = result.dataProvider()

    provider.addAttributes(
        [
            QgsField("eco_code", QVariant.String),
            QgsField("similarity", QVariant.Double),
            QgsField("is_reference", QVariant.Int),
        ]
    )

    result.updateFields()

    features = []

    for source in eco.getFeatures():
        code = source["eco_code"]

        if code not in scores:
            continue

        feature = QgsFeature(result.fields())
        feature.setGeometry(source.geometry())

        feature.setAttributes([code, scores[code], 1 if code == reference else 0])

        features.append(feature)

    provider.addFeatures(features)
    result.updateExtents()

    # --------------------------------------
    # Rule-based renderer
    # --------------------------------------

    root = QgsRuleBasedRenderer.Rule(None)

    breaks = [
        (0.0, 0.2, "#f7fbff"),
        (0.2, 0.4, "#c6dbef"),
        (0.4, 0.6, "#6baed6"),
        (0.6, 0.8, "#2171b5"),
        (0.8, 1.0, "#08306b"),
    ]

    for lower, upper, color in breaks:
        symbol = QgsFillSymbol.createSimple(
            {"color": color, "outline_color": "#666666", "outline_width": "0.1"}
        )

        rule = QgsRuleBasedRenderer.Rule(symbol)

        rule.setLabel(f"{lower:.1f} - {upper:.1f}")

        rule.setFilterExpression(
            f'"similarity" >= {lower} '
            f'AND "similarity" <= {upper} '
            f'AND "is_reference" = 0'
        )

        root.appendChild(rule)

    # --------------------------------------
    # Highlight reference ecoregion
    # --------------------------------------

    reference_symbol = QgsFillSymbol.createSimple(
        {"color": "#FFD700", "outline_color": "#FF0000", "outline_width": "0.8"}
    )

    reference_rule = QgsRuleBasedRenderer.Rule(reference_symbol)

    reference_rule.setLabel(f"Reference: {reference}")

    reference_rule.setFilterExpression('"is_reference" = 1')

    root.appendChild(reference_rule)

    result.setRenderer(QgsRuleBasedRenderer(root))

    project.addMapLayer(result)

    return result
