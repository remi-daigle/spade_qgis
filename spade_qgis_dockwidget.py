"""
SPADE QGIS Dock Widget

Environmental similarity explorer for terrestrial ecoregions.

Copyright (C) 2026 Rémi Daigle
License: GPL-2.0-or-later
"""

from qgis.PyQt import QtGui, QtWidgets
from qgis.PyQt.QtCore import pyqtSignal
from .spade_similarity import calculate_similarity
from .spade_renderer import render_similarity


class SpadeQGISDockWidget(QtWidgets.QDockWidget):
    """SPADE environmental similarity interface."""

    closingPlugin = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("SPADE")

        # Main container
        container = QtWidgets.QWidget()
        self.setWidget(container)

        layout = QtWidgets.QVBoxLayout(container)

        # ---------------------------------
        # Header
        # ---------------------------------

        title = QtWidgets.QLabel("SPADE Environmental Similarity")

        font = title.font()
        font.setBold(True)
        font.setPointSize(12)
        title.setFont(font)

        layout.addWidget(title)

        description = QtWidgets.QLabel(
            "Compare environmental conditions among terrestrial ecoregions."
        )

        description.setWordWrap(True)
        layout.addWidget(description)

        # ---------------------------------
        # Reference ecoregion
        # ---------------------------------

        reference_group = QtWidgets.QGroupBox("Reference ecoregion")

        reference_layout = QtWidgets.QVBoxLayout(reference_group)

        self.dataDirectoryButton = QtWidgets.QPushButton("Choose SPADE data folder...")

        self.downloadDataButton = QtWidgets.QPushButton("Download SPADE data (v0.1.0)")

        reference_layout.addWidget(self.downloadDataButton)

        reference_layout.addWidget(self.dataDirectoryButton)
        self.referenceComboBox = QtWidgets.QComboBox()

        reference_layout.addWidget(self.referenceComboBox)

        self.selectMapButton = QtWidgets.QPushButton("Select reference from map")

        reference_layout.addWidget(self.selectMapButton)

        layout.addWidget(reference_group)

        # ---------------------------------
        # Environmental weights
        # ---------------------------------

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

        layout.addWidget(weights_group)

        # ---------------------------------
        # Weight total
        # ---------------------------------

        self.totalWeightLabel = QtWidgets.QLabel()

        layout.addWidget(self.totalWeightLabel)

        # ---------------------------------
        # Buttons
        # ---------------------------------

        button_layout = QtWidgets.QHBoxLayout()

        self.applyButton = QtWidgets.QPushButton("Apply similarity")

        self.resetButton = QtWidgets.QPushButton("Reset weights")

        button_layout.addWidget(self.applyButton)
        button_layout.addWidget(self.resetButton)

        layout.addLayout(button_layout)
        self.dataDirectoryButton.clicked.connect(self.chooseDataDirectory)

        # ---------------------------------
        # Status
        # ---------------------------------

        self.dataVersionLabel = QtWidgets.QLabel("SPADE data: Not configured")

        layout.addWidget(self.dataVersionLabel)

        self.statusLabel = QtWidgets.QLabel("Ready")

        self.statusLabel.setWordWrap(True)

        layout.addWidget(self.statusLabel)

        layout.addStretch()

        # ---------------------------------
        # Connections
        # ---------------------------------

        self.resetButton.clicked.connect(self.resetWeights)

        self.applyButton.clicked.connect(self.onApplyClicked)

        self.downloadDataButton.clicked.connect(self.downloadData)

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
