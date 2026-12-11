# Single source of truth for the board: parts, values, footprints, nets, schematic placement.
PROJECT = "FYP_Project_Board"
LIB = "FYP_Board"   # project-local symbol/footprint library nickname
POWER = {"GND", "+5V", "+3V3"}
GLOBAL = set()
for n in range(1, 5):
    GLOBAL |= {f"PH{n}_A", f"PH{n}_B", f"RF_CH{n}"}
GLOBAL |= {"LORA_SCK", "LORA_MISO", "LORA_MOSI", "LORA_NSS", "LORA_RST", "LORA_DIO0", "LORA_DIO1",
           "USB_DP", "USB_DN"}

SHEETS = [  # file, name, paper
    ("power_usb.kicad_sch", "Power and USB", "A4"),
    ("mcu.kicad_sch", "ESP32-S3 Controller", "A4"),
    ("combiner_lora.kicad_sch", "Combiner and LoRa Receiver", "A4"),
    ("channel1.kicad_sch", "Phase Shifter Channel 1", "A3"),
    ("channel2.kicad_sch", "Phase Shifter Channel 2", "A3"),
    ("channel3.kicad_sch", "Phase Shifter Channel 3", "A3"),
    ("channel4.kicad_sch", "Phase Shifter Channel 4", "A3"),
]

FP = {
    "R0402": "Resistor_SMD:R_0402_1005Metric",
    "C0402": "Capacitor_SMD:C_0402_1005Metric",
    "C0805": "Capacitor_SMD:C_0805_2012Metric",
    "LED0603": "LED_SMD:LED_0603_1608Metric",
    "SMA": "Connector_Coaxial:SMA_Amphenol_132289_EdgeMount",
    "QFN16": "Package_DFN_QFN:QFN-16-1EP_4x4mm_P0.65mm_EP2.5x2.5mm_ThermalVias",
    "SOT235": "Package_TO_SOT_SMD:SOT-23-5",
    "SOT236": "Package_TO_SOT_SMD:SOT-23-6",
    "SOT223": "Package_TO_SOT_SMD:SOT-223-3_TabPin2",
    "WROOM": "RF_Module:ESP32-S3-WROOM-1",
    "RFM": "RF_Module:HOPERF_RFM9XW_SMD",
    "USBC": "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
    "BTN": "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A",
    "HDR4": "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
    "FUSE": "Fuse:Fuse_1206_3216Metric",
    "WILK": f"{LIB}:Wilkinson_2way_915MHz_JLC04161H",
    "MH": "MountingHole:MountingHole_3.2mm_M3_Pad_Via",
}

parts = []
def P(ref, lib_id, value, fp, sheet, at, nets, mpn="", lcsc="", dnp=False, rot=0, desc=""):
    parts.append(dict(ref=ref, lib_id=lib_id, value=value, fp=fp, sheet=sheet, at=at, rot=rot,
                      nets=nets, mpn=mpn, lcsc=lcsc, dnp=dnp, desc=desc))

def R(ref, val, a, b, sheet, at, rot=0, lcsc="", dnp=False, mpn=""):
    P(ref, "Device:R_Small", val, FP["R0402"], sheet, at, {"1": a, "2": b}, lcsc=lcsc, dnp=dnp, rot=rot, mpn=mpn)
def C(ref, val, a, b, sheet, at, rot=0, fp="C0402", lcsc="", dnp=False, mpn=""):
    P(ref, "Device:C_Small", val, FP[fp], sheet, at, {"1": a, "2": b}, lcsc=lcsc, dnp=dnp, rot=rot, mpn=mpn)

LC = {"100pF": "C1546", "100nF": "C1525", "1uF": "C52923", "10uF": "C15850", "22uF": "C45783",
      "10k": "C25744", "5.1k": "C25905", "1k": "C11702", "0R": "C17168", "100R": "C25076"}

# ---------------- Power and USB (sheet 0) ----------------
s = 0
P("J6", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C (5V in, USB2.0)", FP["USBC"], s, (40, 90),
  {"A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS",
   "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN",
   "A8": None, "B8": None, "SH": "GND"}, mpn="HRO TYPE-C-31-M-12", lcsc="C165948")
R("R9", "5.1k", "CC1", "GND", s, (75, 120), lcsc=LC["5.1k"])
R("R10", "5.1k", "CC2", "GND", s, (85, 120), lcsc=LC["5.1k"])
P("U4", "Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", FP["SOT236"], s, (110, 75),
  {"1": "USB_DP", "6": "USB_DP", "3": "USB_DN", "4": "USB_DN", "5": "VBUS", "2": "GND"},
  mpn="USBLC6-2SC6", lcsc="C7519")
