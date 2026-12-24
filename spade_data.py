"""
SPADE data access and local configuration.
"""

from pathlib import Path

from qgis.core import QgsProject, QgsSettings, QgsVectorLayer

SETTINGS_KEY = "SPADE/data_directory"

ECOREGION_FILE = "spade_ecoregions.gpkg"
COMPONENT_FILE = "spade_similarity_components.parquet"

COUNTRY_FILE = "spade_ecoregion_countries.parquet"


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


def find_loaded_layer(name, expected_path=None):
    """Find a valid layer with the expected source file."""

    matches = QgsProject.instance().mapLayersByName(name)

    for layer in matches:
        if not layer.isValid():
            continue

        if expected_path is None:
            return layer

        # QGIS data sources may include provider options
        # after a pipe character.
        source = layer.source().split("|", 1)[0]

        try:
            actual = Path(source).resolve()
            expected = Path(expected_path).resolve()
        except (OSError, ValueError):
            continue

        if actual == expected:
            return layer

    return None


def load_layer(filename, name, required_fields):
    """Load a SPADE dataset or reuse its matching QGIS layer."""

    directory = get_data_directory()

    if directory is None:
        raise RuntimeError("SPADE data directory is not configured.")

    path = (directory / filename).resolve()

    if not path.is_file():
        raise RuntimeError(f"Missing SPADE dataset: {path}")

    project = QgsProject.instance()

    existing = find_loaded_layer(name, expected_path=path)

    if existing is not None:
        layer = existing
    else:
        layer = QgsVectorLayer(str(path), name, "ogr")

        if not layer.isValid():
            raise RuntimeError(f"Could not load SPADE dataset: {path}")

    available = {field.name() for field in layer.fields()}

    missing = set(required_fields) - available

    if missing:
        raise RuntimeError(f"Missing fields in {filename}: {sorted(missing)}")

    if existing is None:
        project.addMapLayer(layer)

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


def get_data_version():
    """Identify the configured SPADE data version."""

    directory = get_data_directory()

    if directory is None:
        return None

    name = directory.name

    if name.startswith("v") and name[1:2].isdigit():
        return name

    return "Local development data"


def get_country_layer():
    """Return the SPADE ecoregion-country crosswalk."""

    return load_layer(
        COUNTRY_FILE,
        "spade_ecoregion_countries",
        [
            "eco_code",
            "country_iso3",
            "country_name",
            "overlap_km2",
            "overlap_pct",
        ],
    )


def get_countries():
    """Return sorted country identifiers and names."""

    layer = get_country_layer()

    countries = {}

    for feature in layer.getFeatures():
        code = str(feature["country_iso3"])
        name = str(feature["country_name"])

        countries[code] = name

    return sorted(countries.items(), key=lambda x: x[1])


def get_ecoregion_countries():
    """Return country memberships indexed by ecoregion."""

    layer = get_country_layer()

    result = {}

    for feature in layer.getFeatures():
        eco_code = str(feature["eco_code"])

        result.setdefault(eco_code, []).append(
            {
                "iso3": str(feature["country_iso3"]),
                "name": str(feature["country_name"]),
                "overlap_pct": float(feature["overlap_pct"]),
            }
        )

    return result
