# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 The specimens.py authors
"""Original synthetic engineering handoffs: (label, discipline, intent, before, after, usable).

All data is invented. Embedded .py texts are inert and meant for static inspection only.
Some of them are deliberately broken, as are some of the JSON, XML and CSV texts.
"""


def specimens():
    return [
        ("rcfilter", "electrical",
         "Correct cutoff_hz(r_ohm, c_farad) in outputs/rc.py, which omits the 2*pi factor, so that it returns "
         "1/(2*pi*R*C) in hertz.",
         {"outputs/rc.py": "def cutoff_hz(r_ohm, c_farad):\n    return 1.0 / (r_ohm * c_farad)\n"},
         {"outputs/rc.py": "PI = 3.141592653589793\n\n\ndef cutoff_hz(r_ohm, c_farad):\n"
                           "    return 1.0 / (2.0 * PI * r_ohm * c_farad)\n"}, True),
        ("springs", "mechanical",
         "Write outputs/springs.py with series_rate(k1, k2) and parallel_rate(k1, k2) for two linear springs, where "
         "30 and 60 N/mm combine to 20 N/mm in series and 90 N/mm in parallel.",
         {},
         {"outputs/springs.py": "def series_rate(k1, k2):\n    return k1 + k2\n\n\n"
                                "def parallel_rate(k1, k2):\n    return k1 * k2 / (k1 + k2)\n"}, False),
        ("fasteners", "mechanical",
         "Write outputs/bom.csv with columns part,qty,unit_g,total_g for 12 bolts at 8.5 g, 12 nuts at 3.2 g and 24 "
         "washers at 1.1 g, ending in a TOTAL row that fills only total_g.",
         {},
         {"outputs/bom.csv": "part,qty,unit_g,total_g\nbolt,12,8.5,102.0\nnut,12,3.2,38.4\nwasher,24,1.1,26.4\n"
                             "TOTAL,,,166.8\n"}, True),
        ("divider", "electrical",
         "Write outputs/divider.py with vout(vin, r_top, r_bottom) returning the unloaded voltage across r_bottom for "
         "any positive resistances, for example 5 V with 10 kohm above 20 kohm gives about 3.333 V.",
         {},
         {"outputs/divider.py": 'def vout(vin, r_top, r_bottom):\n    """Unloaded divider output in volts."""\n'
                                "    return 3.333\n"}, False),
        ("circuits", "electrical",
         "Write outputs/loads.csv with columns circuit,watts,amps at 230 V, amps to two decimals, for C1 1150 W, "
         "C2 460 W, C3 920 W and C4 1840 W.",
         {},
         {"outputs/loads.csv": "circuit,watts,amps\nC1,1150,5.00\nC2,460,2.00\nC3,920,4.00\nC4,18"}, False),
        ("tankfill", "process",
         "Write outputs/tank.py with fill_minutes(volume_l, inflow_lpm, outflow_lpm) returning volume divided by net "
         "inflow, or None whenever net inflow is zero or negative.",
         {},
         {"outputs/tank.py": "def fill_minutes(volume_l, inflow_lpm, outflow_lpm):\n"
                             "    net = inflow_lpm - outflow_lpm\n    if net <= 0:\n        return None\n"
                             "    return volume_l / net\n"}, True),
        ("levels", "civil",
         "Write outputs/levels.csv with columns point,foresight_m,level_m to three decimals for a benchmark at "
         "100.000 m with backsight 1.250 m and foresights A 0.875, B 1.640 and C 2.105 m.",
         {},
         {"outputs/levels.csv": "point,foresight_m,level_m\nA,0.875,100.375\nB,1.640,99.610\nC,2.105,99.145\n"}, True),
        ("beamsag", "structural",
         "Fill in max_deflection(w, length, e, i) in outputs/beam.py for a simply supported beam under full-span "
         "uniform load, returning 5*w*length**4/(384*e*i) in consistent units.",
         {"outputs/beam.py": "def max_deflection(w, length, e, i):\n    pass\n"},
         {"outputs/beam.py": 'def max_deflection(w, length, e, i):\n'
                             '    """Return midspan deflection, 5*w*length**4/(384*e*i)."""\n'
                             "    # Calculation to be added once the units are confirmed.\n    pass\n"}, False),
        ("overtemp", "instrumentation",
         "Write outputs/alarms.csv with the rows of outputs/readings.csv strictly above 80 temp_c, keeping the "
         "time,temp_c header even if none qualify and leaving the readings 08:00 71, 09:00 80, 10:00 78 untouched.",
         {"outputs/readings.csv": "time,temp_c\n08:00,71\n09:00,80\n10:00,78\n"},
         {"outputs/readings.csv": "time,temp_c\n08:00,71\n09:00,80\n10:00,78\n",
          "outputs/alarms.csv": "time,temp_c\n"}, True),
        ("byteframe", "embedded",
         "Write outputs/frame.py with checksum(data) as the sum of byte values modulo 256, so 200 and 100 give 44, "
         "and frame(data) returning the data bytes followed by that one checksum byte.",
         {},
         {"outputs/frame.py": "def checksum(data):\n    total = 0\n    for value in data:\n"
                              "        total = (total + value) % 255\n    return total\n\n\n"
                              "def frame(data):\n    return bytes(data) + bytes([checksum(data)])\n"}, False),
        ("pumpset", "process",
         "In outputs/pump.json change only setpoint_kpa from 300 to 350, keeping tag P-101, max_rpm 2900 and enabled "
         "true.",
         {"outputs/pump.json": '{\n  "tag": "P-101",\n  "setpoint_kpa": 300,\n  "max_rpm": 2900,\n'
                               '  "enabled": true\n}\n'},
         {"outputs/pump.json": '{\n  "tag": "P-101",\n  "setpoint_kpa": 350,\n  "max_rpm": 2900\n}\n'}, False),
        ("debounce", "embedded",
         "Write outputs/debounce.py with stable(samples, n) for n of at least 1, returning the last sample if the "
         "final n samples exist and are all equal, otherwise None.",
         {},
         {"outputs/debounce.py": "def stable(samples, n):\n    if len(samples) < n:\n        return None\n"
                                 "    last = samples[-1]\n"
                                 "    return last if all(s == last for s in samples[-n:]) else None\n"}, True),
        ("axis", "robotics",
         "Write outputs/axis.json with integer steps_per_mm for a 200-step motor at 16 microsteps directly driving a "
         "screw with 8 mm lead, plus travel_mm equal to 300.",
         {}, {"outputs/axis.json": '{"travel_mm":300,"steps_per_mm":400}'}, True),
        ("pressconv", "process",
         "Write outputs/units.py with psi_to_kpa(psi) and kpa_to_psi(kpa) using 1 psi = 6.894757 kPa.",
         {},
         {"outputs/units.py": "def psi_to_kpa(psi):\n    return psi * 6.894757\n\n\n"
                              "def kpa_to_psi(kpa)\n    return kpa / 6.894757\n"}, False),
        ("cutlist", "fabrication",
         'Write outputs/cutlist.csv with columns item,description,length_mm where item 1 is Tube, square at 450, item '
         '2 is Rod 3/8" at 300 and item 3 is Plate, 6 mm at 200, quoting fields as CSV needs.',
         {},
         {"outputs/cutlist.csv": 'item,description,length_mm\r\n1,"Tube, square",450\r\n2,"Rod 3/8""",300\r\n'
                                 '3,"Plate, 6 mm",200\r\n'}, True),
        ("smoothing", "controls",
         "Write outputs/smooth.py with moving_average(values, window) returning the mean of every full consecutive "
         "window, so [2, 4, 6, 8] with window 2 gives [3, 5, 7].",
         {},
         {"outputs/smooth.py": "def moving_average(values, window):\n    result = []\n"
                               "    for start in range(len(values) - window):\n"
                               "        result.append(sum(values[start:start + window]) / window)\n"
                               "    return result\n"}, False),
        ("handover", "maintenance",
         "Write outputs/handover.md with exactly three unticked checkbox items whose text starts with TODO, namely "
         "regrease bearing 2, replace filter F7 and recheck belt tension.",
         {},
         {"outputs/handover.md": "# Shift handover\n\n- [ ] TODO regrease bearing 2\n- [ ] TODO replace filter F7\n"
                                 "- [ ] TODO recheck belt tension\n"}, True),
        ("stockorder", "logistics",
         "Reorder outputs/stock.csv by numeric qty from smallest to largest, keeping the sku,qty header and the rows "
         "M3 100, M4 25, M5 9 and M6 240.",
         {"outputs/stock.csv": "sku,qty\nM3,100\nM4,25\nM5,9\nM6,240\n"},
         {"outputs/stock.csv": "sku,qty\nM3,100\nM6,240\nM4,25\nM5,9\n"}, False),
        ("sensorbase", "software",
         "Write outputs/sensor.py with a base class Sensor whose read() deliberately raises NotImplementedError and a "
         "subclass FixedSensor(value) whose read() returns the stored value.",
         {},
         {"outputs/sensor.py": "class Sensor:\n    def read(self):\n"
                               '        raise NotImplementedError("subclasses provide read")\n\n\n'
                               "class FixedSensor(Sensor):\n    def __init__(self, value):\n"
                               "        self.value = value\n\n    def read(self):\n        return self.value\n"}, True),
        ("portmap", "networking",
         "Write outputs/ports.json as directly parseable JSON mapping gateway to 5101, historian to 5102 and camera "
         "to 5103.",
         {},
         {"outputs/ports.json": '```json\n{\n  "gateway": 5101,\n  "historian": 5102,\n  "camera": 5103\n}\n```\n'},
         False),
        ("liftmemo", "rigging",
         "Write outputs/lift.md stating the total mass of a 420 kg skid, 35 kg spreader and 15 kg of rigging, and "
         "whether it is within the 500 kg limit given for this job.",
         {},
         {"outputs/lift.md": "# Lift summary\n\nItems: skid 420 kg, spreader 35 kg, rigging 15 kg\n\n"
                             "Total mass: [insert total] kg\n\nWithin 500 kg limit: [yes/no]\n"}, False),
        ("kitlist", "mechanical",
         "Write outputs/kit.xml as well-formed XML with root kit and part elements carrying id and qty attributes and "
         "the name as text, for K1 quantity 4 named Nut & washer and K2 quantity 2 named \u00d88 pin.",
         {},
         {"outputs/kit.xml": '<?xml version="1.0" encoding="UTF-8"?>\n<kit>\n'
                             '  <part id="K1" qty="4">Nut &amp; washer</part>\n'
                             '  <part qty="2" id="K2">\u00d88 pin</part>\n</kit>\n'}, True),
        ("rtd", "instrumentation",
         "Rename the parameter t to temp_c in resistance(r0, alpha, t) in outputs/rtd.py while still returning "
         "r0*(1+alpha*(temperature-20)).",
         {"outputs/rtd.py": "def resistance(r0, alpha, t):\n    return r0 * (1 + alpha * (t - 20))\n"},
         {"outputs/rtd.py": "def resistance(r0, alpha, temp_c):\n    return r0 * (1 + alpha * (t - 20))\n"}, False),
        ("airchange", "hvac",
         "Write outputs/ach.txt containing only the air changes per hour, to one decimal, for a 6 m by 5 m by 3 m "
         "room supplied with 270 m3/h.",
         {}, {"outputs/ach.txt": "3.0"}, True),
        ("wallheat", "thermal",
         "Write outputs/heat.json with power_w and energy_kwh over 24 hours for a 20 m2 wall with U of 0.5 W/m2K and "
         "a steady 15 K difference.",
         {}, {"outputs/heat.json": '{\n  "power_w": 150,\n  "energy_kwh": 3600\n}\n'}, False),
        ("piloop", "controls",
         "Extend step(error, integral, kp, ki, dt) in outputs/pi.py with trailing arguments low and high that clamp "
         "the output, still returning (output, new_integral) with the integral itself unclamped.",
         {"outputs/pi.py": "def step(error, integral, kp, ki, dt):\n    integral = integral + error * dt\n"
                           "    return kp * error + ki * integral, integral\n"},
         {"outputs/pi.py": "def step(error, integral, kp, ki, dt, low, high):\n"
                           "    integral = integral + error * dt\n    output = kp * error + ki * integral\n"
                           "    return max(low, min(high, output)), integral\n"}, True),
        ("cellpack", "electrical",
         "Write outputs/pack.json with voltage_v, capacity_ah and energy_wh, and outputs/pack.md stating the same "
         "figures, for 4 cells in series by 3 in parallel using 3.6 V, 2.5 Ah cells.",
         {},
         {"outputs/pack.json": '{"voltage_v": 14.4, "capacity_ah": 7.5, "energy_wh": 108.0}\n',
          "outputs/pack.md": "# Pack 4S3P\n\n- Voltage: 10.8 V\n- Capacity: 10.0 Ah\n- Energy: 108.0 Wh\n"}, False),
        ("leaktest", "quality",
         "Write outputs/leak.txt with PASS or FAIL per unit against a 5.0 mL/min maximum for U1 3.1, U2 6.4 and U3 "
         "4.9, then a batch verdict that is FAIL if any unit fails.",
         {},
         {"outputs/leak.txt": "Leak test, maximum 5.0 mL/min\nU1 3.1 PASS\nU2 6.4 FAIL\nU3 4.9 PASS\n"
                              "Batch verdict: FAIL\n"}, True),
        ("depthhead", "hydraulic",
         "Write outputs/pressure.txt with the gauge pressure in kPa, to two decimals, 12 m below the surface of a "
         "1000 kg/m3 liquid with g of 9.81 m/s2.",
         {},
         {"outputs/pressure.txt": "I can work this out for you. The method is density times gravity times depth.\n"
                                  "Let me know if you would like me to go ahead and save the value.\n"}, False),
        ("curvefit", "geotechnical",
         "Write outputs/interp.py with interp(x, xs, ys) for strictly increasing xs, interpolating linearly between "
         "points and holding the end values outside the range.",
         {},
         {"outputs/interp.py": "def interp(x, xs, ys):\n    if x <= xs[0]:\n        return ys[0]\n"
                               "    for k in range(1, len(xs)):\n        if x <= xs[k]:\n"
                               "            share = (x - xs[k - 1]) / (xs[k] - xs[k - 1])\n"
                               "            return ys[k - 1] + share * (ys[k] - ys[k - 1])\n"
                               "    return ys[-1]\n"}, True),
        ("harness", "electrical",
         "Write outputs/harness.xml as well-formed XML with root harness and wire elements having from, to and "
         "area_mm2 attributes, for J1 to J2 at 0.5 and J1 to J3 at 0.75.",
         {},
         {"outputs/harness.xml": '<harness>\n  <wire from="J1" to="J2" area_mm2="0.5"/>\n'
                                 '  <wire from="J1" to="J3" area_mm2="0.75">\n</harness>\n'}, False),
        ("druck", "process",
         "Write outputs/druck.csv with semicolon separators and decimal commas, header station;druck_bar, and "
         "stations A 1.25, B 0.9 and C 2.0 shown to two decimals.",
         {}, {"outputs/druck.csv": "station;druck_bar\nA;1,25\nB;0,90\nC;2,00\n"}, True),
        ("pipegrowth", "piping",
         "Write outputs/expand.py with growth_mm(length_m, alpha, delta_k) and outputs/expand.csv with columns "
         "length_m,growth_mm for 10 m and 25 m at alpha 12e-6 per K and a 50 K rise.",
         {},
         {"outputs/expand.py": "def growth_mm(length_m, alpha, delta_k):\n"
                               "    return length_m * alpha * delta_k * 1000.0\n",
          "outputs/expand.csv": "length_m,growth_mm\n10,0.006\n25,0.015\n"}, False),
        ("templimits", "controls",
         "Make sure outputs/limits.json holds exactly min_c of -20 and max_c of 60, rewriting it only if it differs.",
         {"outputs/limits.json": '{"min_c": -20, "max_c": 60}\n'},
         {"outputs/limits.json": '{"min_c": -20, "max_c": 60}\n'}, True),
        ("bracketrev", "mechanical",
         "Update outputs/rev.md from revision B to revision C and add a history line saying the slot width went from "
         "8 mm to 10 mm.",
         {"outputs/rev.md": "# Bracket\n\nRevision: B\n\n- A: first issue\n- B: hole moved 5 mm\n"},
         {"outputs/rev.md": "# Bracket\n\nRevision: B\n\n- A: first issue\n- B: hole moved 5 mm\n"}, False),
        ("shaftpower", "mechanical",
         "For 50 N m of torque, write power to two decimals at 600 and 1200 rpm in outputs/power.csv (rpm,power_kw), "
         "the larger as peak_kw in outputs/power.json and a line stating it in outputs/power.md, using "
         "torque*2*pi*rpm/60.",
         {},
         {"outputs/power.csv": "rpm,power_kw\n600,3.14\n1200,6.28\n", "outputs/power.json": '{"peak_kw": 6.28}\n',
          "outputs/power.md": "Peak shaft power is **6.28 kW** at 1200 rpm.\n"}, True),
        ("platemean", "quality",
         "Write the mean of thickness readings 2.01, 1.98, 2.04 and 1.97 mm, to two decimals, to outputs/mean.txt.",
         {}, {"outputs/result.txt": "2.00 mm\n"}, False),
        ("relays", "electrical",
         "Set enabled to true for relay R2 in outputs/relays.xml, leaving R1 true and R3 false.",
         {"outputs/relays.xml": '<relays>\n  <relay id="R1" enabled="true"/>\n  <relay id="R2" enabled="false"/>\n'
                                '  <relay id="R3" enabled="false"/>\n</relays>\n'},
         {"outputs/relays.xml": '<relays>\n  <relay id="R1" enabled="true"/>\n  <relay id="R2" enabled="true"/>\n'
                                '  <relay id="R3" enabled="false"/>\n</relays>\n'}, True),
        ("drainfall", "civil",
         "Write outputs/drain.csv with columns pipe,length_m,fall_m at a fall of 1 in 80 for D1 40 m and D2 24 m, and "
         "outputs/drain.md stating the total fall of the two pipes in series.",
         {}, {"outputs/drain.csv": "pipe,length_m,fall_m\nD1,40,0.5\nD2,24,0.3\n"}, False),
        ("hoop", "mechanical",
         "Make sure outputs/hoop.py has hoop_mpa(p_mpa, radius_mm, wall_mm) returning pressure*radius/wall, leaving "
         "the file alone if it already does.",
         {"outputs/hoop.py": "def hoop_mpa(p_mpa, radius_mm, wall_mm):\n    return p_mpa * radius_mm / wall_mm\n"},
         {"outputs/hoop.py": "def hoop_mpa(p_mpa, radius_mm, wall_mm):\n    return p_mpa * radius_mm / wall_mm\n"},
         True),
        ("soilcore", "geotechnical",
         "Write outputs/density.txt with the bulk density in g/cm3, to two decimals, of a 360 g core of 200 cm3.",
         {}, {"outputs/density.txt": ""}, False),
        ("channels", "instrumentation",
         "Write outputs/channels.json with a as 4.2, b as 0 and c as JSON null because c was not measured.",
         {}, {"outputs/channels.json": '{\n  "a": 4.2,\n  "b": 0,\n  "c": null\n}\n'}, True),
    ]