P("F1", "Device:Polyfuse", "1.1A hold", FP["FUSE"], s, (120, 110), {"1": "VBUS", "2": "+5V"},
  mpn="Bourns MF-NSMF110-2", rot=90)
C("C10", "10uF", "+5V", "GND", s, (140, 125), fp="C0805", lcsc=LC["10uF"])
P("U1", "Regulator_Linear:AMS1117-3.3", "AMS1117-3.3", FP["SOT223"], s, (175, 110),
  {"1": "GND", "2": "+3V3", "3": "+5V"}, mpn="AMS1117-3.3", lcsc="C6186")
C("C7", "10uF", "+5V", "GND", s, (155, 125), fp="C0805", lcsc=LC["10uF"])
C("C8", "22uF", "+3V3", "GND", s, (195, 125), fp="C0805", lcsc=LC["22uF"])
C("C9", "100nF", "+3V3", "GND", s, (205, 125), lcsc=LC["100nF"])
R("R11", "1k", "+3V3", "LED_PWR", s, (230, 105), lcsc=LC["1k"])
P("D1", "Device:LED_Small", "PWR (green)", FP["LED0603"], s, (230, 125), {"1": "GND", "2": "LED_PWR"},
  lcsc="C72043", rot=90)
for i, (x, y) in enumerate([(40, 160), (55, 160), (70, 160), (85, 160)]):
    P(f"H{i+1}", "Mechanical:MountingHole_Pad", "M3", FP["MH"], s, (x, y), {"1": "GND"})

# ---------------- MCU (sheet 1) ----------------
s = 1
esp = {"1": "GND", "40": "GND", "41": "GND", "2": "+3V3", "3": "EN",
       "4": "PH1_A", "5": "PH1_B", "6": "PH2_A", "7": "PH2_B", "8": "PH3_A", "9": "PH3_B",
       "10": "PH4_A", "11": "PH4_B", "12": "LORA_DIO0", "17": "LORA_RST", "18": "LORA_NSS",
       "19": "LORA_MOSI", "20": "LORA_SCK", "21": "LORA_MISO", "22": "LORA_DIO1",
       "13": "USB_DN", "14": "USB_DP", "27": "BOOT", "36": "UART_RX", "37": "UART_TX", "23": "LED_STAT"}
for p in ["15", "16", "24", "25", "26", "28", "29", "30", "31", "32", "33", "34", "35", "38", "39"]:
    esp[p] = None
P("U2", "RF_Module:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1-N16R8", FP["WROOM"], s, (140, 100), esp,
  mpn="ESP32-S3-WROOM-1-N16R8", lcsc="C2913202")
C("C5", "10uF", "+3V3", "GND", s, (185, 55), fp="C0805", lcsc=LC["10uF"])
C("C6", "100nF", "+3V3", "GND", s, (195, 55), lcsc=LC["100nF"])
R("R6", "10k", "+3V3", "EN", s, (60, 55), lcsc=LC["10k"])
C("C4", "1uF", "EN", "GND", s, (70, 70), lcsc=LC["1uF"])
P("SW1", "Switch:SW_Push", "RESET", FP["BTN"], s, (50, 80), {"1": "EN", "2": "GND"}, mpn="XKB TS-1187A-B-A-B",
  lcsc="C318884", rot=90)
R("R7", "10k", "+3V3", "BOOT", s, (40, 55), lcsc=LC["10k"])
P("SW2", "Switch:SW_Push", "BOOT", FP["BTN"], s, (30, 80), {"1": "BOOT", "2": "GND"}, mpn="XKB TS-1187A-B-A-B",
  lcsc="C318884", rot=90)
P("J7", "Connector_Generic:Conn_01x04", "UART debug", FP["HDR4"], s, (240, 90),
  {"1": "+3V3", "2": "UART_TX", "3": "UART_RX", "4": "GND"})
R("R8", "1k", "LED_STAT", "LED_STAT_A", s, (230, 130), lcsc=LC["1k"])
P("D2", "Device:LED_Small", "STATUS (green)", FP["LED0603"], s, (230, 150), {"1": "GND", "2": "LED_STAT_A"},
  lcsc="C72043", rot=90)

# ---------------- Combiner and LoRa (sheet 2) ----------------
s = 2
P("W1", f"{LIB}:Wilkinson_2way", "Wilkinson 915MHz", FP["WILK"], s, (60, 60),
  {"1": "RF_W1", "2": "RF_CH1", "3": "RF_CH2"}, desc="On-PCB 2-way Wilkinson, 70.7R lambda/4 arms")
