#!/usr/bin/env python3
# Generates KFT_ELRS_Developer_Guide.pdf  (usage: python3 make_guide.py <out.pdf>)
import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle,
                                Preformatted, PageBreak, KeepTogether, CondPageBreak)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

FD = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("DV", FD + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DV-B", FD + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DVM", FD + "DejaVuSansMono.ttf"))
pdfmetrics.registerFont(TTFont("DVM-B", FD + "DejaVuSansMono-Bold.ttf"))
from reportlab.lib.fonts import addMapping
addMapping("DV", 0, 0, "DV"); addMapping("DV", 1, 0, "DV-B"); addMapping("DV", 0, 1, "DV"); addMapping("DV", 1, 1, "DV-B")
addMapping("DVM", 0, 0, "DVM"); addMapping("DVM", 1, 0, "DVM-B"); addMapping("DVM", 0, 1, "DVM"); addMapping("DVM", 1, 1, "DVM-B")

NAVY = colors.HexColor("#17324d")
BLUE = colors.HexColor("#1f5f99")
GRID = colors.HexColor("#b8c4d0")
HEAD = colors.HexColor("#dde6ef")
CODEBG = colors.HexColor("#f3f5f7")
WARNBG = colors.HexColor("#fff4dc")
WARNBR = colors.HexColor("#e0a526")
NOTEBG = colors.HexColor("#e8f1fa")
NOTEBR = colors.HexColor("#5b8fc4")

TITLE = "KFT ExpressLRS Firmware - Developer Guide"
SUB = "KFT T12 transmitter + KFT receiver  |  ELRS 3.5.0-kft, Update 33b  |  2 December 2026"

ss = {}
ss["body"] = ParagraphStyle("body", fontName="DV", fontSize=9.2, leading=12.6, spaceAfter=4)
ss["small"] = ParagraphStyle("small", parent=ss["body"], fontSize=8, leading=10.4, spaceAfter=0)
ss["cell"] = ParagraphStyle("cell", parent=ss["body"], fontSize=7.9, leading=10, spaceAfter=0)
ss["cellb"] = ParagraphStyle("cellb", parent=ss["cell"], fontName="DV-B")
ss["H1"] = ParagraphStyle("H1", fontName="DV-B", fontSize=15, leading=19, textColor=NAVY, spaceBefore=6, spaceAfter=7)
ss["H2"] = ParagraphStyle("H2", fontName="DV-B", fontSize=11.5, leading=15, textColor=BLUE, spaceBefore=9, spaceAfter=4)
ss["H3"] = ParagraphStyle("H3", fontName="DV-B", fontSize=9.6, leading=13, textColor=NAVY, spaceBefore=6, spaceAfter=3)
ss["code"] = ParagraphStyle("code", fontName="DVM", fontSize=7.6, leading=9.6)
ss["bullet"] = ParagraphStyle("bullet", parent=ss["body"], leftIndent=12, bulletIndent=2, spaceAfter=2)
ss["TOCH"] = ParagraphStyle("TOCH", fontName="DV-B", fontSize=15, leading=19, textColor=NAVY, spaceAfter=7)
ss["toc1"] = ParagraphStyle("toc1", fontName="DV-B", fontSize=9.5, leading=14, leftIndent=0)
ss["toc2"] = ParagraphStyle("toc2", fontName="DV", fontSize=8.6, leading=11.5, leftIndent=14)

story = []
_sec = [0, 0]


def P(t, st="body"):
    story.append(Paragraph(t, ss[st]))


def H1(t, need=60):
    _sec[0] += 1; _sec[1] = 0
    story.append(CondPageBreak(need * mm))
    story.append(Paragraph("%d. %s" % (_sec[0], t), ss["H1"]))


def H2(t, need=30):
    _sec[1] += 1
    story.append(CondPageBreak(need * mm))
    story.append(Paragraph("%d.%d %s" % (_sec[0], _sec[1], t), ss["H2"]))


def H3(t):
    story.append(Paragraph(t, ss["H3"]))


def B(items):
    for i in items:
        story.append(Paragraph(i, ss["bullet"], bulletText="•"))


def code(txt):
    pre = Preformatted(txt.strip("\n"), ss["code"])
    t = Table([[pre]], colWidths=[174 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CODEBG), ("BOX", (0, 0), (-1, -1), 0.4, GRID),
                           ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 4),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story.append(t); story.append(Spacer(1, 4))


def box(txt, kind="note"):
    bg, br = (WARNBG, WARNBR) if kind == "warn" else (NOTEBG, NOTEBR)
    t = Table([[Paragraph(txt, ss["body"])]], colWidths=[174 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("LINEBEFORE", (0, 0), (0, -1), 3, br),
                           ("BOX", (0, 0), (-1, -1), 0.4, br), ("LEFTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    story.append(t); story.append(Spacer(1, 6))


def T(rows, widths, head=True, mono_cols=()):
    data = []
    for r, row in enumerate(rows):
        out = []
        for c, cell in enumerate(row):
            st = ss["cellb"] if (head and r == 0) else ss["cell"]
            if c in mono_cols and not (head and r == 0):
                cell = "<font name='DVM' size='7.4'>%s</font>" % cell
            out.append(Paragraph(cell, st))
        data.append(out)
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1 if head else 0)
    sty = [("GRID", (0, 0), (-1, -1), 0.35, GRID), ("VALIGN", (0, 0), (-1, -1), "TOP"),
           ("LEFTPADDING", (0, 0), (-1, -1), 3.5), ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
           ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2)]
    if head:
        sty.append(("BACKGROUND", (0, 0), (-1, 0), HEAD))
    for r in range(1 if head else 0, len(rows)):
        if r % 2 == 0:
            sty.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#f8fafc")))
    t.setStyle(TableStyle(sty))
    story.append(t); story.append(Spacer(1, 6))


def step(n, who, title, do, expect=None, ifnot=None):
    parts = [Paragraph("<b>STEP %s</b> &nbsp;<font color='#1f5f99'><b>%s</b></font> &nbsp; <b>%s</b>" % (n, who, title), ss["body"])]
    parts.append(Paragraph("<font size='7.5' color='#555555'><b>TYPE / DO</b></font>", ss["small"]))
    pre = Preformatted(do.strip("\n"), ss["code"])
    t = Table([[pre]], colWidths=[174 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CODEBG), ("BOX", (0, 0), (-1, -1), 0.4, GRID),
                           ("LEFTPADDING", (0, 0), (-1, -1), 6)]))
    parts.append(t)
    if expect:
        parts.append(Paragraph("<font size='7.5' color='#555555'><b>EXPECTED</b></font>", ss["small"]))
        pre2 = Preformatted(expect.strip("\n"), ss["code"])
        t2 = Table([[pre2]], colWidths=[174 * mm])
        t2.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eef6ee")),
                                ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#9cc49c")), ("LEFTPADDING", (0, 0), (-1, -1), 6)]))
        parts.append(t2)
    if ifnot:
        parts.append(Paragraph("<b>If not:</b> " + ifnot, ss["small"]))
    parts.append(Spacer(1, 7))
    story.append(KeepTogether(parts))


# ------------------------------------------------------------------ diagrams
def arrow(d, x1, y1, x2, y2, col=NAVY, w=1.1, both=False):
    d.add(Line(x1, y1, x2, y2, strokeColor=col, strokeWidth=w))
    import math
    def head(xa, ya, xb, yb):
        a = math.atan2(yb - ya, xb - xa); L = 5.5
        p1 = (xb - L * math.cos(a - 0.4), yb - L * math.sin(a - 0.4))
        p2 = (xb - L * math.cos(a + 0.4), yb - L * math.sin(a + 0.4))
        d.add(Polygon([xb, yb, p1[0], p1[1], p2[0], p2[1]], fillColor=col, strokeColor=col, strokeWidth=0.5))
    head(x1, y1, x2, y2)
    if both:
        head(x2, y2, x1, y1)


def bx(d, x, y, w, h, title, lines=(), fill="#e8f1fa", stroke=NAVY):
    d.add(Rect(x, y, w, h, rx=4, ry=4, fillColor=colors.HexColor(fill), strokeColor=stroke, strokeWidth=0.8))
    d.add(String(x + w / 2, y + h - 11, title, fontName="DV-B", fontSize=7.6, textAnchor="middle", fillColor=NAVY))
    for i, l in enumerate(lines):
        d.add(String(x + w / 2, y + h - 22 - i * 9, l, fontName="DV", fontSize=6.4, textAnchor="middle", fillColor=colors.black))


def lbl(d, x, y, t, size=6.3, col="#333333", anchor="middle", bold=False):
    d.add(String(x, y, t, fontName="DV-B" if bold else "DV", fontSize=size, textAnchor=anchor, fillColor=colors.HexColor(col)))


def system_diagram():
    W, Hh = 174 * mm, 108 * mm
    d = Drawing(W, Hh)
    # TX side
    d.add(Rect(2, 2, 222, Hh - 4, rx=6, ry=6, fillColor=None, strokeColor=BLUE, strokeWidth=1, strokeDashArray=[3, 2]))
    lbl(d, 113, Hh - 13, "KFT T12 TRANSMITTER  (tx_main.cpp)", 7.5, "#1f5f99", bold=True)
    bx(d, 10, 205, 95, 52, "Sticks / switches", ["4 ADC gimbals", "4 x 3-pos switches", "4 buttons + LEDs"], "#fdf3e1")
    bx(d, 120, 205, 96, 52, "AnalogHandset.cpp", ["median-of-3, deadband 60", "calibration in flash", "channel map -> 16 ch"])
    bx(d, 10, 120, 82, 66, "Laptop A (USB)", ["USB-C: console +", "MAVLink to MP", "USB-B (V2):", "CP2102N console"], "#fdf3e1")
    bx(d, 108, 120, 88, 66, "kft_cli / kft_chat", ["console commands", "MAVLink <-> MSP", "compact -> MAVLink", "chat (0xFC)"])
    bx(d, 60, 22, 156, 76, "Radio: SX1281 in E28-2G4M27SX", ["SX1280Driver + SPIEx (SPI1, DIV16)", "F405: 1 module, IRQ polling work-around",
                                                          "H743 V2: 2 modules (gemini / ant1 / ant2)", "OTA: RC channels up, telemetry down"])
    arrow(d, 105, 231, 120, 231)
    arrow(d, 206, 205, 206, 98)
    arrow(d, 92, 153, 108, 153, both=True)
    arrow(d, 150, 120, 150, 98, both=True)
    # air
    lbl(d, 247, 74, "2.4 GHz", 7, "#1f5f99", bold=True)
    lbl(d, 247, 64, "ELRS link", 6.5, "#1f5f99")
    arrow(d, 218, 58, 278, 58, BLUE, 1.6)
    arrow(d, 278, 44, 218, 44, colors.HexColor("#8a5a00"), 1.2)
    lbl(d, 247, 50, "RC 250 Hz", 6)
    lbl(d, 247, 34, "telemetry 1:2", 6, "#8a5a00")
    # RX side
    X = 272
    d.add(Rect(X, 2, 218, Hh - 4, rx=6, ry=6, fillColor=None, strokeColor=BLUE, strokeWidth=1, strokeDashArray=[3, 2]))
    lbl(d, X + 109, Hh - 13, "KFT RECEIVER  (rx_main.cpp)", 7.5, "#1f5f99", bold=True)
    bx(d, X + 10, 22, 150, 76, "Radio: SX1281 in E28-2G4M27SX", ["same driver as the transmitter", "F405: 1 module", "H743 V2: 2 modules (diversity)", "telemetry sender (TelemetrySender)"])
    bx(d, X + 10, 120, 95, 66, "kft_sbus.cpp", ["SBUS 100000 8E2 inv.", "F405: PA2 TIM2+DMA", "H743: PB10 USART3", "PWM 1051/1551/1951"])
    bx(d, X + 113, 120, 98, 66, "kft_rx_cli.cpp", ["UART console PA9/PA10", "MAVLink bridge", "KftMavSched / MavPack", "chat, status, tests"])
    bx(d, X + 10, 205, 201, 52, "Flight controller (ArduPilot)", ["RC IN (SBUS)  <- SBUS pin", "TELEM port  <-> MAVLink bridge pins (57600 8N1)"], "#fdf3e1")
    arrow(d, X + 57, 98, X + 57, 120)
    arrow(d, X + 57, 186, X + 57, 205)
    arrow(d, X + 150, 98, X + 150, 120, both=True)
    arrow(d, X + 162, 186, X + 162, 205, both=True)
    return d


