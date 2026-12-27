"""Joints and clips of Hank's delivery truck (docs/ORDERS.md). Run decor_rig.py, not this file.

src/client/OrderTruck.luau drives the truck along its road and plays these: the wheels as fast as it goes, and Truck_Steer stopped at
the moment that fits the bend (its first half steers right, its last half left).
"""
from decor_rig import LINEAR, SLOW_DOWN, SMOOTH, SPEED_UP, TOP, beats, clip, turn

BODY = ("GlassTruck", "TruckLamps", "TruckTail", "TruckEyes", "TruckPupils")
RIGS = {
    "order_truck": dict(idle="Truck_Parked",
                        joints={"TruckBody": TOP, "TruckGate": "TruckBody", "TruckArm": "TruckBody", "TruckHubL": TOP, "TruckHubR": TOP,
                                "TruckWheelFL": "TruckHubL", "TruckWheelFR": "TruckHubR", "TruckWheelsBack": TOP},
                        welds={p: "TruckBody" for p in BODY}),
}
WHEELS = ("TruckWheelFL", "TruckWheelFR", "TruckWheelsBack")
OPEN = (96, 0, 0)                                                  # the tailgate, let down
STEER = 32


def clips():
    z = (0, 0, 0)
    # one turn a second; rolling back is a clip of its own, because a loop can't be counted on to run backwards
    clip("Truck_Wheels", {w: turn(1, -360, 0) for w in WHEELS}, priority=1)
    clip("Truck_WheelsBack", {w: turn(1, 360, 0) for w in WHEELS}, priority=1)
    clip("Truck_Steer", {h: [(0, (0, -STEER, 0), LINEAR), (1, z, LINEAR), (2, (0, STEER, 0), LINEAR)] for h in ("TruckHubL", "TruckHubR")}, loop=False, priority=1)
    # waiting to be loaded
    clip("Truck_Parked", {"TruckGate": [(0, OPEN, SMOOTH), (2, OPEN, SMOOTH)]})
    clip("Truck_GateDrop", {"TruckGate": [(0, z, SPEED_UP), (0.42, (104, 0, 0), SLOW_DOWN), (0.56, (84, 0, 0), SPEED_UP), (0.7, (100, 0, 0), SMOOTH), (0.82, OPEN, SMOOTH), (1.0, OPEN, SMOOTH)],
                            "TruckBody": beats(1.0, (0.4, z), (0.5, (-0.5, 0, 0, 0, -0.05, 0)), (0.66, (0.2, 0, 0, 0, 0.02, 0)), (0.85, z))}, loop=False)
    clip("Truck_GateShut", {"TruckGate": [(0, OPEN, SMOOTH), (0.5, (-3, 0, 0), SLOW_DOWN), (0.62, (4, 0, 0), SMOOTH), (0.74, z, SMOOTH), (0.9, z, SMOOTH)],
                            "TruckBody": beats(0.9, (0.46, z), (0.56, (0.5, 0, 0, 0, 0.0, -0.03)), (0.72, z))}, loop=False)
    # a box lands: the bed sinks on its springs
    clip("Truck_Load", {"TruckBody": beats(0.6, (0.09, (1.5, 0, 0, 0, -0.09, 0), SLOW_DOWN), (0.27, (-0.5, 0, 0, 0, 0.03, 0)), (0.43, (0.2, 0, 0, 0, -0.01, 0)))}, loop=False)
    # the engine shakes the body, the road rocks it
    s = 0.36
    clip("Truck_Engine", {"TruckBody": [(0, (0, 0, 0.25, 0, 0, 0), SMOOTH), (s / 4, (0.1, 0, -0.2, 0, 0.018, 0), SMOOTH), (s / 2, (0, 0, 0.2, 0, 0, 0), SMOOTH),
                                        (3 * s / 4, (-0.1, 0, -0.25, 0, 0.014, 0), SMOOTH), (s, (0, 0, 0.25, 0, 0, 0), SMOOTH)]})
    clip("Truck_Drive", {"TruckBody": [(0, z, SMOOTH), (0.22, (0.7, 0, 0.9, 0, 0.06, 0), SMOOTH), (0.45, (-0.5, 0, -0.4, 0, -0.02, 0), SMOOTH), (0.7, (0.5, 0, -1.1, 0, 0.05, 0), SMOOTH),
                                       (0.95, (-0.6, 0, 0.5, 0, -0.03, 0), SMOOTH), (1.2, z, SMOOTH)]}, priority=1)
    # pulling away lifts the nose, braking dips it
    clip("Truck_PullAway", {"TruckBody": beats(0.9, (0.25, (2.2, 0, 0, 0, -0.02, 0), SLOW_DOWN), (0.6, (0.7, 0, 0)))}, loop=False)
    clip("Truck_Brake", {"TruckBody": beats(0.8, (0.2, (-2.0, 0, 0, 0, -0.02, 0), SLOW_DOWN), (0.45, (0.7, 0, 0)))}, loop=False)
    # the driver waves goodbye out of his window
    up = [(0.35, (78, -20, -14)), (0.6, (78, 24, -14)), (0.85, (78, -20, -14)), (1.1, (78, 24, -14)), (1.35, (78, -20, -14)), (1.6, (78, 24, -14)), (1.9, (70, 0, -10))]
    clip("Truck_Wave", {"TruckArm": beats(2.3, *up)}, loop=False)
