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
from .spade_data import get_ecoregion_layer


LAYER_NAME = "SPADE Environmental Similarity"


def render_similarity(reference, scores):
    """Create or update the SPADE similarity map."""

    project = QgsProject.instance()

    eco = get_ecoregion_layer()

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


def filter_similarity_map(matching_codes, enabled=True):
    """Filter the SPADE similarity map to matching ecoregions."""

    project = QgsProject.instance()

    matches = project.mapLayersByName("SPADE Environmental Similarity")

    if not matches:
        return

    layer = matches[0]

    if not enabled:
        layer.setSubsetString("")
        layer.triggerRepaint()
        return

    if not matching_codes:
        layer.setSubsetString('"eco_code" IS NULL')
        layer.triggerRepaint()
        return

    # Safely quote ecoregion codes for the filter expression.
    quoted = ["'" + code.replace("'", "''") + "'" for code in sorted(matching_codes)]

    expression = '"eco_code" IN (' + ", ".join(quoted) + ")"

    layer.setSubsetString(expression)
    layer.triggerRepaint()


"""
SPADE map display management.
"""

SIMILARITY_LAYER = "SPADE Environmental Similarity"
BASEMAP_LAYER = "OpenStreetMap"
ECOREGION_LAYER = "spade_ecoregions"


def get_layer(name):
    """Find a valid QGIS layer by name."""

    for layer in QgsProject.instance().mapLayersByName(name):
        if layer.isValid():
            return layer

    return None


def basemap_is_visible():
    """Check whether the OpenStreetMap basemap is visible."""

    project = QgsProject.instance()
    layer = get_layer(BASEMAP_LAYER)

    if layer is None:
        return False

    node = project.layerTreeRoot().findLayer(layer.id())

    return node is not None and node.isVisible()


def update_similarity_opacity():
    """Set similarity opacity according to basemap visibility."""

    layer = get_layer(SIMILARITY_LAYER)

    if layer is None:
        return

    opacity = 0.7 if basemap_is_visible() else 1.0

    layer.setOpacity(opacity)
    layer.triggerRepaint()


def update_ecoregion_visibility(filter_enabled):
    """Hide original ecoregions when filtering the similarity map."""

    project = QgsProject.instance()

    layer = get_layer(ECOREGION_LAYER)

    if layer is None:
        return

    node = project.layerTreeRoot().findLayer(layer.id())

    if node is not None:
        node.setItemVisibilityChecked(not filter_enabled)