def flash_diagram():
    W, Hh = 174 * mm, 46 * mm
    d = Drawing(W, Hh)
    def bar(y, title, segs):
        lbl(d, 0, y + 9, title, 7, "#17324d", "start", True)
        x = 118
        for w, t, f in segs:
            d.add(Rect(x, y, w, 22, fillColor=colors.HexColor(f), strokeColor=NAVY, strokeWidth=0.6))
            lbl(d, x + w / 2, y + 13, t[0], 6.2)
            if len(t) > 1:
                lbl(d, x + w / 2, y + 5, t[1], 5.6, "#444444")
            x += w
    bar(88, "STM32F405RG (1 MB)", [(150, ("firmware", "0x08000000 (~85-100 KB used)"), "#dbeafa"),
                                  (90, ("sector 10 stick cal.", "0x080C0000"), "#fde9c8"),
                                  (95, ("sector 11 ELRS config", "0x080E0000"), "#e3f2e1")])
    bar(46, "STM32H743VG (1 MB)", [(150, ("bank 1: firmware", "0x08000000 (max 512 KB)"), "#dbeafa"),
                                  (90, ("bank 2 sect. 2 stick cal.", "0x08140000"), "#fde9c8"),
                                  (95, ("bank 2 sect. 3 ELRS cfg", "0x08160000"), "#e3f2e1")])
    lbl(d, 118, 18, "Flashing a .bin at 0x08000000 only rewrites the firmware area; calibration and settings survive unless you do", 6.3, "#333333", "start")
    lbl(d, 118, 9, "a full chip erase. A brand-new board needs one full chip erase before its first programming.", 6.3, "#333333", "start")
    return d


# ------------------------------------------------------------------ page decoration
class Doc(BaseDocTemplate):
    def __init__(self, fn, **kw):
        super().__init__(fn, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=16 * mm,
                         title=TITLE, author="Rahul Kema (KFT)", subject="KFT ELRS firmware: architecture, build, flash, bench test", **kw)
        fr = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="f")
        self.addPageTemplates([PageTemplate(id="cover", frames=[fr], onPage=self.cover),
                               PageTemplate(id="body", frames=[fr], onPage=self.deco)])

    def cover(self, c, d):
        pass

    def deco(self, c, d):
        c.saveState()
        c.setFont("DV", 7.2); c.setFillColor(colors.HexColor("#666666"))
        c.drawString(18 * mm, 9 * mm, TITLE)
        c.drawRightString(A4[0] - 18 * mm, 9 * mm, "page %d" % c.getPageNumber())
        c.setStrokeColor(GRID); c.setLineWidth(0.4); c.line(18 * mm, 12 * mm, A4[0] - 18 * mm, 12 * mm)
        c.restoreState()

    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("H1", "H2"):
            lvl = 0 if f.style.name == "H1" else 1
            txt = f.getPlainText()
            key = "k%d" % id(f)
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(txt, key, level=lvl, closed=lvl > 0)
            self.notify("TOCEntry", (lvl, txt, self.page, key))


# =========================================================================================== CONTENT
from reportlab.platypus import NextPageTemplate
story.append(Spacer(1, 38 * mm))
story.append(Paragraph(TITLE, ParagraphStyle("ct", fontName="DV-B", fontSize=24, leading=30, textColor=NAVY)))
story.append(Spacer(1, 4 * mm))
story.append(Paragraph("How the KFT transmitter and receiver firmware is built, how it is organised, and how to clone, build, "
                       "flash and bench-test your own TX / RX pair - step by step.",
                       ParagraphStyle("cs", fontName="DV", fontSize=12, leading=17, textColor=colors.HexColor("#333333"))))
story.append(Spacer(1, 8 * mm))
T([["Firmware", "ExpressLRS 3.5.0 + KFT patches (\"3.5.0-kft\"), current state = <b>Update 33b</b>"],
   ["Boards", "KFT T12 transmitter and KFT receiver, two hardware generations: <b>F405</b> (STM32F405RGT7, 1 radio) and "
              "<b>V2</b> (STM32H743VGT6, 2 radios)"],
   ["Repository", "github.com/Madhavi-0509/ExpressLRS  (fork of github.com/ExpressLRS/ExpressLRS)"],
   ["Build PC", "Windows 10/11 + WSL Ubuntu 22.04, PlatformIO Core 6.2, platform ststm32@17.1.0"],
   ["Flash tools", "STM32CubeProgrammer (USB DFU or ST-Link), Tera Term, Mission Planner"],
   ["Prepared by", "Rahul Kema, 2 December 2026"]], [32, 142], head=False)
story.append(Spacer(1, 10 * mm))
box("<b>How to use this guide.</b> Sections 1-6 explain the project (read once). Sections 7-11 are the hands-on part: "
    "set up the PC, clone, build, flash. Section 12 is the laptop pin-to-pin bench test with the exact console text you should see. "
    "Section 13 connects a flight controller and Mission Planner. Sections 14-16 are reference: console commands, troubleshooting, "
    "and how to change the code safely. Every command is in a grey box; copy it exactly.")
box("<b>Two things that will bite you if you skip them:</b> (1) the transmitter and the receiver must be built with the <b>same "
    "binding phrase</b> and the <b>same firmware version</b>, otherwise they never connect. (2) The binding phrase lives in "
    "<font name='DVM'>src/user_defines.txt</font> and must <b>never</b> be committed or pushed to GitHub (section 9).", "warn")
story.append(NextPageTemplate("body"))
story.append(PageBreak())

story.append(Paragraph("Contents", ss["TOCH"]))
toc = TableOfContents()
toc.levelStyles = [ss["toc1"], ss["toc2"]]
story.append(toc)
story.append(PageBreak())

# ---------------------------------------------------------------- 1
H1("What this project is")
P("<b>ExpressLRS (ELRS)</b> is an open-source long-range radio-control link. A <b>transmitter (TX)</b> reads the pilot's sticks and "
  "switches and sends them as RC channels over a 2.4 GHz link (Semtech SX1280/SX1281 radio chips, LoRa / FLRC modulation). "
  "A <b>receiver (RX)</b> on the drone receives them and hands them to the <b>flight controller (FC)</b>. In the opposite "
  "direction the receiver sends <b>telemetry</b> back to the transmitter in some of the packet slots.")
P("KFT took the ELRS <b>3.5.0</b> release (upstream tag <font name='DVM'>3.5.0</font>, commit b3b43ddf, September 2024) and "
  "added support for its own hardware: the <b>KFT T12</b> hand-held transmitter (sticks are read directly by the STM32, there "
  "is no separate radio handset) and the <b>KFT receiver</b>. On top of the stock ELRS functions KFT added:")
B(["<b>Analog handset</b>: 4 gimbal axes on ADC pins, 4 three-position switches, 4 push buttons with LEDs, calibration stored in flash, "
   "a configurable input-to-channel map.",
   "<b>SBUS output without an inverter</b> on the receiver (standard inverted SBUS, 100000 baud 8E2), the default output protocol.",
   "<b>MAVLink bridge</b>: Mission Planner on a laptop talks to the drone's flight controller through the transmitter's USB-C port and "
   "the ELRS radio link (uplink in MSP slots, downlink in telemetry slots), with a scheduler and compact encoding so it fits the "
   "~600 bytes/s the radio carries.",
   "<b>Text consoles</b> on both boards (status, tests, configuration), a boot self-test of the radio modules, and a <b>chat</b> "
   "channel between the two consoles over the radio.",
   "<b>Board support</b>: target headers, clock set-up (HAL) files, PlatformIO environments, and for the V2 boards a board "
   "file for the STM32H743VG and dual-radio support."])
H2("Hardware generations")
T([["", "Generation 1 (\"F405\")", "Generation 2 (\"V2\", Update 33+)"],
   ["Transmitter", "KFT T12, STM32F405RGT7, 1 x E28-2G4M27SX (schematic SCH_Schematic2_2026-10-08)",
    "KFT T12 V2, STM32H743VGT6, 2 x E28-2G4M27SX (SCH_STM32H743VGT6TR_V2, 27-11-2026)"],
   ["Receiver", "KFT RX, STM32F405RGT7, 1 x E28-2G4M27SX (RECIEVER_SCHEMATIC)",
    "KFT RX V2, STM32H743VGT6, 2 x E28-2G4M27SX (SCH_T12_RECIEVER_V2, 27-11-2026)"],
   ["Status", "Link, SBUS and MAVLink bridge worked on hardware (Update 30/31)",
    "Builds clean. H743 TX + F405 RX link CONNECTED; the rest of V2 is still being bench-tested"]], [24, 75, 75])
P("All four boards run the <b>same source tree</b>. Which board a build is for is decided only by the PlatformIO environment you pick "
  "(section 5). Any TX links to any RX as long as both are on the same update and the same binding phrase.")
H2("Update history in one paragraph")
P("KFT numbers its releases \"Update N\". Up to Update 24: link, console, chat, SBUS, first MAVLink bridge. Update 25: paced "
  "parameter download. Update 30/31: SBUS default at first boot, telemetry ratio 1:2 default on the T12. Update 32: MAVLink scheduler "
  "(<font name='DVM'>KftMavSched.h</font>) and compact items (<font name='DVM'>KftMavPack.h</font>). Update 33/33a/33b: port to the "
  "STM32H743 V2 boards with two radios; 33b fixed RF1 DIO1 = PB5 and turns the MAVLink bridge ON by default on both receivers. "
  "The version text printed by the consoles is \"KFT Update 33b\".")

# ---------------------------------------------------------------- 2
H1("Specifications")
H2("Boards")
T([["Item", "T12 F405", "RX F405", "T12 V2 (H743)", "RX V2 (H743)"],
   ["MCU", "STM32F405RGT7, Cortex-M4", "STM32F405RGT7", "STM32H743VGT6, Cortex-M7", "STM32H743VGT6"],
   ["Clock", "168 MHz from 8 MHz crystal", "168 MHz", "400 MHz from 8 MHz crystal (HSI 64 MHz fallback)", "400 MHz"],
   ["Flash / RAM", "1 MB / 128 KB (+64 KB CCM)", "1 MB / 128 KB", "1 MB (code limited to bank 1 = 512 KB) / 512 KB used by linker", "same"],
   ["Radio", "1 x E28-2G4M27SX (SX1281 + PA/LNA)", "1 x E28", "2 x E28 on SPI1 (RF1 = U2, RF2 = U13)", "2 x E28"],
   ["Radio mode", "single", "single", "gemini (both TX) / ant1 / ant2", "diversity (both RX) / gemini"],
   ["BUSY / DIO1", "not usable (PC14/15 crystal) - SPI polling work-around", "same", "real interrupts", "real interrupts"],
   ["USB", "USB-C native CDC: console + MAVLink", "USB only for DFU flashing (H1)", "USB-C native CDC + USB-B CP2102N console", "USB only for DFU (H1)"],
   ["Console", "USB-C (DEBUG build: PA9/PA10 460800)", "PA9/PA10 115200 (closes 6 s after boot when bridge is on)",
    "USB-C and USB-B (PA9/PA10) 115200", "PA9/PA10 115200, always on"],
   ["RC output", "-", "SBUS on PA2 (H2 pin 3)", "-", "SBUS on PB10 (H2 pin 1)"],
   ["MAVLink to FC", "-", "PA9/PA10 pads (shares console)", "-", "PA2/PA3 (H2 pins 3/2)"],
   ["Output power", "10/25/50/100 mW nominal, <b>unmeasured</b>", "same (telemetry)", "same", "same"]], [22, 38, 36, 42, 36])
