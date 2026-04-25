"""Builders for common Onshape Part Studio features."""

from enum import Enum
from typing import Any, Dict, List


class PatternType(Enum):
    """Pattern target type."""

    PART = "PART"
    FACE = "FACE"


class NewBodyOperationType(Enum):
    """Boolean operation type used by additive/removal features."""

    NEW = "NEW"
    ADD = "ADD"
    REMOVE = "REMOVE"
    INTERSECT = "INTERSECT"


def _quantity(value: float, units: str, parameter_id: str) -> Dict[str, Any]:
    return {
        "btType": "BTMParameterQuantity-147",
        "isInteger": False,
        "value": value,
        "units": "",
        "expression": f"{value} {units}",
        "parameterId": parameter_id,
        "parameterName": "",
        "libraryRelationType": "NONE",
    }


def _boolean(value: bool, parameter_id: str) -> Dict[str, Any]:
    return {
        "btType": "BTMParameterBoolean-144",
        "value": value,
        "parameterId": parameter_id,
        "parameterName": "",
        "libraryRelationType": "NONE",
    }


def _enum(enum_name: str, value: str, parameter_id: str) -> Dict[str, Any]:
    return {
        "btType": "BTMParameterEnum-145",
        "namespace": "",
        "enumName": enum_name,
        "value": value,
        "parameterId": parameter_id,
        "parameterName": "",
        "libraryRelationType": "NONE",
    }


def _integer(value: int, parameter_id: str) -> Dict[str, Any]:
    return {
        "btType": "BTMParameterQuantity-147",
        "isInteger": True,
        "value": value,
        "units": "",
        "expression": str(value),
        "parameterId": parameter_id,
        "parameterName": "",
        "libraryRelationType": "NONE",
    }


def _query_list(parameter_id: str, deterministic_ids: List[str]) -> Dict[str, Any]:
    return {
        "btType": "BTMParameterQueryList-148",
        "queries": [
            {
                "btType": "BTMIndividualQuery-138",
                "deterministicIds": deterministic_ids,
            }
        ],
        "parameterId": parameter_id,
        "parameterName": "",
        "libraryRelationType": "NONE",
    }


def _sketch_region_query(parameter_id: str, sketch_feature_id: str) -> Dict[str, Any]:
    return {
        "btType": "BTMParameterQueryList-148",
        "queries": [
            {
                "btType": "BTMIndividualSketchRegionQuery-140",
                "queryStatement": None,
                "filterInnerLoops": True,
                "queryString": f'query = qSketchRegion(id + "{sketch_feature_id}", true);',
                "featureId": sketch_feature_id,
                "deterministicIds": [],
            }
        ],
        "parameterId": parameter_id,
        "parameterName": "",
        "libraryRelationType": "NONE",
    }


class ChamferBuilder:
    """Builder for equal-distance chamfers."""

    def __init__(self, name: str, edge_ids: List[str], distance: float):
        self.name = name
        self.edge_ids = edge_ids
        self.distance = distance
        self.tangent_propagation = True

    def build(self) -> Dict[str, Any]:
        if not self.edge_ids:
            raise ValueError("At least one edge ID is required")
        return {
            "btType": "BTFeatureDefinitionCall-1406",
            "feature": {
                "btType": "BTMFeature-134",
                "featureType": "chamfer",
                "name": self.name,
                "suppressed": False,
                "namespace": "",
                "parameters": [
                    _query_list("entities", self.edge_ids),
                    _enum("ChamferType", "EQUAL_OFFSETS", "chamferType"),
                    _quantity(self.distance, "in", "width"),
                    _boolean(self.tangent_propagation, "tangentPropagation"),
                ],
            },
        }


class ShellBuilder:
    """Builder for shell features."""

    def __init__(self, name: str, entity_ids: List[str], thickness: float):
        self.name = name
        self.entity_ids = entity_ids
        self.thickness = thickness

    def build(self) -> Dict[str, Any]:
        if not self.entity_ids:
            raise ValueError("At least one face or body ID is required")
        return {
            "btType": "BTFeatureDefinitionCall-1406",
            "feature": {
                "btType": "BTMFeature-134",
                "featureType": "shell",
                "name": self.name,
                "suppressed": False,
                "namespace": "",
                "parameters": [
                    _query_list("entities", self.entity_ids),
                    _quantity(self.thickness, "in", "thickness"),
                ],
            },
        }