R("R1", "100R", "RF_CH1", "RF_CH2", s, (40, 60), rot=0, lcsc=LC["100R"], mpn="100R 1% 0402 thin-film")
P("W2", f"{LIB}:Wilkinson_2way", "Wilkinson 915MHz", FP["WILK"], s, (60, 100),
  {"1": "RF_W2", "2": "RF_CH3", "3": "RF_CH4"}, desc="On-PCB 2-way Wilkinson, 70.7R lambda/4 arms")
R("R2", "100R", "RF_CH3", "RF_CH4", s, (40, 100), rot=0, lcsc=LC["100R"], mpn="100R 1% 0402 thin-film")
P("W3", f"{LIB}:Wilkinson_2way", "Wilkinson 915MHz", FP["WILK"], s, (110, 80),
  {"1": "RF_SUM", "2": "RF_W1", "3": "RF_W2"}, desc="On-PCB 2-way Wilkinson, 70.7R lambda/4 arms")
R("R3", "100R", "RF_W1", "RF_W2", s, (92, 80), rot=0, lcsc=LC["100R"], mpn="100R 1% 0402 thin-film")
R("R4", "0R", "RF_SUM", "RF_LORA", s, (140, 80), rot=90, lcsc=LC["0R"])
R("R5", "0R", "RF_SUM", "RF_TEST", s, (140, 120), rot=90, lcsc=LC["0R"], dnp=True)
C("C1", "DNP (match)", "RF_LORA", "GND", s, (160, 95), dnp=True)
P("J5", "Connector:Conn_Coaxial", "RF_TEST (VNA)", FP["SMA"], s, (170, 120), {"1": "RF_TEST", "2": "GND"},
  mpn="Amphenol 132289", rot=180)
P("U3", "RF_Module:RFM95W-915S2", "RFM95W-915S2", FP["RFM"], s, (215, 85),
  {"1": "GND", "8": "GND", "10": "GND", "13": "+3V3", "9": "RF_LORA", "2": "LORA_MISO", "3": "LORA_MOSI",
   "4": "LORA_SCK", "5": "LORA_NSS", "6": "LORA_RST", "14": "LORA_DIO0", "15": "LORA_DIO1",
   "7": None, "11": None, "12": None, "16": None}, mpn="HopeRF RFM95W-915S2", rot=180)
C("C2", "100nF", "+3V3", "GND", s, (245, 60), lcsc=LC["100nF"])
C("C3", "10uF", "+3V3", "GND", s, (255, 60), fp="C0805", lcsc=LC["10uF"])

# ---------------- Phase shifter channels (sheets 3..6) ----------------
SW_MPN = "Analog Devices HMC349ALP4CE"
for n in range(1, 5):
    s = 2 + n
    b = 100 * n
    y0 = 120
    A, B = f"PH{n}_A", f"PH{n}_B"
    P(f"J{n}", "Connector:Conn_Coaxial", f"ANT{n} (element {n})", FP["SMA"], s, (25, y0 - 2.54),
      {"1": "RF_IN", "2": "GND"}, mpn="Amphenol 132289")
    C(f"C{b+1}", "100pF", "RF_IN", "A_IN", s, (45, y0 - 15), rot=90, lcsc=LC["100pF"], mpn="100pF C0G 0402")
    def sw(ref, x, ctrl, rfc, rf1, rf2):
        nets = {"1": "+5V", "2": ctrl, "3": rfc, "5": "GND", "9": rf1, "12": rf2,
                "10": "GND", "11": "GND", "17": "GND"}
        for p in ["4", "6", "7", "8", "13", "14", "15", "16"]:
            nets[p] = "GND"
        P(ref, f"{LIB}:HMC349ALP4CE", "HMC349ALP4CE", FP["QFN16"], s, (x, y0), nets, mpn=SW_MPN)
    sw(f"U{n}1", 75, A, "A_IN", "A_DLY1", "A_REF1")
    C(f"C{b+2}", "100pF", "A_REF1", "A_REF2", s, (105, y0 - 15), rot=90, lcsc=LC["100pF"], mpn="100pF C0G 0402")
    C(f"C{b+3}", "100pF", "A_DLY1", "A_DLY2", s, (105, y0 + 15), rot=90, lcsc=LC["100pF"], mpn="100pF C0G 0402")
    sw(f"U{n}2", 140, "A_N", "AB1", "A_REF2", "A_DLY2")
    C(f"C{b+4}", "100pF", "AB1", "AB2", s, (175, y0 - 15), rot=90, lcsc=LC["100pF"], mpn="100pF C0G 0402")
    sw(f"U{n}3", 205, B, "AB2", "B_DLY1", "B_REF1")
    C(f"C{b+5}", "100pF", "B_REF1", "B_REF2", s, (235, y0 - 15), rot=90, lcsc=LC["100pF"], mpn="100pF C0G 0402")
    C(f"C{b+6}", "100pF", "B_DLY1", "B_DLY2", s, (235, y0 + 15), rot=90, lcsc=LC["100pF"], mpn="100pF C0G 0402")
    sw(f"U{n}4", 270, "B_N", "OUT1", "B_REF2", "B_DLY2")
    C(f"C{b+7}", "100pF", "OUT1", f"RF_CH{n}", s, (305, y0 - 15), rot=0, lcsc=LC["100pF"], mpn="100pF C0G 0402")
    P(f"U{n}5", "74xGxx:74AHCT1G04", "74AHCT1G04", FP["SOT235"], s, (110, 215),
      {"1": None, "2": A, "3": "GND", "4": "A_N", "5": "+5V"}, mpn="TI SN74AHCT1G04DBVR")
    P(f"U{n}6", "74xGxx:74AHCT1G04", "74AHCT1G04", FP["SOT235"], s, (240, 215),
      {"1": None, "2": B, "3": "GND", "4": "B_N", "5": "+5V"}, mpn="TI SN74AHCT1G04DBVR")
    for i, x in enumerate([60, 125, 190, 255]):
        C(f"C{b+11+i}", "100pF", "+5V", "GND", s, (x, 75), lcsc=LC["100pF"], mpn="100pF C0G 0402")
    C(f"C{b+15}", "100nF", "+5V", "GND", s, (150, 215), lcsc=LC["100nF"])
    C(f"C{b+16}", "100nF", "+5V", "GND", s, (280, 215), lcsc=LC["100nF"])
    C(f"C{b+17}", "1uF", "+5V", "GND", s, (320, 75), lcsc=LC["1uF"])