H2("Link and interfaces")
T([["Link", "Value"],
   ["RF", "2.4 GHz ISM, ELRS 3.5.0 protocol, default packet rate 250 Hz (OTA4 packet), FHSS"],
   ["Telemetry ratio", "1:2 by default on the T12 (enum 8). Gives about 600 bytes/s downlink for MAVLink"],
   ["Telemetry enum", "0 = std, 1 = off, 2 = 1:128, 3 = 1:64, 4 = 1:32, 5 = 1:16, 6 = 1:8, 7 = 1:4, 8 = 1:2, 9 = disarmed"],
   ["SBUS", "16 channels, 100000 baud, 8 data, even parity, 2 stop, inverted (idle LOW), 3.3 V, frame every ~9 ms. "
            "low / mid / high = PWM 1051 / 1551 / 1951 = CRSF 191 / 992 / 1792"],
   ["MAVLink RX <-> FC", "57600 8N1 default (console: mav baud N). FC: SERIALx_PROTOCOL = 2, SERIALx_BAUD = 57"],
   ["TX USB-C", "USB CDC, VID 0x0483 PID 0x5740, product \"KFT_T12_ELRS\" (F405) / \"KFT_T12_V2_ELRS\" (V2); any baud"],
   ["Consoles", "115200 8N1, no flow control"],
   ["Supply", "RX: 5 V on H2 (about 150 mA). TX V2: battery / ATtiny1614 power controller (separate firmware)"]], [34, 140])

# ---------------------------------------------------------------- 3
H1("System architecture", need=150)
P("The picture below shows the data paths. Blue arrows carry RC channels (TX to RX to FC), brown arrows carry telemetry "
  "(FC to RX to TX to laptop). Every KFT block is a separate file that is hooked into the stock ELRS main loops "
  "<font name='DVM'>tx_main.cpp</font> and <font name='DVM'>rx_main.cpp</font> with a few lines guarded by "
  "<font name='DVM'>#if defined(TARGET_TX_KFT_T12)</font> / <font name='DVM'>TARGET_RX_KFT_F405</font>.")
story.append(system_diagram())
story.append(Spacer(1, 6))
H2("RC path (sticks to flight controller)")
B(["<b>AnalogHandset</b> (replaces the stock CRSF handset on the T12) samples the 4 gimbal ADCs (median of 3, deadband 60 counts "
   "around the calibrated centre), the switches and buttons, applies the channel map / inversions and writes ELRS "
   "<font name='DVM'>ChannelData[]</font> in CRSF units (191..1792).",
   "<b>tx_main.cpp</b> (stock ELRS) packs the channels into the OTA packet and sends it 250 times a second through the "
   "<b>SX1280Driver</b>. On the V2 board both radios transmit (gemini) unless set to ant1/ant2.",
   "<b>rx_main.cpp</b> (stock ELRS) receives, checks the CRC and calls the serial output. KFT replaced the output in SBUS mode with "
   "<b>kft_sbus.cpp</b>: F405 = software bit stream on PA2 by TIM2 + DMA (the F405 UART cannot invert), H743 = USART3 on PB10 with the "
   "built-in TX inversion.",
   "In CRSF mode (console <font name='DVM'>proto crsf</font>) the stock ELRS CRSF serial runs on PA2/PA3 at 420000 baud instead."])
H2("MAVLink path (Mission Planner to flight controller and back)")
B(["Laptop opens the transmitter's <b>USB-C</b> COM port. <b>kft_cli.cpp</b> notices MAVLink bytes (0xFD/0xFE) and switches that port "
   "from console to bridge mode. Uplink bytes go into ELRS MSP packets (<font name='DVM'>MspSender</font>).",
   "The receiver collects the bytes in <font name='DVM'>mavlinkOutputBuffer</font> and <b>kft_rx_cli.cpp</b> writes whole MAVLink "
   "frames to the FC TELEM UART.",
   "FC to laptop: the receiver reads FC frames, <b>KftMavSched.h</b> decides what goes into the ~600 bytes/s telemetry budget "
   "(urgent frames first, then FC ids, RC_CHANNELS, parameters, then the most overdue telemetry stream) and <b>KftMavPack.h</b> "
   "shrinks RC_CHANNELS and PARAM_VALUE into compact items. The transmitter rebuilds normal MAVLink frames for Mission Planner.",
   "The receiver also asks the FC for the streams it needs (REQUEST_DATA_STREAM) and paces the parameter download so nothing is lost."])
H2("Consoles and chat")
B(["<b>kft_console.cpp</b> (shared): UART console on USART1 PA9/PA10, boot log that can be replayed with <font name='DVM'>boot</font>, "
   "radio self-test (reads the SX1281 chip revision over SPI, 8 times, after <font name='DVM'>Radio.Begin()</font>).",
   "<b>kft_cli.cpp</b> (TX only) and <b>kft_rx_cli.cpp</b> (RX only): the command interpreters (section 14).",
   "<b>kft_chat.cpp</b>: short text messages framed with marker byte <font name='DVM'>0xFC</font> (KFT_CHAT_MARK), one message in flight; "
   "TX to RX in MSP slots, RX to TX in telemetry slots. <font name='DVM'>mav rx</font> on the TX uses it to ask the receiver for its bridge counters."])

# ---------------------------------------------------------------- 4
H1("Repository layout")
P("After cloning you have this tree (only the parts that matter are shown). Everything you build is under <font name='DVM'>src/</font>; "
  "PlatformIO must always be run from that folder.")
code("""
ExpressLRS_madh/                      repo root (git)
|-- README.md, LICENSE                upstream ELRS files
|-- KFT_UPDATE25/ .. KFT_UPDATE33b_out/  zips + PDFs of earlier KFT updates (history)
`-- src/                              *** PlatformIO project: run every pio command here ***
    |-- platformio.ini                lists the target .ini files (+ kft_t12.ini, kft_rx.ini)
    |-- user_defines.txt              build options incl. MY_BINDING_PHRASE  (PRIVATE - never commit)
    |-- targets/
    |   |-- kft_t12.ini               KFT transmitter build environments (F405 + H743)
    |   |-- kft_rx.ini                KFT receiver build environments (F405 + H743)
    |   `-- common.ini, ...           upstream environments (env_common_stm32, radio_2400 ...)
    |-- boards/kft_h743vg.json        PlatformIO board file for the STM32H743VG (code in flash bank 1)
    |-- include/
    |   |-- target/KFT_T12_2400_TX.h  pin map T12 F405         KFT_T12_H743_TX.h  pin map T12 V2
    |   |-- target/KFT_RX_2400_F405.h pin map RX F405          KFT_RX_H743.h      pin map RX V2
    |   `-- KftConsole.h KftCli.h KftRxCli.h KftChat.h KftSbus.h KftMavSched.h KftMavPack.h
    |-- src/
    |   |-- tx_main.cpp, rx_main.cpp  ELRS main programs (+ small KFT hooks)
    |   |-- kft_cli.cpp               TX console + USB MAVLink bridge
    |   |-- kft_rx_cli.cpp            RX console + MAVLink bridge to the FC
    |   |-- kft_console.cpp           shared UART console, boot log, radio self-test
    |   |-- kft_chat.cpp              console-to-console chat over the radio
    |   |-- kft_sbus.cpp              SBUS output (F405 TIM2+DMA, H743 USART3)
    |   `-- hal/hal_kft_t12.cpp       F405 clock 168 MHz + early pin init
    |       hal/hal_kft_h743.cpp      H743 clock 400 MHz + early pin init
    `-- lib/                          ELRS libraries
        |-- Handset/AnalogHandset.cpp/.h   KFT sticks/switches/buttons/calibration
        |-- SX1280Driver/             radio driver (KFT: SPI speed, BUSY-timeout counter, IRQ poll hook)
        |-- SPIEx/SPIEx.cpp           SPI with chip-select mask (KFT: 2nd radio chip-select on H743)
        |-- CONFIG/config.cpp/.h      saved settings (KFT: T12 defaults, RX first-boot, bridge settings)
        `-- OTA, CrsfProtocol, MSP, Telemetry, LBT, FHSS ...   stock ELRS, unchanged
""")

# ---------------------------------------------------------------- 5
H1("Targets and build environments")
P("A <b>target</b> = one board. ELRS describes a board with two files: a PlatformIO <b>environment</b> in a <font name='DVM'>.ini</font> "
  "file (MCU, clock, compiler flags, which source files, how to upload) and a <b>target header</b> that is force-included into every "
  "source file with <font name='DVM'>-include target/XXX.h</font> and defines the pins and feature flags.")
H2("Environments you will use")
T([["Environment (pio run -e ...)", "Board", "Use"],
   ["KFT_T12_H743_TX_via_DFU", "T12 V2", "normal TX build, flash by USB DFU or ST-Link"],
   ["KFT_T12_H743_TX_via_STLINK", "T12 V2", "same code, pio upload uses ST-Link"],
   ["KFT_T12_H743_TX_SINGLE_RADIO_via_STLINK", "T12 V2", "only RF1 (U2) fitted: -D KFT_SINGLE_RADIO"],
   ["KFT_T12_H743_TX_via_STLINK_DEBUG", "T12 V2", "ELRS debug log on USART1 instead of the console"],
   ["KFT_RX_H743_via_DFU / _via_STLINK", "RX V2", "normal RX build"],
   ["KFT_RX_H743_SINGLE_RADIO_via_STLINK", "RX V2", "only RF1 fitted"],
   ["KFT_T12_2400_TX_via_DFU / _via_STLINK", "T12 F405", "normal TX build"],
   ["KFT_T12_2400_TX_via_STLINK_DEBUG", "T12 F405", "log + stick dump on PA9/PA10 at 460800"],
   ["KFT_RX_2400_F405_via_DFU / _via_STLINK", "RX F405", "normal RX build"]], [72, 22, 80], mono_cols=(0,))
P("<b>_via_DFU and _via_STLINK produce the same firmware.</b> The suffix only changes what <font name='DVM'>pio run -t upload</font> does. "
  "In practice we build the _via_DFU env and flash the .bin with STM32CubeProgrammer on Windows (either over USB DFU or with an ST-Link).")