class RevolveBuilder:
    """Builder for revolve features from a sketch region around an axis."""

    def __init__(
        self,
        name: str,
        sketch_feature_id: str,
        axis_id: str,
        angle_degrees: float = 360.0,
        operation_type: NewBodyOperationType = NewBodyOperationType.NEW,
    ):
        self.name = name
        self.sketch_feature_id = sketch_feature_id
        self.axis_id = axis_id
        self.angle_degrees = angle_degrees
        self.operation_type = operation_type

    def build(self) -> Dict[str, Any]:
        if not self.sketch_feature_id:
            raise ValueError("Sketch feature ID is required")
        if not self.axis_id:
            raise ValueError("Axis ID is required")
        return {
            "btType": "BTFeatureDefinitionCall-1406",
            "feature": {
                "btType": "BTMFeature-134",
                "featureType": "revolve",
                "name": self.name,
                "suppressed": False,
                "namespace": "",
                "parameters": [
                    _sketch_region_query("entities", self.sketch_feature_id),
                    _query_list("axis", [self.axis_id]),
                    _quantity(self.angle_degrees, "deg", "angle"),
                    _enum("NewBodyOperationType", self.operation_type.value, "operationType"),
                    _boolean(False, "oppositeDirection"),
                ],
            },
        }


class MirrorBuilder:
    """Builder for mirroring parts or faces about a plane."""

    def __init__(
        self,
        name: str,
        entity_ids: List[str],
        mirror_plane_id: str,
        mirror_type: PatternType = PatternType.PART,
    ):
        self.name = name
        self.entity_ids = entity_ids
        self.mirror_plane_id = mirror_plane_id
        self.mirror_type = mirror_type

    def build(self) -> Dict[str, Any]:
        if not self.entity_ids:
            raise ValueError("At least one entity ID is required")
        if not self.mirror_plane_id:
            raise ValueError("Mirror plane ID is required")
        entity_parameter = "faces" if self.mirror_type == PatternType.FACE else "entities"
        return {
            "btType": "BTFeatureDefinitionCall-1406",
            "feature": {
                "btType": "BTMFeature-134",
                "featureType": "mirror",
                "name": self.name,
                "suppressed": False,
                "namespace": "",
                "parameters": [
                    _enum("MirrorType", self.mirror_type.value, "mirrorType"),
                    _query_list(entity_parameter, self.entity_ids),
                    _query_list("mirrorPlane", [self.mirror_plane_id]),
                ],
            },
        }


class LinearPatternBuilder:
    """Builder for linear part/face patterns."""

    def __init__(
        self,
        name: str,
        entity_ids: List[str],
        direction_id: str,
        distance: float,
        instance_count: int,
        pattern_type: PatternType = PatternType.PART,
    ):
        self.name = name
        self.entity_ids = entity_ids
        self.direction_id = direction_id
        self.distance = distance
        self.instance_count = instance_count
        self.pattern_type = pattern_type
        self.opposite_direction = False
        self.centered = False

    def build(self) -> Dict[str, Any]:
        if not self.entity_ids:
            raise ValueError("At least one entity ID is required")
        if not self.direction_id:
            raise ValueError("Direction ID is required")
        if self.instance_count < 2:
            raise ValueError("Instance count must be at least 2")
        entity_parameter = "faces" if self.pattern_type == PatternType.FACE else "entities"
        return {
            "btType": "BTFeatureDefinitionCall-1406",
            "feature": {
                "btType": "BTMFeature-134",
                "featureType": "linearPattern",
                "name": self.name,
                "suppressed": False,
                "namespace": "",
                "parameters": [
                    _enum("PatternType", self.pattern_type.value, "patternType"),
                    _query_list(entity_parameter, self.entity_ids),
                    _query_list("directionOne", [self.direction_id]),
                    _quantity(self.distance, "in", "distance"),
                    _integer(self.instance_count, "instanceCount"),
                    _boolean(self.opposite_direction, "oppositeDirection"),
                    _boolean(self.centered, "isCentered"),
                ],
            },
        }


class CircularPatternBuilder:
    """Builder for circular part/face patterns."""

    def __init__(
        self,
        name: str,
        entity_ids: List[str],
        axis_id: str,
        angle_degrees: float,
        instance_count: int,
        pattern_type: PatternType = PatternType.PART,
    ):
        self.name = name
        self.entity_ids = entity_ids
        self.axis_id = axis_id
        self.angle_degrees = angle_degrees
        self.instance_count = instance_count
        self.pattern_type = pattern_type
        self.equal_space = True
        self.opposite_direction = False

    def build(self) -> Dict[str, Any]:
        if not self.entity_ids:
            raise ValueError("At least one entity ID is required")
        if not self.axis_id:
            raise ValueError("Axis ID is required")
        if self.instance_count < 2:
            raise ValueError("Instance count must be at least 2")
        entity_parameter = "faces" if self.pattern_type == PatternType.FACE else "entities"
        return {
            "btType": "BTFeatureDefinitionCall-1406",
            "feature": {
                "btType": "BTMFeature-134",
                "featureType": "circularPattern",
                "name": self.name,
                "suppressed": False,
                "namespace": "",
                "parameters": [
                    _enum("PatternType", self.pattern_type.value, "patternType"),
                    _query_list(entity_parameter, self.entity_ids),
                    _query_list("axis", [self.axis_id]),
                    _quantity(self.angle_degrees, "deg", "angle"),
                    _integer(self.instance_count, "instanceCount"),
                    _boolean(self.equal_space, "equalSpace"),
                    _boolean(self.opposite_direction, "oppositeDirection"),
                ],
            },
        }
