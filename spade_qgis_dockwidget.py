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

        # ---------------------------------
        # Status
        # ---------------------------------

        self.statusLabel = QtWidgets.QLabel("Ready")

        self.statusLabel.setWordWrap(True)

        layout.addWidget(self.statusLabel)

        layout.addStretch()

        # ---------------------------------
        # Connections
        # ---------------------------------

        self.resetButton.clicked.connect(self.resetWeights)

        self.applyButton.clicked.connect(self.onApplyClicked)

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