H2("How an environment is put together (example: T12 V2)")
code("""
[kft_t12_h743_base]                            (src/targets/kft_t12.ini)
extends   = env_common_stm32, radio_2400       stock ELRS STM32 + 2.4 GHz settings
platform  = ststm32@17.1.0                     pinned (ELRS default 15.1.0 is no longer downloadable)
board     = kft_h743vg                         -> src/boards/kft_h743vg.json
board_build.f_cpu = 400000000L
build_flags = ... ${common_env_data.build_flags_tx}      TX build (RX uses build_flags_rx)
    -D HSE_VALUE=8000000U                      8 MHz crystal
    -D USBCON -D USBD_USE_CDC ... -D USBD_VID=0x0483 -D USBD_PID=0x5740
    -D USB_PRODUCT_STRING="KFT_T12_V2_ELRS"
    -D FLASH_BANK_NUMBER=FLASH_BANK_2 -D FLASH_DATA_SECTOR=3       ELRS settings location
    -D FLASH_BASE_ADDRESS=0x08160000UL
    -include target/KFT_T12_H743_TX.h          the pin map / feature flags
build_src_filter = ... -<rx_*.cpp> -<hal/hal_stm32.cpp>  TX: no receiver code, no stock HAL
""")
H2("Feature flags in the target headers")
T([["Macro", "Defined in", "Meaning"],
   ["TARGET_TX_KFT_T12", "both T12 headers", "KFT transmitter: console, chat, USB MAVLink bridge, 1:2 telemetry default"],
   ["TARGET_ANALOG_HANDSET", "both T12 headers", "use AnalogHandset (local sticks) instead of the CRSF handset UART"],
   ["TARGET_RX_KFT_F405", "both RX headers (name kept for V2)", "KFT receiver: console, chat, SBUS driver, MAVLink bridge, first-boot defaults"],
   ["KFT_MCU_H743", "V2 headers", "H743 clock / flash layout / SBUS on USART3 / pin texts"],
   ["KFT_RX_MAV_ON_H2", "KFT_RX_H743.h", "bridge on H2 pins 2/3 (PA3/PA2); console PA9/PA10 stays free"],
   ["KFT_SINGLE_RADIO", "_SINGLE_RADIO envs", "drop all *_2 radio pins (only RF1 fitted)"],
   ["KFT_PC14_PC15_FREE / KFT_BUSY_DIO1_ON_PB6_PB5", "F405 headers (optional -D)", "real BUSY/DIO1 after hardware rework; default = polling"],
   ["DEBUG_LOG, KFT_STICK_DEBUG", "_DEBUG envs", "ELRS log on USART1, stick dump"]], [55, 40, 79], mono_cols=(0,))

# ---------------------------------------------------------------- 6
H1("Code walk-through: KFT modules, drivers and hooks")
H2("KFT source files")
T([["File", "Lines", "Built for", "What it does"],
   ["src/src/kft_cli.cpp", "630", "TX", "USB-C console (commands in 14.1), USB<->radio MAVLink bridge, compact-item unpacking, mav report"],
   ["src/src/kft_rx_cli.cpp", "867", "RX", "UART console (14.2), MAVLink bridge to FC, stream requests, paced parameter download, sniff, cw/rssi tests"],
   ["src/src/kft_console.cpp", "409", "TX+RX", "USART1 console driver, boot log, radio self-test, reset cause, clock report, counters kftCnt[]"],
   ["src/src/kft_sbus.cpp", "412", "RX", "SBUS: F405 TIM2 + DMA1 stream 1 bit stream on PA2; H743 USART3 TX inverted on PB10; selftest read-back"],
   ["src/src/kft_chat.cpp", "80", "TX+RX", "chat frames [0xFC][len][text], max 32 chars, one in flight, delivery confirmation"],
   ["src/lib/Handset/AnalogHandset.cpp", "1005", "TX", "ADC sticks, switches, buttons (momentary/toggle, long press), LEDs, calibration + config in flash"],
   ["src/include/KftMavSched.h", "298", "RX", "priority scheduler of FC data into the telemetry budget"],
   ["src/include/KftMavPack.h", "329", "TX+RX", "compact items for RC_CHANNELS / PARAM_VALUE (pack on RX, unpack on TX); PC self-test in tools/"],
   ["src/src/hal/hal_kft_t12.cpp", "189", "F405", "SystemClock_Config 168 MHz from HSE (measures the crystal, HSI fallback), initVariant()"],
   ["src/src/hal/hal_kft_h743.cpp", "137", "H743", "400 MHz PLL1, ADC clock PLL2, USB 48 MHz PLL3, HSI fallback, initVariant()"],
   ["src/boards/kft_h743vg.json", "44", "H743", "board definition (code size limited to bank 1 = 512 KB)"]], [52, 11, 14, 97], mono_cols=(0,))
H2("Changes inside stock ELRS files (the \"hooks\")")
P("These are the places to re-check whenever ELRS is updated. Each change is wrapped in <font name='DVM'>#if defined(...)</font>, so "
  "non-KFT targets build exactly as upstream.")
T([["Upstream file", "KFT change"],
   ["src/src/tx_main.cpp (+70)", "include KftConsole/KftCli/KftChat; packet counters; radio boot check; MAVLink downlink and chat frames "
    "(0xFC) to kft_cli; chat uplink through MspSender; console poll; config storage enabled for STM32F4/H7"],
   ["src/src/rx_main.cpp (+63)", "include Kft headers; counters; chat frames from MSP; SBUS mode replaced by kft_sbus (F405 / H743 variants); "
    "boot check; kftRxCliReady/Poll; chat downlink through TelemetrySender"],
   ["src/lib/CONFIG/config.cpp/.h (+52)", "T12: tlm = TLM_RATIO_1_2 for every model in SetDefaults; RX: GetKftMav/SetKftMav (bridge bit + baud "
    "index in the serial1Protocol nibble), KftFirstBoot() (marker 6 in serial1Protocol_unused: SBUS default once + bridge ON once)"],
   ["src/lib/SX1280Driver/SX1280_hal.cpp, SX1280.h", "SPI clock DIV16 (F405 5.25 MHz, H743 6.25 MHz); BUSY-timeout counter; KftPollIrq() so the "
    "main loop can service an IRQ that DIO1 missed (F405 polling work-around)"],
   ["src/lib/SPIEx/SPIEx.cpp (+10)", "H743: software chip-selects with a mask, so one SPI bus drives RF1 (NSS) and RF2 (NSS_2)"],
   ["src/lib/Handset/devHandset.cpp, AnalogHandset.h", "create AnalogHandset when TARGET_ANALOG_HANDSET"],
   ["src/platformio.ini (+2)", "add targets/kft_rx.ini and targets/kft_t12.ini"]], [52, 122])
H2("Drivers in more detail")
H3("Radio: SX1280Driver + SPIEx")
P("Stock ELRS driver for the SX1280/SX1281. Pins come from the target header (GPIO_PIN_NSS, BUSY, DIO1, RST, TX_ENABLE, RX_ENABLE, "
  "and *_2 for the second radio). The E28-2G4M27SX has a PA and an LNA that need TX_EN / RX_EN driven - ELRS does that automatically "
  "from GPIO_PIN_TX_ENABLE / RX_ENABLE. On the <b>F405 boards</b> BUSY and DIO1 sit on PC14/PC15 where the STM32 core module has a "
  "32.768 kHz crystal, so they are unusable: BUSY is UNDEF_PIN (timed delays) and the radio IRQ flags are polled over SPI. "
  "On the <b>V2 boards</b> both are real GPIOs with interrupts.")
H3("SBUS: kft_sbus.cpp")
P("F405: the UART cannot invert, so the 25-byte frame is converted into one word per bit and TIM2 (100 kHz update) triggers DMA1 "
  "stream 1 channel 3 to copy each word into GPIOA-&gt;BSRR - PA2 toggles with zero CPU load (3 ms per frame). "
  "H743: USART3 with TXINV on PB10. Both give standard inverted SBUS that an FC RC IN pin reads directly. "
  "<font name='DVM'>sbus selftest</font> reads the real pin back and decodes it. <b>Do not change this code without a scope.</b>")
H3("Analog handset: AnalogHandset.cpp")
P("ADC read of the four gimbals, median-of-3 filter, deadband KFT_DEADBAND = 60 raw counts around the calibrated centre, then "
  "scaling with the saved min/centre/max per axis. Switches are two active-LOW inputs each (pos1 / middle / pos2). Buttons: "
  "momentary or toggle (<font name='DVM'>btn</font>). Calibration and channel map are stored in their own flash sector "
  "(F405: sector 10 at 0x080C0000; H743: bank 2 sector 2 at 0x08140000) and survive re-flashing.")
H3("Clock / HAL: hal_kft_t12.cpp, hal_kft_h743.cpp")
P("Replace the stock <font name='DVM'>hal_stm32.cpp</font>. They set the system clock from the 8 MHz crystal (F405 168 MHz, H743 "
  "400 MHz), fall back to the internal oscillator if the crystal does not start (the boot log tells you), and put LEDs, buzzer and the "
  "RX bind-pad ground pin into a safe state before ELRS starts.")
H2("Flash memory layout", need=62)
story.append(flash_diagram())
story.append(Spacer(1, 4))

# ---------------------------------------------------------------- 7
H1("KFT boards: pin maps and connectors")
P("Source of truth = the target headers in <font name='DVM'>src/include/target/</font>; the tables below are copied from them. "
  "LQFP pin numbers are for the V2 boards (STM32H743VGT6, LQFP100).")
H2("T12 V2 transmitter (KFT_T12_H743_TX.h)")
T([["Function", "MCU pin (LQFP)", "Net / part", "Notes"],
   ["SPI1 SCK / MISO / MOSI", "PA5 (29) / PA6 (30) / PA7 (31)", "SCK_RF / MISO_RF / MOSI_RF", "shared by both radios"],
   ["RF1 (U2) CS / BUSY / DIO1 / RESET", "PE3 (2) / PE0 (97) / PB5 (91) / PB7 (93)", "CS_RF1 ...", "DIO1 = PB5 since 33b"],
   ["RF1 TX_EN / RX_EN", "PB9 (96) / PB8 (95)", "TXEN_RF1 / RXEN_RF1", "PA / LNA enable"],
   ["RF2 (U13) CS / BUSY / DIO1 / RESET", "PA4 (28) / PC5 (33) / PB0 (34) / PB2 (36)", "CS_RF2 ...", "absent in _SINGLE_RADIO"],
   ["RF2 TX_EN / RX_EN", "PC4 (32) / PB1 (35)", "TXEN_RF2 / RXEN_RF2", ""],
   ["Sticks R-X / R-Y / L-X / L-Y", "PA0 (22) / PA1 (23) / PA2 (24) / PA3 (25)", "JOY_R_X ... (CN2, CN3)", "ADC"],
   ["Switch E / F / G / H (pos1, pos2)", "PD7/PD6, PE11/PE12, PD0/PD1, PE14/PE13", "SW_x_P1 / SW_x_P2", "active LOW"],
   ["Buttons A-D / LEDs A-D", "PD9-PD12 / PE7-PE10", "SW21-24 / LED23-26", "buttons LOW, LEDs HIGH"],
   ["ELRS button (bind)", "PE1 (98)", "Button_WIFI SW20", "3 presses = bind"],
   ["LED_WIFI / Power_LED / buzzer", "PC12 (80) / PC11 (79) / PD13 (60)", "LED21 / LED22 / Q4", "Power_LED = link LED"],
   ["Console UART", "PA9 (68) TX / PA10 (69) RX", "CP2102N U6 -> USB-B", "115200"],
   ["USB", "PA11 (70) / PA12 (71)", "USB-C", "console + MAVLink, DFU"],
   ["SWD", "PA13 (72) SWDIO / PA14 (76) SWCLK", "header U4", "1 VCC 2 NRST 3 SWDIO 4 SWCLK 5/6 GND"],
   ["BOOT0", "pin 94", "SW8, LED15", "hold SW8 at power-up = DFU"],
   ["Not used", "PE15, PB10/PB11", "Bluetooth header H2", "free for later"]], [46, 52, 40, 36])
