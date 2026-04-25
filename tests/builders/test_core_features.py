"""Unit tests for common Part Studio feature builders."""

import pytest

from onshape_mcp.builders.core_features import (
    ChamferBuilder,
    CircularPatternBuilder,
    LinearPatternBuilder,
    MirrorBuilder,
    NewBodyOperationType,
    PatternType,
    RevolveBuilder,
    ShellBuilder,
)


def _parameter(feature_data, parameter_id):
    return next(
        p for p in feature_data["feature"]["parameters"] if p["parameterId"] == parameter_id
    )


class TestChamferBuilder:
    def test_build_equal_distance_chamfer(self):
        result = ChamferBuilder("Edge Break", ["edge1"], 0.05).build()

        assert result["feature"]["featureType"] == "chamfer"
        assert _parameter(result, "chamferType")["value"] == "EQUAL_OFFSETS"
        assert _parameter(result, "width")["expression"] == "0.05 in"

    def test_requires_edges(self):
        with pytest.raises(ValueError, match="At least one edge"):
            ChamferBuilder("Bad", [], 0.05).build()


class TestShellBuilder:
    def test_build_shell(self):
        result = ShellBuilder("Shell", ["face1"], 0.125).build()

        assert result["feature"]["featureType"] == "shell"
        assert _parameter(result, "entities")["queries"][0]["deterministicIds"] == ["face1"]
        assert _parameter(result, "thickness")["expression"] == "0.125 in"


class TestRevolveBuilder:
    def test_build_revolve(self):
        result = RevolveBuilder(
            "Revolve",
            sketch_feature_id="sketch1",
            axis_id="axis1",
            angle_degrees=180,
            operation_type=NewBodyOperationType.ADD,
        ).build()

        assert result["feature"]["featureType"] == "revolve"
        assert _parameter(result, "entities")["queries"][0]["featureId"] == "sketch1"
        assert _parameter(result, "axis")["queries"][0]["deterministicIds"] == ["axis1"]
        assert _parameter(result, "angle")["expression"] == "180 deg"
        assert _parameter(result, "operationType")["value"] == "ADD"


class TestMirrorBuilder:
    def test_build_part_mirror(self):
        result = MirrorBuilder("Mirror", ["part1"], "plane1").build()

        assert result["feature"]["featureType"] == "mirror"
        assert _parameter(result, "mirrorType")["value"] == "PART"
        assert _parameter(result, "mirrorPlane")["queries"][0]["deterministicIds"] == ["plane1"]

    def test_build_face_mirror_uses_faces_parameter(self):
        result = MirrorBuilder("Mirror", ["face1"], "plane1", mirror_type=PatternType.FACE).build()

        assert _parameter(result, "mirrorType")["value"] == "FACE"
        assert _parameter(result, "faces")["queries"][0]["deterministicIds"] == ["face1"]


class TestLinearPatternBuilder:
    def test_build_linear_pattern(self):
        result = LinearPatternBuilder("Pattern", ["part1"], "edge1", 2.0, 4).build()

        assert result["feature"]["featureType"] == "linearPattern"
        assert _parameter(result, "patternType")["value"] == "PART"
        assert _parameter(result, "directionOne")["queries"][0]["deterministicIds"] == ["edge1"]
        assert _parameter(result, "distance")["expression"] == "2.0 in"
        assert _parameter(result, "instanceCount")["value"] == 4

    def test_requires_two_instances(self):
        with pytest.raises(ValueError, match="at least 2"):
            LinearPatternBuilder("Pattern", ["part1"], "edge1", 2.0, 1).build()


class TestCircularPatternBuilder:
    def test_build_circular_pattern(self):
        result = CircularPatternBuilder("Pattern", ["part1"], "axis1", 360.0, 6).build()

        assert result["feature"]["featureType"] == "circularPattern"
        assert _parameter(result, "axis")["queries"][0]["deterministicIds"] == ["axis1"]
        assert _parameter(result, "angle")["expression"] == "360.0 deg"
        assert _parameter(result, "instanceCount")["value"] == 6
        assert _parameter(result, "equalSpace")["value"] is True
