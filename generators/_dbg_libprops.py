"""Diagnose why lib_props() returns {} for the easyeda2kicad libraries."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import libs  # noqa: F401
import kicad_sch as K

P = os.path.join(HERE, "..", "kicad", "parts", "tps63070.kicad_sym")
s = open(P, encoding="utf-8").read()
i = s.find('"Reference"')
print("--- raw property block ---")
print(repr(s[i - 60:i + 300]))
print("--- lib_props result ---")
print(K.lib_props("tps63070", "TPS63070RNMR"))
print("--- compare a working part (Device:C_Small) ---")
print(K.lib_props("Device", "C_Small"))