H2("RX V2 receiver (KFT_RX_H743.h)")
T([["Function", "MCU pin", "Header", "Notes"],
   ["Radios RF1 / RF2, SPI1", "identical to the T12 V2", "", "both modules receive (diversity)"],
   ["SBUS out", "PB10 (46), USART3 TX inverted", "H2 pin 1", "to FC RC IN"],
   ["MAVLink TX / RX", "PA2 (24) / PA3 (25)", "H2 pin 3 / pin 2", "pin 3 -> FC TELEM RX, pin 2 <- FC TELEM TX"],
   ["GND / 5 V in", "", "H2 pin 4 / pin 5", ""],
   ["Console", "PA9 (68) TX / PA10 (69) RX", "pads TX / RX", "3.3 V USB-TTL, 115200, always on"],
   ["Bind pad", "PC6 (63) read, PC7 (64) driven LOW", "H1 pin 5 / pin 4", "short 1.5 s = bind"],
   ["USB (DFU only)", "PA12 D+ / PA11 D-", "H1 pin 1 / pin 2, pin 3 GND", ""],
   ["SWD / BOOT0", "PA13 / PA14 / pin 94", "header U1 / SW8", "LED15 = BOOT0 high, LED16 = 3V3"]], [42, 52, 40, 40])
H2("T12 F405 transmitter (KFT_T12_2400_TX.h)")
T([["Function", "MCU pin", "Notes"],
   ["SPI1 / CS / RESET", "PA5 PA6 PA7 / PA4 / PC13", "RF module U2"],
   ["BUSY / DIO1", "UNDEF / PC15", "polling work-around (see 6.3)"],
   ["TX_EN / RX_EN", "PB9 / PB8", ""],
   ["Sticks R-X / R-Y / L-X / L-Y", "PA1 / PA2 / PA3 / PC4", "ADC"],
   ["Switch E / F / G / H", "PB0/PB1, PD2/PC12, PB12/PB13, PB14/PB15", "active LOW"],
   ["Buttons A-D / LEDs A-D", "PC6-PC9 / PB4, PC0, PC1, PC2", ""],
   ["ELRS button / Power_LED / LED_WIFI / buzzer", "PC10 / PC11 / PC3 / PC5", ""],
   ["USB-C", "PA11 / PA12", "console + MAVLink + DFU"],
   ["Debug UART (DEBUG build)", "PA9 / PA10 on H3", "460800"],
   ["SWD header H3", "PA13 / PA14", "<b>SWDIO and SWCLK are swapped on this PCB</b>: cross the two ST-Link leads, or use DFU"]], [58, 62, 54])
H2("RX F405 receiver (KFT_RX_2400_F405.h)")
T([["Function", "MCU pin", "Notes"],
   ["Radio", "same as T12 F405 (PA4/PA5/PA6/PA7, RESET PC13, DIO1 PC15 polled, TX_EN PB9, RX_EN PB8)", "PB8/PB9 needed a PCB wire fix (done)"],
   ["SBUS out (default)", "PA2 = H2 pin 3", "H2 pin 1 (PB10) is NOT driven on this board"],
   ["CRSF (proto crsf)", "PA2 TX / PA3 RX = H2 pins 3 / 2", "420000 baud"],
   ["Console / MAVLink bridge", "PA9 TX / PA10 RX pads", "shared: console for 6 s after boot, then bridge (if on)"],
   ["Bind pad", "PC6 / PC7 on H1", "same as V2"],
   ["USB (DFU only)", "PA11 / PA12 on H1", "hold BOOT0 (SW8) while powering"]], [40, 82, 52])

# ---------------------------------------------------------------- 8
H1("Setting up your PC")
P("We build in <b>WSL (Ubuntu) on Windows</b> and flash from <b>Windows</b>. A native Linux PC works the same for building; "
  "only the paths for copying the .bin differ.")
H2("Windows tools")
T([["Tool", "Why", "Where"],
   ["WSL 2 + Ubuntu 22.04", "build environment", "PowerShell as admin: wsl --install -d Ubuntu-22.04, reboot, create a user"],
   ["STM32CubeProgrammer", "flash .bin by USB DFU or ST-Link", "st.com (free account). Installs the DFU + ST-Link drivers"],
   ["Tera Term (or PuTTY)", "serial consoles", "teratermproject.github.io"],
   ["Mission Planner", "flight controller / MAVLink tests", "ardupilot.org/planner"],
   ["CP210x driver", "T12 V2 USB-B console", "silabs.com (Windows 10/11 usually installs it automatically)"],
   ["3.3 V USB-TTL adapter", "receiver console", "any FTDI / CH340 / CP2102 adapter set to 3.3 V"],
   ["ST-Link V2 (optional)", "SWD flashing / recovery", "+ 4 jumper wires"],
   ["VS Code + WSL extension (optional)", "editing", "code.visualstudio.com"]], [44, 52, 78])
H2("Inside WSL: packages and PlatformIO")
step("8.1", "WSL", "Install base packages", """
sudo apt update
sudo apt install -y git python3 python3-pip python3-venv pipx unzip
pipx ensurepath
""", "no errors; close and reopen the Ubuntu window so the PATH change is active")
step("8.2", "WSL", "Install PlatformIO Core and check it", """
pipx install platformio
export PATH=$PATH:~/.local/bin          (add this line to ~/.bashrc so it is permanent)
pio --version
""", "PlatformIO Core, version 6.x.x    (6.2.0 is used on the reference PC)",
     "\"pio: command not found\" -> the PATH line. If pipx is not available: python3 -m pip install --user platformio")
step("8.3", "WSL", "Tell git who you are", """
git config --global user.name  "Your Name"
git config --global user.email "you@company"
""")
box("The first build downloads the ST STM32 platform (ststm32@17.1.0), the ARM GCC toolchain and the Arduino STM32 core into "
    "~/.platformio (several hundred MB, 5-10 minutes). Later builds take 10-60 s.")

# ---------------------------------------------------------------- 9
H1("Getting the code (clone) and the binding phrase")
H2("Clone the KFT fork")
step("9.1", "WSL", "Clone and add the upstream remote", """
cd ~
git clone https://github.com/Madhavi-0509/ExpressLRS.git ExpressLRS_madh
cd ExpressLRS_madh
git remote add upstream https://github.com/ExpressLRS/ExpressLRS.git
git fetch --all --tags
git branch -a
""", """
remotes/origin/kft-t12-3.5.0      (and any newer KFT branch Rahul has pushed)
remotes/upstream/master ...
""", "\"Repository not found\" / password prompt: the repo is private - ask Rahul to add your GitHub account as a collaborator, "
     "then use a GitHub personal access token as the password (or set up an SSH key).")
H2("Get the current KFT code (Update 33b)")
P("The latest KFT work lives on Rahul's branch <font name='DVM'>kft-h743-board</font>. Use route A once that branch is on GitHub, "
  "otherwise route B. Both give exactly the same source (the Update 33b zip was checked byte-for-byte against it).")
step("9.2A", "WSL", "Route A - branch on GitHub", """
cd ~/ExpressLRS_madh
git checkout -b kft-h743-board origin/kft-h743-board
git log --oneline -3
""", "the newest KFT commits at the top", "\"invalid reference\": the branch is not pushed yet - use route B.")
step("9.2B", "WSL", "Route B - base branch + Update 33b zip", """
cd ~/ExpressLRS_madh
git checkout -b my-kft origin/kft-t12-3.5.0
cp /mnt/c/Users/<you>/Downloads/KFT_UPDATE33b.zip ~/
unzip -q ~/KFT_UPDATE33b.zip -d ~/
bash ~/KFT_UPDATE33b/apply_update.sh ~/ExpressLRS_madh
git status --short
""", """
OK: 32 files installed and verified
 M src/include/target/...   (the 32 KFT files show as modified / new)
""", "\"platformio.ini not found\": the argument must be the folder that CONTAINS src/. \"MISMATCH\": file locked by an "
     "editor or disk full - close VS Code and repeat.")
H2("The binding phrase (user_defines.txt) - read carefully")
P("ELRS derives the link UID from the binding phrase. TX and RX built with the same phrase connect without any bind step; "
  "a different phrase = they never connect. The phrase is a <b>secret</b>: anyone with it can build a transmitter that controls your "
  "receiver. <b>It is deliberately not printed in this guide - ask Rahul for the team phrase in person or by a private message.</b>")
step("9.3", "WSL", "Set the phrase and protect the file from git", """
cd ~/ExpressLRS_madh/src
nano user_defines.txt
    find the line  #-DMY_BINDING_PHRASE="default ExpressLRS binding phrase"
    change it to   -DMY_BINDING_PHRASE="<team phrase>"       (no # in front)
git update-index --skip-worktree user_defines.txt
grep -n "^-DMY_BINDING_PHRASE" user_defines.txt
""", "one uncommented line with your phrase",
     "skip-worktree makes git ignore your local change to this file, so it can never end up in a commit. "
     "Undo with: git update-index --no-skip-worktree user_defines.txt. If a later git checkout refuses because of this file: --no-skip-worktree, git stash, git checkout ..., git stash pop, then --skip-worktree again.")
box("<b>Never</b> run <font name='DVM'>git add -A</font> or <font name='DVM'>git add .</font> in this repo - stage files by name. "
    "Before every push run <font name='DVM'>git log -p origin/&lt;branch&gt;..HEAD -- src/user_defines.txt</font>: it must print nothing. "
    "A phrase that was pushed once stays in the GitHub history even if you delete it later.", "warn")

# ---------------------------------------------------------------- 10
H1("Building the firmware")
step("10.1", "WSL", "Build the receiver and the transmitter (V2 boards)", """
cd ~/ExpressLRS_madh/src
export PATH=$PATH:~/.local/bin
pio run -e KFT_RX_H743_via_DFU
pio run -e KFT_T12_H743_TX_via_DFU
""", """
Checking size .pio/build/KFT_RX_H743_via_DFU/firmware.elf
RAM:   [==        ]  17.0% (used 89124 bytes from 524288 bytes)
Flash: [==        ]  19.8% (used 103876 bytes from 524288 bytes)
========================= [SUCCESS] Took ... seconds =========================
""", "Any line with \"error:\" -> the KFT files are incomplete (repeat 9.2) - send the FIRST error line. "
     "\"UnknownBoard: kft_h743vg\" -> src/boards/kft_h743vg.json missing.")
step("10.2", "WSL", "Build the F405 boards (only if you have them)", """
pio run -e KFT_RX_2400_F405_via_DFU
pio run -e KFT_T12_2400_TX_via_DFU
""", "[SUCCESS] for each")
step("10.3", "WSL", "Copy the .bin files to Windows", """
OUT=/mnt/c/Users/<you>/Desktop/KFT_firmware
mkdir -p $OUT
cp .pio/build/KFT_T12_H743_TX_via_DFU/firmware.bin   $OUT/TX_V2_update33b.bin
cp .pio/build/KFT_RX_H743_via_DFU/firmware.bin       $OUT/RX_V2_update33b.bin
cp .pio/build/KFT_T12_2400_TX_via_DFU/firmware.bin   $OUT/TX_F405_update33b.bin
cp .pio/build/KFT_RX_2400_F405_via_DFU/firmware.bin  $OUT/RX_F405_update33b.bin
ls -l $OUT
""", "four .bin files (about 87-120 KB each)")
H2("Reference sizes (built on 2 December 2026 from Update 33b)")
T([["Environment", "RAM", "Flash"],
   ["KFT_T12_H743_TX_via_DFU", "6.5 % (33,992 of 524,288 B)", "22.7 % (118,920 of 524,288 B)"],
   ["KFT_RX_H743_via_DFU", "17.0 % (89,124 of 524,288 B)", "19.8 % (103,876 of 524,288 B)"],
   ["KFT_T12_2400_TX_via_DFU", "25.6 % (33,520 of 131,072 B)", "9.6 % (100,284 of 1,048,576 B)"],
   ["KFT_RX_2400_F405_via_DFU", "64.9 % (85,076 of 131,072 B)", "8.3 % (87,160 of 1,048,576 B)"]], [64, 55, 55], mono_cols=(0,))
