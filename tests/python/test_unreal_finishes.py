"""Offline material graph wiring and reuse. No editor or GPU required."""

import importlib.util
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, call, patch

STUDIO = Path(__file__).resolve().parents[2] / "lib/unreal_studio"
sys.path.insert(0, str(STUDIO))
import stage


def load(name):
    spec = importlib.util.spec_from_file_location(name, STUDIO / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Finishes(unittest.TestCase):
    def setUp(self):
        ue = self.ue = MagicMock()
        ue.Paths.convert_relative_path_to_full.return_value = "."
        ue.EditorAssetLibrary.does_asset_exist.return_value = False
        with patch.dict(sys.modules, unreal=ue), patch.dict(os.environ, STUDIO_RUN="test"):
            self.editor = load("editor")
            self.performer = load("performer")

    def test_saved_readback_waits_a_tick_and_never_authors(self):
        ed = self.ue.LevelSequenceEditorBlueprintLibrary
        seq = self.ue.load_asset.return_value
        label = "Arc_0123456789"
        seq.get_name.return_value = label
        ed.get_current_level_sequence.side_effect = [None, seq]
        self.assertIsNone(self.editor.readback(label))
        seq.get_bindings.assert_not_called()
        result = self.editor.readback(label)
        self.assertIn("features", result)
        ed.close_level_sequence.assert_called_once()
        self.ue.EditorAssetLibrary.save_loaded_asset.assert_not_called()
        with self.assertRaises(ValueError):
            self.editor.readback("../Bad")

    def test_saved_readback_channels_and_ambiguous_cleanup(self):
        class Rig(MagicMock):
            pass

        class Focus(MagicMock):
            pass

        self.ue.MovieSceneControlRigParameterTrack = Rig
        self.ue.MovieSceneFloatTrack = Focus
        ed = self.ue.LevelSequenceEditorBlueprintLibrary
        seq = self.ue.load_asset.return_value
        label = "Arc_0123456789"
        seq.get_name.return_value = label
        ed.get_current_level_sequence.side_effect = [None, seq, None, seq]
        binding, rig, focus = MagicMock(), Rig(), Focus()
        focus.get_property_path.return_value = "FocusSettings.ManualFocusDistance"
        seq.get_bindings.return_value = [binding]
        binding.get_tracks.return_value = [rig, focus]
        for track, value in [(rig, -12), (focus, 225)]:
            section, channel, key = MagicMock(), MagicMock(), MagicMock()
            track.get_sections.return_value = [section]
            section.get_all_channels.return_value = [channel]
            channel.get_name.return_value = "head_CONTROL.Rotation.Y_0"
            channel.get_keys.return_value = [key]
            key.get_time.return_value.frame_number.value = 38
            key.get_value.return_value = value
        self.assertIsNone(self.editor.readback(label))
        result = self.editor.readback(label)
        self.assertEqual(result["head_y"], [[38, -12]])
        self.assertEqual(result["focus_cm"], [[38, 225]])
        binding.get_tracks.return_value = [rig, rig]
        self.assertIsNone(self.editor.readback(label))
        with self.assertRaisesRegex(RuntimeError, "Ambiguous"):
            self.editor.readback(label)
        self.assertIsNone(self.editor.reading_asset)
        self.assertEqual(ed.close_level_sequence.call_count, 2)

    def test_native_curve_bounds(self):
        camera = stage.camera(30)
        for key, bad in (
            ("head_y", [[1, 0], [1, 0]]),
            ("head_y", [[0, 0], [149, -26]]),
            ("head_y", [[True, 1], [3, 0]]),
            ("focus_cm", [[0, 4], [1, 300]]),
            ("focus_cm", [[0, 9], [150, 500]]),
            ("focus_cm", [[0, 9], [149, float("nan")]]),
            ("lumen", 1),
            ("push_percent", 31),
        ):
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                stage.validate({"Camera": dict(camera, **{key: bad})})

    def test_native_move(self):
        import math

        camera = dict(stage.camera(30), push_percent=15, lumen=True,
                      focus_cm=[[0, 400], [90, 200]], head_y=[[0, -5], [149, 0]])
        stage.validate({"Camera": camera, "Rain": dict(type="spray", position=[0, 0, 0], size=1)})
        self.assertEqual(stage.selected_view(camera, 0, 15), camera)
        end = stage.selected_view(camera, 149, 15)
        self.assertAlmostEqual(math.dist(end["position"], camera["target"]),
                               0.85 * math.dist(camera["position"], camera["target"]))

    def test_camera_reset_after_lumen(self):
        cine, first, second = MagicMock(), MagicMock(), MagicMock()
        self.ue.PostProcessSettings.side_effect = [first, second]
        self.editor.reset_camera(cine, {"lumen": True})
        first.set_editor_property.assert_any_call("override_reflection_method", True)
        first.set_editor_property.assert_any_call("override_dynamic_global_illumination_method", True)
        self.editor.reset_camera(cine, {})
        second.set_editor_property.assert_not_called()
        cine.set_editor_property.assert_called_with("post_process_settings", second)

    def test_verify_channel_time_and_value(self):
        channel, key = MagicMock(), MagicMock()
        key.get_time.return_value.frame_number.value = 3
        key.get_value.return_value = 221.999999
        channel.get_keys.return_value = [key]
        self.assertEqual(self.editor.verified_keys(channel, [[3, 222]]), [[3, 221.999999]])
        for curve in ([[3, 221]], [[4, 222]], [[3, 222], [4, 223]]):
            with self.assertRaises(RuntimeError):
                self.editor.verified_keys(channel, curve)

    def test_key_curve_explicit_linear_interpolation(self):
        channel = MagicMock()
        curve = [[0, 5000], [10, 5], [149, 5]]
        self.ue.FrameNumber.side_effect = int
        with patch.object(self.editor, "verified_keys", return_value=curve):
            self.editor.key_curve(channel, curve)
        channel.add_key.assert_has_calls([
            call(f, v, interpolation=self.ue.MovieSceneKeyInterpolation.LINEAR)
            for f, v in curve
        ])

    def test_feature_observations(self):
        seq = MagicMock()
        seq.get_bindings.return_value = [1, 2]
        ue = self.ue
        ue.ControlRigSequencerLibrary.get_control_rigs.return_value = []
        registry = ue.AssetRegistryHelpers.get_asset_registry.return_value
        registry.is_loading_assets.return_value = False
        registry.get_assets_by_class.return_value = [1]
        ue.SystemLibrary.get_console_variable_int_value.return_value = 0
        data = self.editor.sequence_features(seq)
        ue.ControlRigSequencerLibrary.get_control_rigs.assert_called_once_with(seq)
        ue.TopLevelAssetPath.assert_called_once_with("/Script/Niagara", "NiagaraSystem")
        registry.get_assets_by_class.assert_called_once_with(ue.TopLevelAssetPath.return_value, False)
        ue.SystemLibrary.get_console_variable_int_value.assert_any_call("r.DynamicGlobalIlluminationMethod")
        self.assertEqual(data["bindings"], 2)
        self.assertEqual(data["control_rigs"], 0)
        self.assertEqual(data["niagara_systems_indexed"], 1)
        self.assertEqual(data["settings"]["r.ReflectionMethod"], 0)
        registry.is_loading_assets.return_value = True
        ue.ControlRigSequencerLibrary.get_control_rigs.side_effect = RuntimeError
        ue.SystemLibrary.get_console_variable_int_value.side_effect = AttributeError
        data = self.editor.sequence_features(seq)
        self.assertIsNone(data["niagara_systems_indexed"])
        self.assertIsNone(data["control_rigs"])
        self.assertIsNone(data["settings"]["r.ReflectionMethod"])

    def test_separate_material_names(self):
        p = self.performer
        self.assertFalse(set(p.FINISHES) & (set(p.COLORS) | set(p.EMISSION)))
        self.assertFalse(set(p.COLORS) & set(p.EMISSION))
        for key, (rgb, metallic, roughness) in p.FINISHES.items():
            self.assertEqual(len(rgb), 3)
            for value in (*rgb, metallic, roughness):
                with self.subTest(slot=key):
                    stage.number(value, 0, 1)

    def test_graph(self):
        edit = self.ue.MaterialEditingLibrary
        prop = self.ue.MaterialProperty
        color, metal, rough = MagicMock(), MagicMock(), MagicMock()
        edit.create_material_expression.side_effect = [color, metal, rough]
        mat = self.editor.finish("Test", (1, 0, 0), surface=(0.8, 0.26))
        metal.set_editor_property.assert_called_once_with("r", 0.8)
        rough.set_editor_property.assert_called_once_with("r", 0.26)
        self.assertEqual(
            edit.connect_material_property.call_args_list,
            [
                call(color, "", prop.MP_BASE_COLOR),
                call(metal, "", prop.MP_METALLIC),
                call(rough, "", prop.MP_ROUGHNESS),
            ],
        )
        self.ue.EditorAssetLibrary.save_loaded_asset.assert_called_once_with(mat)

    def test_legacy_and_emissive(self):
        edit = self.ue.MaterialEditingLibrary
        for emissive in (False, True):
            edit.reset_mock()
            self.editor.finish("Test", (1, 0, 0), emissive)
            self.assertEqual(edit.create_material_expression.call_count, 1)
            prop = self.ue.MaterialProperty
            self.assertEqual(
                edit.connect_material_property.call_args.args[-1],
                prop.MP_EMISSIVE_COLOR if emissive else prop.MP_BASE_COLOR,
            )

    def test_graph_failure(self):
        edit = self.ue.MaterialEditingLibrary
        edit.connect_material_property.side_effect = [True, False]
        with self.assertRaisesRegex(RuntimeError, "surface"):
            self.editor.finish("Test", (1, 0, 0), surface=(0, 0.3))
        self.ue.EditorAssetLibrary.save_loaded_asset.assert_not_called()

    def test_radius_validation_and_reset(self):
        spec = dict(type="light", position=[0, 0, 20], intensity=3, color=[1, 1, 1])
        for bad in (-1, 1001, "1", True, float("nan")):
            with self.assertRaises(ValueError):
                stage.validate({"Key": dict(spec, source_radius=bad)})
        with self.assertRaises(ValueError):
            stage.validate({"Camera": dict(stage.camera(0), source_radius=1)})
        obj = MagicMock()
        obj.get_actor_label.return_value = "AVT_Key"
        self.editor.actors.get_all_level_actors.return_value = [obj]
        self.editor.current.update(Key=spec)
        self.editor.apply({"Key": dict(spec, source_radius=12)})
        # Simulate the stale scene record after a failure on a later actor.
        self.editor.current.update(Key=spec)
        self.editor.apply({"Key": spec})
        light = obj.get_component_by_class.return_value
        self.assertEqual(
            light.set_editor_property.call_args_list,
            [call("source_radius", 12.0), call("source_radius", 0.0)],
        )
