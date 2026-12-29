"""
SPADE QGIS Dock Widget

Environmental similarity explorer for terrestrial ecoregions.

Copyright (C) 2026 Rémi Daigle
License: GPL-2.0-or-later
"""

from qgis.PyQt import QtGui, QtWidgets
from qgis.PyQt.QtCore import pyqtSignal, Qt
from .spade_similarity import calculate_similarity
from .spade_renderer import render_similarity
from .spade_download import VERSION
import csv
import io


class SpadeQGISDockWidget(QtWidgets.QDockWidget):
    """SPADE environmental similarity interface."""

    closingPlugin = pyqtSignal()
    siteLocated = pyqtSignal(float, float)

    comparisonSelected = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        # Cache the latest calculated similarity scores.
        self.currentScores = None
        self.basemapVisibilityConnected = False

        self.setWindowTitle("SPADE")

        self.setFeatures(
            QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetClosable
            | QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetFloatable
        )

        self.setMinimumWidth(280)

        # =====================================
        # Main container
        # =====================================

        container = QtWidgets.QWidget()
        self.setWidget(container)

        main_layout = QtWidgets.QVBoxLayout(container)
        main_layout.setContentsMargins(6, 6, 6, 6)

        # Header
        title = QtWidgets.QLabel("SPADE Environmental Similarity")

        font = title.font()
        font.setBold(True)
        font.setPointSize(11)
        title.setFont(font)

        main_layout.addWidget(title)

        # =====================================
        # Tabs
        # =====================================

        self.tabs = QtWidgets.QTabWidget()

        main_layout.addWidget(self.tabs, stretch=1)

        # =====================================
        # TAB 1: SIMILARITY
        # =====================================

        similarity_tab = QtWidgets.QWidget()

        similarity_layout = QtWidgets.QVBoxLayout(similarity_tab)

        # Reference selection
        reference_group = QtWidgets.QGroupBox("Reference ecoregion")

        reference_layout = QtWidgets.QVBoxLayout(reference_group)

        self.referenceComboBox = QtWidgets.QComboBox()

        reference_layout.addWidget(self.referenceComboBox)

        self.selectMapButton = QtWidgets.QPushButton("Select reference from map")

        reference_layout.addWidget(self.selectMapButton)

        # Coordinate-based site selection
        coordinate_group = QtWidgets.QGroupBox("Locate site by coordinates")

        coordinate_layout = QtWidgets.QFormLayout(coordinate_group)

        self.latitudeEdit = QtWidgets.QLineEdit()
        self.latitudeEdit.setPlaceholderText("44.6820 or 44°40'55.2\"N")

        self.longitudeEdit = QtWidgets.QLineEdit()
        self.longitudeEdit.setPlaceholderText("-63.6120 or 63°36'43.2\"W")

        coordinate_layout.addRow("Latitude", self.latitudeEdit)

        coordinate_layout.addRow("Longitude", self.longitudeEdit)

        self.locateButton = QtWidgets.QPushButton("Locate site")

        coordinate_layout.addRow(self.locateButton)

        similarity_layout.addWidget(coordinate_group)

        similarity_layout.addWidget(reference_group)

        # =====================================
        # TAB: WEIGHTS
        # =====================================

        weights_tab = QtWidgets.QWidget()
        weights_tab_layout = QtWidgets.QVBoxLayout(weights_tab)

        # Environmental weights
        weights_group = QtWidgets.QGroupBox("Environmental weights")

        weights_layout = QtWidgets.QFormLayout(weights_group)

        self.weightControls = {}

        variables = {
            "TEMP": "Temperature",
            "PREC": "Precipitation",
            "OC": "Organic carbon",
            "PH": "Soil pH",
            "TX": "Soil texture",
        }

        for code, label in variables.items():
            spin = QtWidgets.QDoubleSpinBox()

            spin.setRange(0, 100)
            spin.setDecimals(0)
            spin.setSingleStep(5)
            spin.setSuffix(" %")
            spin.setValue(20)

            spin.valueChanged.connect(self.updateWeightTotal)

            weights_layout.addRow(label, spin)

            self.weightControls[code] = spin

        weights_tab_layout.addWidget(weights_group)

        # Total weight
        self.totalWeightLabel = QtWidgets.QLabel()

        weights_tab_layout.addWidget(self.totalWeightLabel)

        # Apply and Reset
        # Apply stays on the Similarity tab.
        self.applyButton = QtWidgets.QPushButton("Apply similarity")

        similarity_layout.addWidget(self.applyButton)

        # Reset moves to the Weights tab.
        self.resetButton = QtWidgets.QPushButton("Reset weights")

        weights_tab_layout.addWidget(self.resetButton)
        weights_tab_layout.addStretch()

        similarity_layout.addStretch()

        self.tabs.addTab(similarity_tab, "Similarity")
        self.tabs.addTab(weights_tab, "Weights")

        # =====================================
        # TAB 2: RESULTS
        # =====================================

        results_tab = QtWidgets.QWidget()

        results_layout = QtWidgets.QVBoxLayout(results_tab)

        # Minimum similarity
        similarity_row = QtWidgets.QHBoxLayout()

        similarity_row.addWidget(QtWidgets.QLabel("Minimum similarity"))

        self.similarityThreshold = QtWidgets.QDoubleSpinBox()

        self.similarityThreshold.setRange(0, 100)
        self.similarityThreshold.setDecimals(0)
        self.similarityThreshold.setSuffix(" %")
        self.similarityThreshold.setValue(80)

        similarity_row.addWidget(self.similarityThreshold)

        results_layout.addLayout(similarity_row)

        # Country filter
        country_row = QtWidgets.QHBoxLayout()

        country_row.addWidget(QtWidgets.QLabel("Country"))

        self.countryComboBox = QtWidgets.QComboBox()

        self.countryComboBox.addItem("All countries", None)

        country_row.addWidget(self.countryComboBox)

        results_layout.addLayout(country_row)

        # Minimum country overlap
        overlap_row = QtWidgets.QHBoxLayout()

        overlap_row.addWidget(QtWidgets.QLabel("Minimum country overlap"))

        self.countryOverlapThreshold = QtWidgets.QDoubleSpinBox()

        self.countryOverlapThreshold.setRange(0, 100)
        self.countryOverlapThreshold.setDecimals(1)
        self.countryOverlapThreshold.setSuffix(" %")
        self.countryOverlapThreshold.setValue(0)

        overlap_row.addWidget(self.countryOverlapThreshold)

        results_layout.addLayout(overlap_row)

        # Results table
        self.resultsTable = QtWidgets.QTableWidget()

        self.resultsTable.setColumnCount(3)

        self.resultsTable.setHorizontalHeaderLabels(
            ["Ecoregion", "Similarity", "Countries"]
        )

        self.resultsTable.setSortingEnabled(True)

        self.resultsTable.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.resultsTable.setEditTriggers(
            QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.resultsTable.setAlternatingRowColors(True)

        self.resultsTable.horizontalHeader().setStretchLastSection(True)

        self.resultsTable.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )

        results_layout.addWidget(self.resultsTable, stretch=1)
        self.copyResultsButton = QtWidgets.QPushButton("Copy filtered results")

        results_layout.addWidget(self.copyResultsButton)

        self.filterMapCheckBox = QtWidgets.QCheckBox(
            "Show only matching ecoregions on map"
        )

        results_layout.addWidget(self.filterMapCheckBox)

        self.tabs.addTab(results_tab, "Results")

        self.resultsTable.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection
        )

        self.copyShortcut = QtGui.QShortcut(
            QtGui.QKeySequence.StandardKey.Copy, self.resultsTable
        )

        self.copyShortcut.activated.connect(self.copySelectedResults)

        # =====================================
        # TAB 3: DATA
        # =====================================

        data_tab = QtWidgets.QWidget()

        data_layout = QtWidgets.QVBoxLayout(data_tab)

        self.dataVersionLabel = QtWidgets.QLabel("SPADE data: Not configured")

        data_layout.addWidget(self.dataVersionLabel)

        self.dataDirectoryButton = QtWidgets.QPushButton("Choose SPADE data folder...")

        data_layout.addWidget(self.dataDirectoryButton)

        self.downloadDataButton = QtWidgets.QPushButton(
            f"Download SPADE data ({VERSION})"
        )

        self.addBasemapButton = QtWidgets.QPushButton("Add OpenStreetMap basemap")

        data_layout.addWidget(self.addBasemapButton)

        data_layout.addWidget(self.downloadDataButton)

        data_layout.addStretch()

        self.tabs.addTab(data_tab, "Data")

        # =====================================
        # Status bar
        # =====================================

        self.statusLabel = QtWidgets.QLabel("Ready")

        self.statusLabel.setWordWrap(True)

        main_layout.addWidget(self.statusLabel)

        # =====================================
        # Connections
        # =====================================

        self.resetButton.clicked.connect(self.resetWeights)

        self.applyButton.clicked.connect(self.onApplyClicked)

        self.dataDirectoryButton.clicked.connect(self.chooseDataDirectory)

        self.downloadDataButton.clicked.connect(self.downloadData)

        self.addBasemapButton.clicked.connect(self.addBasemap)

        self.resultsTable.itemSelectionChanged.connect(self.onResultSelected)

        # Refresh the results table when filters change.
        self.similarityThreshold.valueChanged.connect(self.refreshResults)

        self.countryComboBox.currentIndexChanged.connect(self.refreshResults)

        self.countryOverlapThreshold.valueChanged.connect(self.refreshResults)

        self.filterMapCheckBox.toggled.connect(self.updateMapFilter)

        self.copyResultsButton.clicked.connect(self.copyAllResults)

        self.locateButton.clicked.connect(self.locateSite)

        self.updateWeightTotal()

    # ---------------------------------
    # Weight management
    # ---------------------------------

    def getWeights(self):
        """Return normalized environmental weights."""

        weights = {code: spin.value() for code, spin in self.weightControls.items()}

        total = sum(weights.values())

        if total == 0:
            return None

        return {code: value / total for code, value in weights.items()}

    def updateWeightTotal(self):
        """Update the displayed weight total."""

        total = sum(spin.value() for spin in self.weightControls.values())

        self.totalWeightLabel.setText(f"Total weight: {total:.0f}%")

        valid = abs(total - 100) < 1e-9

        self.applyButton.setEnabled(valid)

        if valid:
            self.totalWeightLabel.setStyleSheet("color: green;")
        else:
            self.totalWeightLabel.setStyleSheet("color: red;")

    def resetWeights(self):
        """Restore equal weighting."""

        for spin in self.weightControls.values():
            spin.setValue(20)

        self.updateWeightTotal()

        self.statusLabel.setText("Weights reset to 20% each.")

    # ---------------------------------
    # Apply action
    # ---------------------------------

    def onApplyClicked(self):
        """Calculate and display SPADE similarity."""

        reference = self.referenceComboBox.currentText()
        weights = self.getWeights()

        if not reference:
            self.statusLabel.setText("Please select a reference ecoregion.")
            return

        if weights is None:
            self.statusLabel.setText("Invalid environmental weights.")
            return

        try:
            scores = calculate_similarity(reference, weights)
            render_similarity(reference, scores)

            # Cache scores for live filtering.
            self.currentScores = scores

            self.updateMapFilter()

            self.tabs.setCurrentIndex(2)

            self.statusLabel.setText(
                f"Mapped {len(scores)} ecoregions relative to {reference}."
            )

        except RuntimeError as error:
            self.statusLabel.setText(str(error))

    def populateReferences(self, codes):
        """Populate the reference ecoregion dropdown."""

        previous = self.referenceComboBox.currentText()

        self.referenceComboBox.clear()

        self.referenceComboBox.addItems(sorted(set(codes)))

        if previous:
            index = self.referenceComboBox.findText(previous)

            if index >= 0:
                self.referenceComboBox.setCurrentIndex(index)

        self.statusLabel.setText(f"Loaded {self.referenceComboBox.count()} ecoregions.")

    # ---------------------------------
    # Lifecycle
    # ---------------------------------

    def closeEvent(self, event):
        """Notify the main plugin when the dock closes."""

        self.closingPlugin.emit()

        if event is not None:
            event.accept()

    def chooseDataDirectory(self):
        """Choose and configure a local SPADE data directory."""

        from .spade_data import (
            set_data_directory,
            get_reference_codes,
            get_data_directory,
        )

        directory = QtWidgets.QFileDialog.getExistingDirectory(
            self, "Select SPADE data folder", str(get_data_directory() or "")
        )

        if not directory:
            return

        try:
            set_data_directory(directory)

            codes = get_reference_codes()
            self.populateReferences(codes)

            # Refresh the label after changing the directory.
            self.updateDataVersion()

            self.statusLabel.setText(f"Loaded {len(codes)} ecoregions.")

        except RuntimeError as error:
            self.statusLabel.setText(str(error))

    def downloadData(self):
        """Download and configure the published SPADE dataset."""

        from .spade_download import download_spade_data

        from .spade_data import (
            set_data_directory,
            get_reference_codes,
            get_component_layer,
        )

        self.downloadDataButton.setEnabled(False)

        self.statusLabel.setText("Downloading SPADE data...")

        QtWidgets.QApplication.processEvents()

        try:
            directory = download_spade_data()

            set_data_directory(directory)

            codes = get_reference_codes()

            get_component_layer()

            self.populateReferences(codes)

            self.updateDataVersion()

            self.statusLabel.setText(
                f"SPADE {directory.name}: {len(codes)} ecoregions loaded."
            )

        except Exception as error:
            self.statusLabel.setText(f"Download failed: {error}")

        finally:
            self.downloadDataButton.setEnabled(True)

    def updateDataVersion(self):
        """Update the displayed SPADE data version."""

        from .spade_data import get_data_version

        version = get_data_version()

        if version is None:
            text = "SPADE data: Not configured"
        else:
            text = f"SPADE data: {version}"

        self.dataVersionLabel.setText(text)

    def populateCountries(self):
        """Populate the country filter."""

        from .spade_data import get_countries

        previous = self.countryComboBox.currentData()

        self.countryComboBox.clear()

        self.countryComboBox.addItem("All countries", None)

        for code, name in get_countries():
            self.countryComboBox.addItem(name, code)

        index = self.countryComboBox.findData(previous)

        if index >= 0:
            self.countryComboBox.setCurrentIndex(index)

    def updateResults(self, scores):
        """Populate the results table and return matching ecoregion codes."""

        from .spade_data import get_ecoregion_countries

        memberships = get_ecoregion_countries()

        min_similarity = self.similarityThreshold.value() / 100.0
        selected_country = self.countryComboBox.currentData()
        min_overlap = self.countryOverlapThreshold.value()

        rows = []

        for eco_code, similarity in scores.items():
            if similarity < min_similarity:
                continue

            eco_countries = memberships.get(eco_code, [])

            if selected_country is not None:
                matching = [
                    country
                    for country in eco_countries
                    if (
                        country["iso3"] == selected_country
                        and country["overlap_pct"] > 0
                        and country["overlap_pct"] >= min_overlap
                    )
                ]

                if not matching:
                    continue

            country_names = ", ".join(country["name"] for country in eco_countries)

            rows.append((eco_code, similarity, country_names))

        # Populate the table.
        self.resultsTable.setSortingEnabled(False)
        self.resultsTable.setRowCount(len(rows))

        for row_index, (code, similarity, country_names) in enumerate(rows):
            self.resultsTable.setItem(row_index, 0, QtWidgets.QTableWidgetItem(code))

            similarity_item = QtWidgets.QTableWidgetItem()

            similarity_item.setData(Qt.ItemDataRole.DisplayRole, float(similarity))

            self.resultsTable.setItem(row_index, 1, similarity_item)

            self.resultsTable.setItem(
                row_index, 2, QtWidgets.QTableWidgetItem(country_names)
            )

        self.resultsTable.setSortingEnabled(True)

        self.resultsTable.sortItems(1, Qt.SortOrder.DescendingOrder)

        self.statusLabel.setText(f"{len(rows)} matching ecoregions.")

        # Return the same ecoregions shown in the table.
        return {code for code, similarity, country_names in rows}

    def refreshResults(self, *args):
        """Refresh the table and map using cached scores."""

        if self.currentScores is None:
            return

        self.updateMapFilter()

    def tableToTSV(self, selected_only=False):
        """Convert results to tab-separated text."""

        table = self.resultsTable

        if selected_only:
            indexes = table.selectedIndexes()

            if not indexes:
                return ""

            rows = sorted(set(index.row() for index in indexes))
            columns = sorted(set(index.column() for index in indexes))

        else:
            rows = range(table.rowCount())
            columns = range(table.columnCount())

        output = io.StringIO()

        writer = csv.writer(output, delimiter="\t", lineterminator="\n")

        headers = [table.horizontalHeaderItem(col).text() for col in columns]

        writer.writerow(headers)

        for row in rows:
            values = []

            for col in columns:
                item = table.item(row, col)
                values.append(item.text() if item else "")

            writer.writerow(values)

        return output.getvalue()

    def copyAllResults(self):
        """Copy all filtered results to the clipboard."""

        text = self.tableToTSV(selected_only=False)

        QtWidgets.QApplication.clipboard().setText(text)

        self.statusLabel.setText(f"Copied {self.resultsTable.rowCount()} rows.")

    def copySelectedResults(self):
        """Copy selected results to the clipboard."""

        text = self.tableToTSV(selected_only=True)

        if not text:
            return

        QtWidgets.QApplication.clipboard().setText(text)

        self.statusLabel.setText("Selected results copied.")

    def refreshResults(self, *args):
        """Refresh the table using cached similarity scores."""

        if self.currentScores is None:
            return

        self.updateResults(self.currentScores)

    def locateSite(self):
        """Select the ecoregion containing the entered coordinates."""

        from qgis.core import (
            QgsCoordinateTransform,
            QgsGeometry,
            QgsPointXY,
            QgsProject,
        )

        from .spade_coordinates import parse_lat_lon
        from .spade_data import get_ecoregion_layer

        try:
            lat, lon = parse_lat_lon(
                self.latitudeEdit.text(), self.longitudeEdit.text()
            )

            eco = get_ecoregion_layer()

            # Transform WGS84 coordinates into the layer CRS.
            from qgis.core import QgsCoordinateReferenceSystem

            transform = QgsCoordinateTransform(
                QgsCoordinateReferenceSystem("EPSG:4326"),
                eco.crs(),
                QgsProject.instance(),
            )

            point = transform.transform(QgsPointXY(lon, lat))

            geometry = QgsGeometry.fromPointXY(point)

            for feature in eco.getFeatures():
                if feature.geometry().intersects(geometry):
                    code = str(feature["eco_code"])

                    index = self.referenceComboBox.findText(code)

                    if index >= 0:
                        self.referenceComboBox.setCurrentIndex(index)

                        self.statusLabel.setText(f"Site is within ecoregion {code}.")
                        self.siteLocated.emit(lon, lat)

                        return

            self.statusLabel.setText("No SPADE ecoregion contains this location.")

        except (ValueError, RuntimeError) as error:
            self.statusLabel.setText(str(error))

    def onResultSelected(self):
        """Emit the selected comparison ecoregion."""

        rows = self.resultsTable.selectionModel().selectedRows()

        if not rows:
            return

        row = rows[0].row()
        item = self.resultsTable.item(row, 0)

        if item is not None:
            self.comparisonSelected.emit(item.text())

    def updateMapFilter(self):
        """Synchronize the similarity map with the results filters."""

        if self.currentScores is None:
            return

        from .spade_renderer import filter_similarity_map

        matching_codes = self.updateResults(self.currentScores)

        reference = self.referenceComboBox.currentText()

        matching_codes.add(reference)

        filter_similarity_map(
            matching_codes, enabled=self.filterMapCheckBox.isChecked()
        )

        from .spade_renderer import update_ecoregion_visibility

        update_ecoregion_visibility(self.filterMapCheckBox.isChecked())

    def addBasemap(self):
        """Add an optional basemap."""

        from .spade_basemap import add_osm_basemap

        try:
            add_osm_basemap()
            from .spade_renderer import update_similarity_opacity

            update_similarity_opacity()

            self.statusLabel.setText("OpenStreetMap basemap added.")

        except RuntimeError as error:
            self.statusLabel.setText(str(error))

    def connectBasemapVisibility(self):
        """Connect the basemap visibility signal."""

        project = QgsProject.instance()

        matches = project.mapLayersByName("OpenStreetMap")

        if not matches:
            return

        layer = matches[0]

        node = project.layerTreeRoot().findLayer(layer.id())

        if node is None:
            return

        if not self.basemapVisibilityConnected:
            node.visibilityChanged.connect(self.onBasemapVisibilityChanged)

            self.basemapVisibilityConnected = True

        update_similarity_opacity()

    def onBasemapVisibilityChanged(self, *args):
        """Update SPADE opacity when basemap visibility changes."""

        update_similarity_opacity()