P("Your numbers should match to within a few bytes. A big difference means different source files.")
H2("Useful build commands")
T([["Command (run in src/)", "What it does"],
   ["pio run -e &lt;env&gt;", "build one environment; output .pio/build/&lt;env&gt;/firmware.bin (+ .elf, .hex)"],
   ["pio run -e &lt;env&gt; -t clean", "delete that env's build output (use when something looks stale)"],
   ["pio run -e &lt;env&gt; -t upload", "build + flash with the env's upload protocol (ST-Link / DFU must be visible inside WSL - see 11.3)"],
   ["pio run -e &lt;env&gt; -v", "verbose: shows every compiler command and flag"],
   ["grep -n \"^\\[env:KFT\" targets/kft_*.ini", "list all KFT environments"]], [70, 104], mono_cols=(0,))

# ---------------------------------------------------------------- 11
H1("Flashing")
P("Every KFT .bin is written to address <b>0x08000000</b>. Pick the connection you have; the result is the same.")
H2("Which file goes on which board")
T([["File", "Board", "How to flash"],
   ["TX_V2_update33b.bin", "T12 V2 transmitter (H743, 2 radios)", "USB-C + hold SW8 (BOOT0) at power-up, or ST-Link on U4"],
   ["RX_V2_update33b.bin", "RX V2 receiver (H743, 2 radios)", "H1 USB wires + hold SW8, or ST-Link on U1"],
   ["TX_F405_update33b.bin", "T12 F405 transmitter", "USB-C + hold BOOT, or ST-Link on H3 (SWD swapped!)"],
   ["RX_F405_update33b.bin", "RX F405 receiver", "H1 USB wires + hold BOOT0 (SW8), or ST-Link on H3"],
   ["*_SINGLE_RADIO build", "V2 board with only RF1 (U2) fitted", "same as the normal V2 file"]], [44, 56, 74], mono_cols=(0,))
H2("USB DFU with STM32CubeProgrammer (no programmer needed)")
T([["Board", "USB connection", "Enter the ROM bootloader"],
   ["T12 V2", "USB-C socket (native USB PA11/PA12)", "hold SW8 (BOOT0) while powering up, release after 1 s; LED15 lights while BOOT0 is high"],
   ["RX V2", "H1: pin 1 = D+ (PA12, green), pin 2 = D- (PA11, white), pin 3 = GND; 5 V on H2 pin 5, GND H2 pin 4 (red/black of the same cable)",
    "hold SW8 while applying 5 V, release after 1 s"],
   ["T12 F405", "USB-C socket", "hold the BOOT switch (or jumper BOOT0 to 3V3) while plugging USB"],
   ["RX F405", "H1 USB pins (D+ / D- / GND) + 5 V", "hold BOOT0 (SW8) while powering"]], [20, 80, 74])
step("11.1", "Windows", "Program with CubeProgrammer over USB", """
STM32CubeProgrammer -> right panel: "USB" -> refresh -> Port USB1 -> Connect
   expected: Device STM32H7xx (ID 0x450) 1 MB  /  STM32F405 (ID 0x413) for F405 boards
left: "Erasing & Programming" -> Browse -> the .bin
   Start address 0x08000000, tick "Verify programming" and "Run after programming" -> Start Programming
brand-new board only: press "Full chip erase" once before programming
""", "\"File download complete\" and \"Download verified successfully\"",
     "No USB device: BOOT0 not high at power-up, a charge-only cable, or (RX) D+/D- swapped on H1. Release SW8 / remove the BOOT0 "
     "jumper and power-cycle after flashing, otherwise the board stays in the bootloader and the console stays silent.")
H2("ST-Link (SWD)")
T([["Header pin", "1", "2", "3", "4", "5 / 6"],
   ["V2 boards (TX: U4, RX: U1)", "VCC_3V3 (reference)", "NRST", "SWDIO = PA13", "SWCLK = PA14", "GND"],
   ["ST-Link V2", "VAPP / 3.3 V sense", "NRST / RST", "SWDIO", "SWCLK", "GND"]], [44, 28, 22, 28, 28, 24])
P("Power the board normally. CubeProgrammer: ST-LINK, mode \"Under reset\" (\"Normal\" if NRST is not wired), Connect, then program as in 11.1. "
  "<b>T12 F405:</b> the H3 header has SWDIO and SWCLK swapped on the PCB - cross the two ST-Link wires.")
H2("Flashing from WSL (optional)")
P("<font name='DVM'>pio run -e ..._via_STLINK -t upload</font> only works if the USB device is passed into WSL with <b>usbipd-win</b> "
  "(<font name='DVM'>usbipd list</font>, <font name='DVM'>usbipd bind --busid X</font>, <font name='DVM'>usbipd attach --wsl --busid X</font> "
  "in an admin PowerShell). The Windows CubeProgrammer route is simpler and is what we use.")
H2("After flashing - first boot behaviour")
B(["Settings (ELRS config, stick calibration, channel map) are kept when you flash a new .bin - only a full chip erase clears them.",
   "Receiver first boot after flashing: switches the output to SBUS (if it was never set) and turns the MAVLink bridge ON, once, and "
   "saves it. <font name='DVM'>mav off</font> later is remembered.",
   "Transmitter fresh settings: telemetry ratio 1:2 for all models.",
   "A new T12 needs stick calibration once (12.5).",
   "Moving to a newer ELRS release later may change the settings layout: then re-calibrate the sticks."])

# ---------------------------------------------------------------- 12
H1("Laptop bench test, pin by pin")
P("This test proves every MCU pin the firmware uses, in an order where each part relies on the previous one. "
  "It is written for the V2 boards; F405 differences are given in 12.10. Keep the boards 1-2 m apart and <b>fit antennas on every RF "
  "output before powering</b> (never transmit without an antenna).")
box("<b>Console basics.</b> Tera Term: Serial, 115200, 8N1, no flow control. Setup - Terminal: New-line Receive = AUTO, Transmit = CR, "
    "local echo OFF. Press Enter once to get the &gt; prompt, type a command, Enter. <font name='DVM'>help</font> lists all commands. "
    "Commands that stop the radio (<font name='DVM'>cw</font>, <font name='DVM'>rssi</font>) need <font name='DVM'>reboot</font> afterwards.")
H2("Bench set-up")
T([["Laptop", "Connected to", "Program", "Used for"],
   ["A", "Transmitter V2: USB-B (CP2102N -> PA9/PA10) and USB-C (native USB)", "Tera Term on both COM ports",
    "TX console; later Mission Planner on the USB-C port"],
   ["B", "Receiver V2: USB-TTL adapter: adapter RX -> pad TX (PA9), adapter TX -> pad RX (PA10), GND -> GND. 5 V -> H2 pin 5, GND -> H2 pin 4",
    "Tera Term", "RX console"],
   ["C", "Flight controller USB (12.8 / section 13 only)", "Mission Planner", "reference view"]], [14, 78, 34, 48])
P("Windows shows the CP2102N as \"Silicon Labs CP210x USB to UART Bridge (COMx)\" and the USB-C port as \"USB Serial Device (COMy)\". "
  "You can do the whole test with one laptop and two COM windows if you have only one.")
H2("Part 1 - power rails (multimeter, before any console)")
T([["Board", "Measure at (to GND)", "Expected", "If wrong"],
   ["TX", "test point VCC_3V3 (U3 out)", "3.25 - 3.35 V", "no MCU, no console"],
   ["TX", "3V3_Radio1 (U1) / 3V3_Radio2 (U5)", "3.25 - 3.35 V each", "that radio fails in Part 2"],
   ["TX", "5.1V_FIXED / 5.1V_CTRL / VSYS", "5.0-5.2 / 5.0-5.2 when ON / ~4.5 V", "5.1V_CTRL = 0 V: ATtiny1614 (U15, own firmware) has not switched the T12 on"],
   ["RX", "VCC_3V3 (U4) ; 3V3_Radio1 (U6) / 3V3_Radio2 (U7)", "3.25 - 3.35 V", "check 5 V on H2 pin 5"],
   ["both", "LED16 (power) / LED15 (BOOT0)", "LED16 on, LED15 off", "LED15 always on: BOOT0 stuck high"]], [12, 62, 44, 56])
H2("Part 2 - boot, clock and both radios")
step("2.1", "Laptop B", "Receiver boot log (power-cycle with Tera Term open, or type boot)", "boot", """
=== KFT RX boot (ELRS 3.5.0-kft) ===
STM32 UART OK  (115200 8N1, PA9 = TX, PA10 = RX)
MCU: STM32H743VGT6 (KFT V2 board), firmware KFT Update 33b
reset cause: power-on
clock: HSE crystal OK (8 MHz crystal U26), SYSCLK 400000000 Hz (expected 400000000)
RF1 (U2) SPI TEST: chip revision 0xA9B7 -> PASS
RF1 8 reads: A9B7 A9B7 A9B7 A9B7 A9B7 A9B7 A9B7 A9B7 -> stable
RF2 (U13) SPI TEST: chip revision 0xA9B7 -> PASS
RADIO INIT (ELRS): PASS
RX ready: SBUS ..., bound=yes, UID xx:xx:xx:xx:xx:xx
MAVLink bridge is ON (baud 57600) on H2 pin 3 = PA2 ..., H2 pin 2 = PA3 ...
""", "Nothing at all: adapter wires crossed or wrong COM port. \"HSE missing\": crystal U26 / C10 / C11. RF1 FAIL: SCK PA5, MISO PA6, "
     "MOSI PA7, CS PE3, NRESET PB7, 3V3_Radio1. RF2 FAIL with RF1 PASS: CS PA4, NRESET PB2, 3V3_Radio2 (or flash _SINGLE_RADIO). "
     "\"UNSTABLE\": loose module / SPI track. The revision may differ from A9B7 on other batches - PASS + stable is what counts.")
step("2.2", "Laptop A", "Transmitter boot log (USB-B window shows it live; or type boot)", "boot",
     "=== KFT TX boot (ELRS 3.5.0-kft) ===\n... same lines as 2.1 ... RADIO INIT (ELRS): PASS",
     "USB-B silent but USB-C works: CP2102N side (U6 TXD/RXD to PA10/PA9). USB-C missing in Windows: PA11/PA12, R28/R29, ESD U11.")
step("2.3", "A and B", "Live radio control pins", "rf", """
RF1 live pins : BUSY PE0=0  DIO1 PB5=0  TX_EN PB9=0  RX_EN PB8=1
RF2 live pins : BUSY PC5=0  DIO1 PB0=0  TX_EN PC4=0  RX_EN PB1=1
packets       : rx-irq 0  bad-crc 0  accepted 0  tx-done 0
busy timeouts : 0 (should stay 0)
""", "busy timeouts counting up: BUSY track (RF1 PE0, RF2 PC5). With the link up (Part 4) rx-irq / tx-done must count up; "
     "if they stay 0 the DIO1 track is suspect (RF1 PB5, RF2 PB0). Levels are a snapshot; on the TX they flip constantly.")
H2("Part 3 - each radio module over the air (cw / rssi)")
P("<font name='DVM'>cw N</font> sends a plain carrier at 2440 MHz from module N for 30 s; <font name='DVM'>rssi N</font> listens with module N. "
  "Type <font name='DVM'>reboot</font> on both boards after each pair. Pass = max stronger than about -60 dBm with the carrier on, about "
  "-85..-70 dBm with no carrier.")
