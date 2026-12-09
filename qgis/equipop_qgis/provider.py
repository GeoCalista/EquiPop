# -*- coding: utf-8 -*-
"""provider.py - the EquiPop group in the QGIS Processing toolbox."""
from qgis.core import QgsProcessingProvider

from .alg_areas import AreaSummaries
from .alg_assign import Assignment
from .alg_day import Day
from .alg_catalogue import (FetchSelected, OsmCatalogue,
                            WorldPopCatalogue)
from .alg_continental import ContinentalRasters
from .alg_demography import SpatialDemography
from .alg_fetch import SpatialDataFetch
from .alg_inventory import FolderInventory
from .alg_mergepoints import MergePoints
from .alg_counts import CountsAndShares
from .alg_pixels import PixelReach
from .alg_show import ShowTools
from .alg_stats import ValueStatistics


class EquipopProvider(QgsProcessingProvider):

    def loadAlgorithms(self):
        # v1.62.0, BACKLOG 438: EVERY tool is registered; 3 to 6 are
        # only hidden from the toolbox until tool 0 shows them (see
        # EquipopAlgorithm.flags), so models that use them still run.
        for alg in (ShowTools(), CountsAndShares(), AreaSummaries(),
                    ValueStatistics(),
                    ContinentalRasters(), PixelReach(),
                    # v1.70.0, BACKLOG 548: tool 3c is NOT here -
                    # withheld from 1.70.0 (John, 9 December 2026:
                    # "leave the 3c out for now"). alg_gridlayers.py
                    # stays, and its tests run on it.
                    # v1.70.0, BACKLOG 549: tool 3d
                    MergePoints(),
                    SpatialDemography(),
                    WorldPopCatalogue(), OsmCatalogue(),
                    FetchSelected(), SpatialDataFetch(),
                    FolderInventory(),
                    # v1.66.0, BACKLOG 515: machine 7, step 1;
                    # v1.69.0, BACKLOG 534: step 2, tool 7b
                    Assignment(), Day()):
            self.addAlgorithm(alg)

    def id(self):
        return "equipop"

    def name(self):
        return "EquiPop"

    def longName(self):
        return "EquiPop - bespoke neighbourhoods (k-nearest)"
