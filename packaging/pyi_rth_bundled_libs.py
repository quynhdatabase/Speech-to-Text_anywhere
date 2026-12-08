# PyInstaller runtime hook for the Linux build.
#
# sounddevice finds PortAudio with ctypes.util.find_library("portaudio"). On
# Linux that searches only the system (ldconfig), never the bundle, so the
# frozen app would fail on machines without libportaudio2. Look in the bundle
# first and fall back to the normal search.
import ctypes.util
import glob
import os
import sys

_bundle_dir = getattr(sys, "_MEIPASS", None)
_system_find_library = ctypes.util.find_library


def _find_library(name):
    if _bundle_dir:
        matches = sorted(glob.glob(os.path.join(_bundle_dir, f"lib{name}.so*")))
        if matches:
            return matches[0]
    return _system_find_library(name)


if sys.platform.startswith("linux") and _bundle_dir:
    ctypes.util.find_library = _find_library
