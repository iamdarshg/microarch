"""Bisect the pcbnew crash: which API call kills the process?"""
import sys

import pcbnew

MM = 1000000.0


def nm(v):
    return int(round(v * MM))


def step(msg, fn):
    print("-> " + msg, flush=True)
    out = fn()
    print("   ok", flush=True)
    return out


board = pcbnew.BOARD()
print("board ok", flush=True)

step("copper layers", lambda: board.GetDesignSettings().SetCopperLayerCount(8))

def add_shape():
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(nm(1), nm(1)))
    s.SetEnd(pcbnew.VECTOR2I(nm(39), nm(1)))
    s.SetLayer(board.GetLayerID("Edge.Cuts"))
    s.SetWidth(nm(0.1))
    board.Add(s)

step("edge segment", add_shape)

def add_net():
    ni = pcbnew.NETINFO_ITEM(board, "GND")
    board.Add(ni)

step("net item", add_net)

P = (r"D:\codeporjects\small-board\kicad\parts\RK3562.pretty",
     "BGA-478_L13.9-W13.9_RK3562")


def load():
    return pcbnew.FootprintLoad(*P)


fp = step("FootprintLoad", load)
print("   pads", len(fp.Pads()), flush=True)

step("set position", lambda: fp.SetPosition(pcbnew.VECTOR2I(nm(20), nm(20))))
step("set orientation", lambda: fp.SetOrientationDegrees(0))
step("set reference", lambda: fp.SetReference("U1"))

def setnet():
    p = list(fp.Pads())[0]
    ni = pcbnew.NETINFO_ITEM(board, "GND")
    board.Add(ni)
    p.SetNet(ni)

step("pad SetNet", setnet)
step("board.Add(fp)", lambda: board.Add(fp))

def ref_text():
    t = fp.Reference()
    t.SetTextSize(pcbnew.VECTOR2I(nm(0.6), nm(0.6)))
    t.SetLayer(fp.GetLayer())

step("reference text", ref_text)

def hide_value():
    fp.Value().SetVisible(False)

step("hide value", hide_value)

step("save", lambda: board.Save(
    r"C:\Users\DARSHG~1\AppData\Local\Temp\bisect.kicad_pcb"))
print("DONE", flush=True)