T([["#", "Laptop A (TX) types", "Laptop B (RX) types within 30 s", "Proves"],
   ["3.1", "cw 1", "rssi 1", "TX RF1 transmit path (PB9/PB8) and RX RF1 receive path"],
   ["3.2", "cw 1", "rssi 2", "RX RF2 receive path (PB1 RX_EN, PC4 TX_EN)"],
   ["3.3", "cw 2", "rssi 1", "TX RF2 transmit path (PC4 TX_EN, PB1 RX_EN)"],
   ["3.4", "rssi 1 / rssi 2", "cw 1 / cw 2", "receiver modules can transmit (telemetry path)"]], [10, 40, 50, 74])
code("""
Laptop A:  transmitting a test carrier at 2440 MHz from RF module 1 for 30 s (ELRS paused)...
Laptop B:  rssi @2440 MHz (RF1) : min -38  avg -35  max -33 dBm  (40 samples)
""")
H2("Part 4 - the radio link")
step("4.1", "Laptop B", "Receiver status (transmitter powered for 20 s)", "status", """
ELRS 3.5.0-kft  target KFT_RX_H743 (STM32H743VGT6, RX V2)   KFT Update 33b   uptime 42 s
link  : CONNECTED
bound : yes   UID 12:34:56:78:9A:BC        <- must be identical on both consoles
radio : rate 250 Hz   LQ 100 %   RSSI -35 dBm   SNR 10
serial: SBUS (standard inverted, no inverter needed) on H2 pin 1 = PB10 ...
mavlink bridge: RUNNING on H2 pin 3 = PA2 ..., H2 pin 2 = PA3 ...
""", "NO LINK while Part 3 passes: different binding phrase (compare the UID lines) or different firmware versions.")
step("4.2", "Laptop A", "Transmitter status and radio mode", "status\nradio", """
link : CONNECTED
rf   : packets sent 52011   telemetry heard 6480
rate : idx ...   tlm ratio enum 8 ...
radio mode: gemini (both modules transmit, two frequencies)
""", "tlm ratio not 8: type  tlm 8")
step("4.3", "A + B", "Link with each transmitter module alone", """
Laptop A: radio ant1      (wait 10 s, Laptop B: status -> CONNECTED, LQ > 95 %)
Laptop A: radio ant2      (wait 10 s, Laptop B: status -> CONNECTED, LQ > 95 %)
Laptop A: radio gemini    (back to default)
""", None, "Link drops only with ant1 or ant2: that module's PA path / antenna (Part 3).")
H2("Part 5 - transmitter inputs")
step("5.1", "Laptop A", "Static levels: all switches in the MIDDLE, nothing pressed", "pins", """
digital inputs (1 = HIGH/open, 0 = LOW/closed to GND):
  PD7 SW E pos 1 = 1   PD6 SW E pos 2 = 1   PE11 SW F pos 1 = 1   PE12 SW F pos 2 = 1
  PD0 SW G pos 1 = 1   PD1 SW G pos 2 = 1   PE14 SW H pos 1 = 1   PE13 SW H pos 2 = 1
  PD9 button A = 1  PD10 button B = 1  PD11 button C = 1  PD12 button D = 1  PE1 Button_WIFI = 1
analog (0..4095): PA0 right X = 2047  PA1 right Y = 2051  PA2 left X = 2040  PA3 left Y = 380
""", "A 0 with nothing pressed: that input is shorted to GND. Sprung sticks should read about 2048 +-300.")
step("5.2", "Laptop A", "Watch every switch / button change", "pins watch on\n   (move each switch to pos 1, middle, pos 2; press each button)\npins watch off", """
PIN PD7  (SW E pos 1) -> LOW (closed to GND)
PIN PD7  (SW E pos 1) -> HIGH (open)
...
""", "No line for an item: open track between switch and MCU pin. Two lines from one action: two pins shorted. A switch reporting "
     "pos 1 where you expect pos 2 is just mounted the other way round - fix with  inv  (not a fault).")
step("5.3", "Laptop A", "Sticks: move ONE axis end to end, type pins at each end", "pins", """
right stick left/right -> PA0 about 300 ... 3800      right stick up/down -> PA1
left stick left/right  -> PA2 about 300 ... 3800      left stick up/down  -> PA3
""", "Stuck at 0 or 4095: wiper open / shorted (CN2 right, CN3 left; R48-R51, C55-C58). Two values move together: swapped wiring.")
step("5.4", "Laptop A", "Stick calibration (once per transmitter)", """
cal start      (move BOTH sticks to every extreme, throttle over its full range)
cal save       (release the sticks: centred, throttle low)
cal show
""", "calibration saved; cal show lists min / centre / max for each axis",
     "Repeat if a stick does not reach 1051 / 1951 at the ends. cal reset erases it.")
step("5.5", "Laptop A", "LEDs and buzzer", "led a on     (repeat for b, c, d, wifi, power)\nled a off\nbeep 500\nled a auto   (and the others)", """
led a -> LED23 (PE7)   led b -> LED24 (PE8)   led c -> LED25 (PE9)   led d -> LED26 (PE10)
led wifi -> LED21 (PC12)   led power -> LED22 (PC11)   beep -> 2.7 kHz for 0.5 s (PD13 -> Q4)
""", "LED dark: LED polarity, 330R resistor, or the MCU pin. No beep: Q4 gate from PD13, 5.1V_CTRL.")
step("5.6", "A + B", "Channels arrive at the receiver", "Laptop B: events on\nLaptop A: move switch E, press button A",
     "Laptop B:  RX EVENT CH5 1500 -> 2000 us\n           RX EVENT CH9 1000 -> 2000 us   (depends on your channel map)",
     "Nothing on B but 5.2 passes: the link (Part 4).")
H2("Part 6 - receiver bind pad")
step("6.1", "Laptop B", "Bind pad H1 pin 5 (PC6) to H1 pin 4 (PC7)", """
switch the TRANSMITTER off (the pad is ignored while connected)
short H1 pin 5 to H1 pin 4 with a jumper for 2 s, remove it
status
""", "link  : NO LINK (listening for the transmitter)   [BINDING MODE]",
     "Leave bind mode by power-cycling the receiver. With a binding phrase nothing needs binding; this only proves the pins.")
H2("Part 7 - SBUS output")
step("7.1", "Laptop B", "Self-test: the receiver reads its own SBUS pin back", "proto\nsbus selftest", """
serial output: SBUS (standard inverted, no inverter needed)
  idle level before the frame : LOW (correct)
  shortest pulse              : 10.00 us (expected 10.00 = 100000 baud)
  decoded 25 bytes            : start-bit errors 0, parity errors 0, stop-bit errors 0
  header 0x0F (want 0F), footer 0x00 (want 00), 16 channels decoded back EXACTLY as sent
  RESULT: PASS - H2 pin 1 = PB10 carries a correct standard inverted SBUS frame ...
""", "proto shows CRSF: type  proto sbus  (reboots). Idle HIGH: something on H2 pin 1 pulls up - remove the FC wire. "
     "Shortest pulse not 10.00: clock problem (2.1 clock line).")
step("7.2", "Laptop B", "Frame counters while the link runs", "sbus",
     "frames : sent 4321  skipped (line busy) 0\nchannels us : 1551 1551 1051 1551 ...", "\"sent\" must grow by about 110 per second while CONNECTED.")
H2("Part 8 - MAVLink bridge (needs an FC - see section 13 for wiring)")
step("8.1", "Laptop B", "Bridge state on the receiver", "mav", """
MAVLink bridge: ON (saved), baud 57600, now RUNNING
   from flight controller 51234 bytes, frames sent to the radio 760, ...
""", "\"OFF\": type  mav on . \"from flight controller 0 bytes\": FC TX not on H2 pin 2, wrong baud, SERIALx_PROTOCOL not 2, or no GND - "
     "diagnose with  mav off ,  mav sniff ,  mav on  (sniff listens 10 s and reports valid heartbeats).")
step("8.2", "Laptop A", "Receiver counters over the radio", "mav rx", """
[..s] RX> RX U33b bridge RUNNING 57600
[..s] RX> from FC 51234 B 812 frames
[..s] RX> FC id 1/1 RC frames 95
[..s] RX> to FC 420 B, up frames 760
""")
step("8.3", "Laptop A", "Mission Planner through the transmitter", """
close Tera Term on the USB-C port
Mission Planner: COM port of "USB Serial Device" (transmitter USB-C), 57600, Connect
""", "heartbeat within seconds, parameters in about 50-60 s, Radio Calibration bars move with the sticks")
H2("Part 9 - chat both ways (proves telemetry in both directions)")
step("9.1", "A + B", "One line each way", "Laptop A: say hello from TX\nLaptop B: say hello from RX",
     "Laptop B: [12s] TX> hello from TX\nLaptop A: [delivered to RX]   then   [15s] RX> hello from RX",
     "\"not sent: link is not CONNECTED\": Part 4.")
H2("F405 boards: what is different")
T([["Item", "F405 boards"],
   ["Boot log", "MCU: STM32F405, SYSCLK 168000000; one radio (no RF2 lines); BUSY not used, IRQ polled"],
   ["Radio pins in rf", "CS PA4, RESET PC13, DIO1 PC15 (polled), TX_EN PB9, RX_EN PB8; no cw 2 / rssi 2 / radio command"],
   ["TX console", "USB-C only (no USB-B). The same port is used by Mission Planner - close Tera Term before connecting MP"],
   ["TX inputs (Part 5)", "sticks PA1 / PA2 / PA3 / PC4; switches PB0/PB1, PD2/PC12, PB12/PB13, PB14/PB15; buttons PC6-PC9; LEDs PB4, PC0-PC2; bind button PC10"],
   ["RX console", "PA9/PA10 pads. With the bridge ON (default since 33b) the console closes 6 s after power-up: type  mav off  within 6 s to "
                  "keep it (saved), and  mav on  at the end"],
   ["RX SBUS", "PA2 = H2 pin 3 (TIM2 + DMA). H2 pin 1 is not driven"],
   ["RX MAVLink", "FC TELEM wires go to the PA9 (TX) / PA10 (RX) pads"]], [32, 142])
H2("Result sheet")
T([["Part", "Result", "Part", "Result"],
   ["1 rails TX / RX", "", "5.3 sticks / 5.4 calibration", ""],
   ["2.1 / 2.2 boot RX / TX", "", "5.5 LEDs / buzzer", ""],
   ["2.3 rf pins", "", "5.6 channels at RX", ""],
   ["3.1 - 3.4 cw / rssi", "", "6.1 bind pad", ""],
   ["4.1 / 4.2 link", "", "7.1 / 7.2 SBUS", ""],
   ["4.3 ant1 / ant2", "", "8.1 - 8.3 MAVLink", ""],
   ["5.1 / 5.2 switches / buttons", "", "9 chat", ""]], [55, 32, 55, 32])
P("For any FAIL send: the complete console text of that step from both laptops (Tera Term: Edit - Select all - Copy), the Part 1 "
  "voltages, which build you flashed, and a photo of the board area named in the \"If not\" line.")

# ---------------------------------------------------------------- 13
H1("Flight controller and Mission Planner")
H2("Wiring receiver to flight controller")
T([["Receiver", "SBUS -> FC RC IN", "MAVLink -> FC TELEM RX", "MAVLink <- FC TELEM TX", "GND / 5 V"],
   ["RX V2 (H743)", "H2 pin 1 (PB10)", "H2 pin 3 (PA2)", "H2 pin 2 (PA3)", "H2 pin 4 / pin 5"],
   ["RX F405", "H2 pin 3 (PA2)", "pad TX (PA9)", "pad RX (PA10)", "H2 GND / 5 V (check silkscreen)"]], [28, 34, 38, 38, 36])
