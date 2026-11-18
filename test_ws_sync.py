"""
test_ws_sync.py — Verify WebSocket sync for all 9 visual overlay fields.

Simulates what the menu does: sends set_field messages and checks
the config manager reflects them correctly.
"""

import json
import copy
from config_manager import ConfigManager, DEFAULT_PROFILE
from pathlib import Path
import tempfile
import os

def test_visual_field_sync():
    """Test that all 9 visual overlay fields round-trip through ConfigManager."""

    # Use a temp file so we don't corrupt real config
    tmp = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
    tmp.close()

    try:
        cfg = ConfigManager(tmp.name)

        # Verify defaults exist
        prof = cfg.active_profile
        visual_fields = {
            "show_box": True,
            "show_skeleton": True,
            "show_fov": True,
            "box_color": "#FF0040",
            "skeleton_color": "#00FF88",
            "fov_color": "#9D7BEA",
            "box_thickness": 2,
            "skeleton_thickness": 2,
            "fov_opacity": 0.25,
        }

        print("=== Testing Default Values ===")
        all_pass = True
        for key, expected in visual_fields.items():
            actual = prof.get(key)
            status = "✓" if actual == expected else "✗"
            if actual != expected:
                all_pass = False
            print(f"  {status} {key}: {actual} (expected {expected})")

        # Simulate menu set_field messages
        print("\n=== Testing set_field Round-Trip ===")
        test_values = {
            "show_box": False,
            "show_skeleton": False,
            "show_fov": True,
            "box_color": "#FF5500",
            "skeleton_color": "#00FFFF",
            "fov_color": "#AABB00",
            "box_thickness": 4,
            "skeleton_thickness": 3,
            "fov_opacity": 0.5,
        }

        for key, val in test_values.items():
            cfg.set(key, val)

        # Read back
        prof2 = cfg.active_profile
        for key, expected in test_values.items():
            actual = prof2.get(key)
            status = "✓" if actual == expected else "✗"
            if actual != expected:
                all_pass = False
            print(f"  {status} {key}: {actual} (expected {expected})")

        # Verify full state contains visual fields
        print("\n=== Testing get_full_state Includes Visual Fields ===")
        state = cfg.get_full_state()
        active_name = state["active_profile"]
        active_prof = state["profiles"][active_name]

        for key, expected in test_values.items():
            actual = active_prof.get(key)
            status = "✓" if actual == expected else "✗"
            if actual != expected:
                all_pass = False
            print(f"  {status} {key} in full_state: {actual}")

        # Verify persistence (reload from disk)
        print("\n=== Testing Disk Persistence ===")
        cfg2 = ConfigManager(tmp.name)
        prof3 = cfg2.active_profile
        for key, expected in test_values.items():
            actual = prof3.get(key)
            status = "✓" if actual == expected else "✗"
            if actual != expected:
                all_pass = False
            print(f"  {status} {key} after reload: {actual}")

        # Test profile create inherits visual defaults
        print("\n=== Testing New Profile Has Visual Defaults ===")
        cfg2.create_profile("test_profile")
        cfg2.switch_profile("test_profile")
        new_prof = cfg2.active_profile
        for key, expected in visual_fields.items():
            actual = new_prof.get(key)
            status = "✓" if actual == expected else "✗"
            if actual != expected:
                all_pass = False
            print(f"  {status} {key} in new profile: {actual}")

        print(f"\n{'='*50}")
        print(f"{'ALL TESTS PASSED ✓' if all_pass else 'SOME TESTS FAILED ✗'}")

    finally:
        os.unlink(tmp.name)


if __name__ == "__main__":
    test_visual_field_sync()
