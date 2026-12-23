"""
SPADE data access and local configuration.
"""

from pathlib import Path

from qgis.core import QgsProject, QgsSettings, QgsVectorLayer

SETTINGS_KEY = "SPADE/data_directory"

ECOREGION_FILE = "spade_ecoregions.gpkg"
COMPONENT_FILE = "spade_similarity_components.parquet"


def get_data_directory():
    """Return the configured SPADE data directory."""

    value = QgsSettings().value(SETTINGS_KEY, "", type=str)

    if not value:
        return None

    path = Path(value)

    return path if path.is_dir() else None


def set_data_directory(directory):
    """Store the SPADE data directory."""

    path = Path(directory).expanduser().resolve()

    if not path.is_dir():
        raise RuntimeError(f"Directory does not exist: {path}")

    QgsSettings().setValue(SETTINGS_KEY, str(path))


def find_loaded_layer(name):
    """Find an existing valid QGIS layer."""

    matches = QgsProject.instance().mapLayersByName(name)

    for layer in matches:
        if layer.isValid():
            return layer

    return None


def load_layer(filename, name, required_fields):
    """Load a SPADE dataset or reuse an existing layer."""

    existing = find_loaded_layer(name)

    if existing is not None:
        return existing

    directory = get_data_directory()

    if directory is None:
        raise RuntimeError("SPADE data directory is not configured.")

    path = directory / filename

    if not path.is_file():
        raise RuntimeError(f"Missing SPADE dataset: {path}")

    layer = QgsVectorLayer(str(path), name, "ogr")

    if not layer.isValid():
        raise RuntimeError(f"Could not load SPADE dataset: {path}")

    available = {field.name() for field in layer.fields()}

    missing = set(required_fields) - available

    if missing:
        raise RuntimeError(f"Missing fields in {filename}: {sorted(missing)}")

    QgsProject.instance().addMapLayer(layer)

    return layer


def get_ecoregion_layer():
    """Return the SPADE ecoregion geometry layer."""

    return load_layer(ECOREGION_FILE, "spade_ecoregions", ["eco_code"])


def get_component_layer():
    """Return the SPADE similarity component table."""

    return load_layer(
        COMPONENT_FILE,
        "spade_similarity_components",
        ["reference_eco", "comparison_eco", "component", "similarity"],
    )


def get_reference_codes():
    """Return the available ecoregion identifiers."""

    layer = get_ecoregion_layer()

    return sorted({str(feature["eco_code"]) for feature in layer.getFeatures()})