P("TX and RX are crossed (receiver TX to FC RX). Use only <b>one</b> 5 V source. A common GND is required.")
H2("ArduPilot parameters (Config - Full Parameter List, Write Params, reboot FC)")
T([["Parameter", "Value", "Why"],
   ["RC_PROTOCOLS", "1 (all) or include SBUS", "decode SBUS on RC IN"],
   ["SERIAL1_PROTOCOL", "2 (MAVLink2)", "TELEM1 talks MAVLink to the receiver"],
   ["SERIAL1_BAUD", "57", "= 57600, the receiver default"],
   ["BRD_SER1_RTSCTS", "0", "no flow-control wires"],
   ["SR1_RC_CHAN, SR1_EXTRA1, SR1_EXT_STAT", "2 - 4 Hz", "the receiver also requests these itself"]], [58, 46, 70], mono_cols=(0,))
P("Using TELEM2 instead? Use SERIAL2_* / SR2_*.")
H2("Connect")
B(["<b>Reference view</b>: Mission Planner on the FC's own USB (Laptop C) - Setup - Mandatory Hardware - Radio Calibration. Bars move = SBUS works. "
   "Low / mid / high = 1051 / 1551 / 1951.",
   "<b>Through the radio</b>: Mission Planner on the transmitter USB-C COM port (any baud, e.g. 57600), Connect. Parameters arrive in about 50-60 s "
   "because they travel over the ~600 bytes/s telemetry link. Do not connect Laptop A and Laptop C to the same FC at the same time while testing.",
   "If it fails, on the TX console: <font name='DVM'>status</font> (tlm ratio enum 8?), <font name='DVM'>mav rx</font> (receiver bridge counters), "
   "<font name='DVM'>mav</font> (what the FC reports, including the RC values it sees)."])

# ---------------------------------------------------------------- 14
H1("Console command reference")
H2("Transmitter (USB-C, and USB-B on V2)")
T([["Command", "What it does"],
   ["help", "list commands"],
   ["status", "clock, link, rate, power, UID"],
   ["boot", "show the start-up messages again"],
   ["rates / rate &lt;idx&gt;", "list / set packet rate"],
   ["tlm &lt;0-9&gt;", "telemetry ratio enum (8 = 1:2, needed for MAVLink)"],
   ["power &lt;idx&gt;", "output power level"],
   ["map / map &lt;in&gt; &lt;ch&gt;", "show / set input-to-channel map (in = ail ele thr rud e f g h a b c d)"],
   ["inv &lt;in&gt; on|off", "reverse a stick / switch, invert a button"],
   ["btn &lt;a-d&gt; momentary|toggle", "button behaviour"],
   ["use &lt;stick&gt; on|off", "disable an unconnected stick (output stays neutral)"],
   ["cfg save|reset", "store / restore map, inv, btn, use settings"],
   ["cal start|save|show|reset", "stick calibration"],
   ["sticktest", "spread of each stick ADC (finds floating sticks); run twice 5 s apart"],
   ["pins / pins watch on|off", "raw level of every input / print every change"],
   ["led &lt;a|b|c|d|wifi|power&gt; on|off|auto, beep [ms]", "drive LEDs / buzzer"],
   ["stream on|raw|off", "print channel changes / full dump"],
   ["radio [gemini|ant1|ant2|switch]", "which module(s) transmit (V2)"],
   ["cw [1|2], rssi [1|2], rf", "radio tests (reboot after cw / rssi)"],
   ["chat, say &lt;text&gt;", "chat with the receiver"],
   ["mav, mav rx", "MAVLink bridge report / ask the receiver for its counters"],
   ["bind, reboot", "bind mode / reset"]], [70, 104], mono_cols=(0,))
H2("Receiver (UART PA9/PA10)")
T([["Command", "What it does"],
   ["help, status, boot", "as on the TX"],
   ["proto [crsf|sbus|sbus-n]", "serial output on H2 (sbus = standard inverted; sbus-n = non-inverted for a PC test). Reboots"],
   ["sbus [selftest] [map on|off] [sticks hold|live] [test on|off] [watch on|off]", "SBUS counters, last frame, read-back self-test"],
   ["stream on|raw|off, events on|off", "channel monitor; events = CH5-CH16 changes (default on)"],
   ["radio [diversity|gemini]", "two-module receive mode (V2, default diversity)"],
   ["cw [1|2], rssi [1|2], rf, rfscan", "radio tests"],
   ["mav [on|off|baud N|sniff]", "MAVLink bridge on/off (saved, reboots), baud, 10 s line sniff"],
   ["chat, say &lt;text&gt;", "chat with the transmitter"],
   ["bind, reboot", "bind mode / reset"]], [70, 104], mono_cols=(0,))

# ---------------------------------------------------------------- 15
H1("Troubleshooting")
T([["Symptom", "Likely cause", "What to do"],
   ["pio: command not found", "PATH", "export PATH=$PATH:~/.local/bin"],
   ["Build: UnknownBoard kft_h743vg", "src/boards/kft_h743vg.json missing", "repeat 9.2; check the file exists"],
   ["Build: error in a kft_*.cpp", "mixed versions of files", "repeat 9.2 (must say 32 files); send the first error: line"],
   ["Build: platform / core download fails", "network / proxy", "retry; the platform must stay ststm32@17.1.0"],
   ["CubeProgrammer: no USB device", "BOOT0 not high at power-up, charge-only cable, D+/D- swapped", "hold SW8 while powering (LED15 on), other cable"],
   ["Console empty after flashing", "board still in bootloader, wrong COM, TX/RX crossed", "release BOOT0 and power-cycle, swap adapter data wires"],
   ["F405 RX console stops after 6 s", "MAVLink bridge took the UART", "type mav off within 6 s of power-up"],
   ["clock: HSE missing - running from HSI", "crystal U26 / load caps", "board runs but timing is less accurate; check the 8 MHz crystal"],
   ["RF2 FAIL, RADIO INIT FAIL", "U13 not fitted or no 3V3_Radio2", "measure the rail, or flash the _SINGLE_RADIO build"],
   ["Both boards PASS but NO LINK", "different binding phrase or firmware version", "compare the UID lines of both status outputs; rebuild both"],
   ["Link OK, FC Radio Calibration still", "SBUS on the wrong pin, no GND, RC_PROTOCOLS", "F405: H2 pin 3; V2: H2 pin 1; sbus selftest"],
   ["Mission Planner: no heartbeat", "wrong COM (USB-B), bridge off, TELEM wiring / params, tlm not 1:2", "section 13 + mav rx / mav on the TX"],
   ["Mission Planner very slow to connect", "parameter download over ~600 B/s", "50-60 s is normal; minutes = open issue (16.4)"],
   ["Transmitter V2 does not power up", "ATtiny1614 power controller", "measure 5.1V_CTRL; its firmware is separate"]], [50, 60, 64])

# ---------------------------------------------------------------- 16
H1("Working on the code")
H2("Daily workflow")
code("""
cd ~/ExpressLRS_madh
git checkout -b <your-branch>                 never work directly on someone else's branch
... edit files in src/ ...
cd src && pio run -e KFT_RX_H743_via_DFU && pio run -e KFT_T12_H743_TX_via_DFU      build BOTH sides
cd .. && git status --short && git diff --stat
git add src/src/kft_rx_cli.cpp src/src/kft_cli.cpp         stage by NAME (never -A, never .)
git commit -m "KFT: <what and why>"
git log -p origin/<branch>..HEAD -- src/user_defines.txt  must print nothing before you push
git push -u origin <your-branch>
""")
H2("Rules that keep TX and RX compatible")
B(["Anything that changes what goes over the air (chat frames, MAVLink compact items, MSP / telemetry usage) must be changed and flashed "
   "on <b>both</b> boards together.",
   "Bump the version text when you release: \"KFT Update 33b\" appears in kft_rx_cli.cpp (status, mav), kft_cli.cpp and kft_console.cpp - "
   "grep for it: <font name='DVM'>grep -rn \"Update 33\" src/src src/include</font>.",
   "Keep KFT changes inside upstream files wrapped in <font name='DVM'>#if defined(TARGET_TX_KFT_T12)</font> / "
   "<font name='DVM'>TARGET_RX_KFT_F405</font> so other targets are unaffected and porting stays easy.",
   "Pin changes go only into the target header; the console texts (KFT_TXT_*, KFT_NAME_*) live there too.",
   "Do not change kft_sbus.cpp timing or the SX1280 SPI divider without measuring on hardware.",
   "Build all four production envs before handing out firmware (10.1, 10.2)."])
H2("Adding a new board")
B(["Copy the closest target header to <font name='DVM'>src/include/target/KFT_&lt;NAME&gt;.h</font> and change the pins from the schematic.",
   "Add an environment block to <font name='DVM'>targets/kft_t12.ini</font> or <font name='DVM'>kft_rx.ini</font> that extends the matching "
   "base and <font name='DVM'>-include</font>s the new header. New MCU family = new board json + hal_kft_*.cpp clock file.",
   "Build, flash, run section 12 completely."])
H2("Moving to a newer ELRS release (porting)")
P("Create a new branch from the newest <b>stable</b> ELRS tag (<font name='DVM'>git fetch upstream --tags; git tag -l \"3.*\"</font>; "
  "never master), then re-apply the KFT changes one feature at a time and build after each: targets/board/HAL first, then SBUS, "
  "analog handset, config defaults, MAVLink bridge, scheduler, consoles. Check every hook in 6.2 against the new upstream code. "
  "TX and RX must then both run the new version; the settings layout may change (recalibrate sticks, check the phrase).")
H2("Making an update package for someone else")
P("The KFT_UPDATE* folders show the format: a zip with <font name='DVM'>apply_update.sh</font>, <font name='DVM'>FILES.txt</font> (one repo "
  "path per line), the source files, <font name='DVM'>prebuilt/*.bin</font>, <font name='DVM'>tools/</font> and the PDFs. Prebuilt .bin files contain the binding "
  "phrase they were built with - only give them to people who may have it.")
H2("Open issues (as of Update 33b)")
B(["Stick accuracy on the T12 is still being improved (calibration / filtering in AnalogHandset.cpp).",
   "Mission Planner connect on one laptop (\"Laptop A\") took 5-6 minutes in tests; 50-60 s is expected.",
   "V2 boards: clock, both radios, SBUS on PB10 and the H2 MAVLink port are new code paths - bench-test results still to be collected.",
   "Output power values are nominal estimates (10-100 mW); measure with a power meter before flying.",
   "The T12 V2 power-controller (ATtiny1614) firmware is not part of this repository."])
H2("Glossary")
T([["Term", "Meaning"],
   ["ELRS", "ExpressLRS, the open-source RC link this firmware is based on"],
   ["OTA", "over-the-air packet format of ELRS"],
   ["CRSF", "Crossfire serial protocol, ELRS default between RX and FC (420000 baud)"],
   ["SBUS", "Futaba serial RC protocol, inverted 100000 baud 8E2"],
   ["MAVLink", "message protocol between ArduPilot and Mission Planner"],
   ["MSP", "ELRS data channel TX -> RX used for the MAVLink uplink and chat"],
   ["DFU", "USB Device Firmware Upgrade, the STM32 ROM bootloader used for flashing over USB"],
   ["SWD / ST-Link", "debug / programming interface and the programmer for it"],
   ["BOOT0", "pin that makes the STM32 start its ROM bootloader instead of the firmware"],
   ["gemini / diversity", "two-radio modes: transmit on two frequencies / receive with two modules and keep the better packet"],
   ["LQ, RSSI, SNR", "link quality %, received signal strength (dBm), signal-to-noise ratio"]], [32, 142])

# ------------------------------------------------------------------ build
out = sys.argv[1]
doc = Doc(out)
doc.multiBuild(story)
print("written", out)