# Notes per sheet (x, y, text, size)
NOTES = {
 0: [(20, 30, "USB-C supplies 5 V (power bank or laptop). Polyfuse F1 protects the input.\n"
              "AMS1117-3.3 supplies the ESP32-S3, RFM95W and pull-ups. The HMC349 switches and the\n"
              "74AHCT1G04 inverters run directly from +5 V, as in the prototype.", 2.0)],
 1: [(20, 25, "ESP32-S3-WROOM-1-N16R8. GPIO map identical to the prototype (report Table 3.8):\n"
              "IO4/IO5 = A1/B1, IO6/IO7 = A2/B2, IO15/IO16 = A3/B3, IO17/IO18 = A4/B4 (A = 90 deg, B = 180 deg stage).\n"
              "RFM95W: SCK IO12, MISO IO13, MOSI IO11, NSS IO10, RESET IO9, DIO0 IO8 (DIO1 IO14 added).\n"
              "USB uses the native USB-Serial/JTAG of the ESP32-S3 (IO19/IO20): enable 'USB CDC On Boot'.\n"
              "GPIO33-37 (octal PSRAM) and strapping pins 0/45/46 are not used for outputs.", 1.8)],
 2: [(20, 25, "Four-way combiner = three on-PCB Wilkinson dividers (W1-W3), mirror-symmetric so all\n"
              "four channel paths are equal length. Arms: 70.7 ohm microstrip, lambda/4 at 915 MHz.\n"
              "R4 (0R) routes the sum to the RFM95W. To measure a channel on a VNA, remove R4 and fit R5\n"
              "(0R) so the sum goes to the RF_TEST SMA (J5). C1 is an optional shunt matching position.", 1.8)],
}
for n in range(1, 5):
    NOTES[2 + n] = [(20, 25,
        f"Two-bit switched-line phase shifter, channel {n} (element {n}). Stage A = 90 deg, stage B = 180 deg.\n"
        "Delay lines are 50 ohm microstrip on the PCB (L1 over solid GND on L2, JLC04161H-7628 stackup):\n"
        "  A_DLY2 is 45.0 mm longer than A_REF2 (90 deg), B_DLY2 is 90.0 mm longer than B_REF2 (180 deg).\n"
        "The second switch of each stage is rotated 180 deg on the PCB so both paths are planar; its CTRL\n"
        "is therefore driven by an inverter (74AHCT1G04): logic 1 on PHn_A / PHn_B inserts the delay,\n"
        "exactly as in the prototype firmware. EN is tied low (switch always enabled).\n"
        "Every HMC349 RF port is DC-blocked by a 100 pF capacitor, as the datasheet requires.", 2.0)]