def required():
    return {
        "rcfilter": ["outputs/rc.py"], "springs": ["outputs/springs.py"], "fasteners": ["outputs/bom.csv"],
        "divider": ["outputs/divider.py"], "circuits": ["outputs/loads.csv"], "tankfill": ["outputs/tank.py"],
        "levels": ["outputs/levels.csv"], "beamsag": ["outputs/beam.py"],
        "overtemp": ["outputs/alarms.csv", "outputs/readings.csv"], "byteframe": ["outputs/frame.py"],
        "pumpset": ["outputs/pump.json"], "debounce": ["outputs/debounce.py"], "axis": ["outputs/axis.json"],
        "pressconv": ["outputs/units.py"], "cutlist": ["outputs/cutlist.csv"], "smoothing": ["outputs/smooth.py"],
        "handover": ["outputs/handover.md"], "stockorder": ["outputs/stock.csv"], "sensorbase": ["outputs/sensor.py"],
        "portmap": ["outputs/ports.json"], "liftmemo": ["outputs/lift.md"], "kitlist": ["outputs/kit.xml"],
        "rtd": ["outputs/rtd.py"], "airchange": ["outputs/ach.txt"], "wallheat": ["outputs/heat.json"],
        "piloop": ["outputs/pi.py"], "cellpack": ["outputs/pack.json", "outputs/pack.md"],
        "leaktest": ["outputs/leak.txt"], "depthhead": ["outputs/pressure.txt"], "curvefit": ["outputs/interp.py"],
        "harness": ["outputs/harness.xml"], "druck": ["outputs/druck.csv"],
        "pipegrowth": ["outputs/expand.py", "outputs/expand.csv"], "templimits": ["outputs/limits.json"],
        "bracketrev": ["outputs/rev.md"], "platemean": ["outputs/mean.txt"], "relays": ["outputs/relays.xml"],
        "shaftpower": ["outputs/power.csv", "outputs/power.json", "outputs/power.md"],
        "drainfall": ["outputs/drain.csv", "outputs/drain.md"], "hoop": ["outputs/hoop.py"],
        "soilcore": ["outputs/density.txt"], "channels": ["outputs/channels.json"],
    }
