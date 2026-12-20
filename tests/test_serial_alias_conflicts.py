import importlib.util
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load_serial_ports():
    # Keep the stubbed apps list out of the normal serialPorts module.
    spec = importlib.util.spec_from_file_location(
        "openplotterSettings.test_serial_ports", ROOT / "openplotterSettings/serialPorts.py"
    )
    module = importlib.util.module_from_spec(spec)
    stubs = {
        "openplotterSettings.appsList": mock.Mock(),
        "openplotterSettings.conf": mock.Mock(),
    }
    with mock.patch.dict(sys.modules, stubs):
        spec.loader.exec_module(module)
    module._ = str
    return module


class SerialAliasConflictTest(unittest.TestCase):
    def setUp(self):
        self.ports = load_serial_ports().SerialPorts()
        self.aliases = {
            "ttyOP_gps": {"device": "ttyUSB0"},
            "ttyOP_ais": {"device": "ttyUSB0"},
            "ttyOP_spare": {"device": "ttyUSB1"},
        }

    def conflicts(self, *connections):
        self.ports.conf.get.return_value = repr(self.aliases)
        self.ports.getSerialUsedPorts = lambda: list(connections)
        return self.ports.conflicts()

    def test_reports_both_alias_connections(self):
        gps = {"app": "Signal K", "id": "receiver", "device": "/dev/ttyOP_gps"}
        ais = {"app": "AvNav", "id": "traffic", "device": "/dev/ttyOP_ais"}
        expected = [
            "Signal K -> connection ID: receiver | device: /dev/ttyOP_gps",
            "AvNav -> connection ID: traffic | device: /dev/ttyOP_ais",
        ]
        self.assertEqual(self.conflicts(gps, ais), expected)
        self.assertEqual(self.conflicts(ais, gps), expected[::-1])
        self.aliases = dict(reversed(self.aliases.items()))
        self.assertEqual(self.conflicts(gps, ais), expected)
        self.assertEqual(self.conflicts(ais, gps), expected[::-1])

    def test_raw_device_and_alias_keep_their_original_paths(self):
        gps = {"app": "GPSD", "id": "/dev/ttyUSB0", "device": "/dev/ttyUSB0"}
        spare = {"app": "AvNav", "id": "spare", "device": "/dev/ttyOP_spare"}
        alias = {"app": "Signal K", "id": "receiver", "device": "/dev/ttyOP_gps"}
        expected = [
            "GPSD -> connection ID: /dev/ttyUSB0 | device: /dev/ttyUSB0",
            "Signal K -> connection ID: receiver | device: /dev/ttyOP_gps",
        ]
        self.assertEqual(self.conflicts(gps, spare, alias), expected)
        self.aliases = dict(reversed(self.aliases.items()))
        self.assertEqual(self.conflicts(gps, spare, alias), expected)

    def test_same_alias_with_different_connection_ids(self):
        gps = {"app": "Signal K", "id": "receiver", "device": "/dev/ttyOP_gps"}
        ais = {"app": "Signal K", "id": "traffic", "device": "/dev/ttyOP_gps"}
        self.assertFalse(self.conflicts(gps))
        self.assertEqual(self.conflicts(gps, ais), [
            "Signal K -> connection ID: receiver | device: /dev/ttyOP_gps",
            "Signal K -> connection ID: traffic | device: /dev/ttyOP_gps",
        ])

    def test_distinct_physical_devices_do_not_conflict(self):
        gps = {"app": "Signal K", "id": "receiver", "device": "/dev/ttyOP_gps"}
        spare = {"app": "AvNav", "id": "spare", "device": "/dev/ttyUSB1"}
        self.assertFalse(self.conflicts(gps, spare))


if __name__ == "__main__":
    unittest.main()
