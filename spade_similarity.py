"""
SPADE similarity calculations.

Combines precomputed environmental similarity components.
"""

from qgis.core import QgsProject


def calculate_similarity(reference, weights):
    """Calculate combined similarity for one reference ecoregion."""

    matches = QgsProject.instance().mapLayersByName("spade_similarity_components")

    if not matches:
        raise RuntimeError("SPADE similarity components are not loaded.")

    layer = matches[0]

    scores = {}
    counts = {}

    for feature in layer.getFeatures():
        if feature["reference_eco"] != reference:
            continue

        code = feature["comparison_eco"]
        component = feature["component"]

        if component not in weights:
            continue

        value = float(feature["similarity"])

        scores[code] = scores.get(code, 0) + (value * weights[component])

        counts[code] = counts.get(code, 0) + 1

    if not scores:
        raise RuntimeError(f"No similarity scores for reference {reference}")

    if any(count != 5 for count in counts.values()):
        raise RuntimeError("Incomplete similarity components.")

    return scores
