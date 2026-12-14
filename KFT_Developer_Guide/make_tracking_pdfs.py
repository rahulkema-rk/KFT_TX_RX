#!/usr/bin/env python3
# Generates the KFT tracking PDFs (no .md files):
#   KFT_Update_Tracker.pdf                 (repo root)   <- edit TRACKER below, one table row per update
#   KFT_UPDATE_46/KFT_Update46_Notes.pdf   (flash/test notes of Update 46) <- edit UPDATE46
#   KFT_UPDATE_46/KFT_Update46b_Laptop_Test.pdf (2-laptop bench test) <- LAPTOP46B
#   KFT_UPDATE_47-notbad/KFT_Update47_Notes.pdf + KFT_Update47_Laptop_Test.pdf <- UPDATE47, LAPTOP47
#   KFT_UPDATE_48-good/KFT_Update48_Notes.pdf + KFT_Update48_Laptop_Test.pdf <- UPDATE48, LAPTOP48
#   KFT_UPDATE_48r-better/KFT_Update48r_Notes.pdf + KFT_Update48r_Range_Check.pdf <- UPDATE48R, RANGE48R
#   KFT_UPDATE_49/KFT_Update49_Notes.pdf + KFT_Update49_Laptop_Test.pdf     <- UPDATE49, LAPTOP49
#   KFT_update_reconcile.pdf               (repo root, source vs firmware check of 2026-12-09) <- RECONCILE
# usage (from the repo root):  python3 KFT_Developer_Guide/make_tracking_pdfs.py
# ---- markdown-like text -> styled PDF (same fonts/colours as make_guide.py) ----
import re
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable, ListItem
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping

FD = "/usr/share/fonts/truetype/dejavu/"
for n, f in (("DV", "DejaVuSans.ttf"), ("DV-B", "DejaVuSans-Bold.ttf"), ("DVM", "DejaVuSansMono.ttf"), ("DVM-B", "DejaVuSansMono-Bold.ttf")):
    pdfmetrics.registerFont(TTFont(n, FD + f))
addMapping("DV", 0, 0, "DV"); addMapping("DV", 1, 0, "DV-B"); addMapping("DV", 0, 1, "DV"); addMapping("DV", 1, 1, "DV-B")
addMapping("DVM", 0, 0, "DVM"); addMapping("DVM", 1, 0, "DVM-B"); addMapping("DVM", 0, 1, "DVM"); addMapping("DVM", 1, 1, "DVM-B")

NAVY = colors.HexColor("#17324d"); BLUE = colors.HexColor("#1f5f99")
GRID = colors.HexColor("#b8c4d0"); HEAD = colors.HexColor("#dde6ef")
BODY = ParagraphStyle("b", fontName="DV", fontSize=9, leading=12.2, spaceAfter=4)
CELL = ParagraphStyle("c", parent=BODY, fontSize=8, leading=10.2, spaceAfter=0)
CELLH = ParagraphStyle("ch", parent=CELL, fontName="DV-B")
H1 = ParagraphStyle("h1", fontName="DV-B", fontSize=16, leading=20, textColor=NAVY, spaceAfter=8)
H2 = ParagraphStyle("h2", fontName="DV-B", fontSize=11.5, leading=15, textColor=BLUE, spaceBefore=8, spaceAfter=4)

def inline(t):
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"`([^`]+)`", r'<font face="DVM" color="#7a2e0e">\1</font>', t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    return t

def table(rows, width):
    hdr, body = rows[0], rows[1:]
    n = len(hdr)
    # column widths from text length, capped
    lens = [max(len(r[i]) if i < len(r) else 0 for r in rows) for i in range(n)]
    words = [max((len(wd) for r in rows if i < len(r) for wd in r[i].split()), default=4) for i in range(n)]
    mins = [min(words[i], 40) * 5.4 + 10 for i in range(n)]              # points: a column never breaks inside a word
    w = [min(max(l, 6), 90) for l in lens]
    spare = max(width - sum(mins), 0)
    tot = sum(w)
    cw = [mins[i] + spare * w[i] / tot for i in range(n)]
    if sum(cw) > width: cw = [c * width / sum(cw) for c in cw]
    data = [[Paragraph(inline(c), CELLH) for c in hdr]] + [[Paragraph(inline(r[i] if i < len(r) else ""), CELL) for i in range(n)] for r in body]
    t = Table(data, colWidths=cw, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, GRID), ("BACKGROUND", (0, 0), (-1, 0), HEAD),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
    return t

def build(text, out, wide=False, footer=""):
    if not os.path.isdir(os.path.dirname(out)):
        print("skipped (folder removed):", out)
        return
    size = landscape(A4) if wide else A4
    doc = SimpleDocTemplate(out, pagesize=size, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    width = size[0] - 28 * mm
    story, lines, i = [], text.strip("\n").split("\n"), 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells): rows.append(cells)
                i += 1
            story += [table(rows, width), Spacer(1, 5)]
            continue
        m = re.match(r"(\s*)(- |\d+\. )(.*)", ln)
        if m:
            numbered = m.group(2)[0].isdigit()
            items = []
            while i < len(lines):
                m = re.match(r"(\s*)(- |\d+\. )(.*)", lines[i])
                if not m or (m.group(2)[0].isdigit()) != numbered: break
                txt = m.group(3); i += 1
                while i < len(lines) and lines[i].startswith("   ") and not re.match(r"\s*(- |\d+\. )", lines[i]):
                    txt += " " + lines[i].strip(); i += 1
                items.append(ListItem(Paragraph(inline(txt), BODY), leftIndent=12))
            story.append(ListFlowable(items, bulletType="1" if numbered else "bullet", start="1" if numbered else None,
                                      bulletFontName="DV", bulletFontSize=8, leftIndent=12))
            continue
        if ln.startswith("# "): story.append(Paragraph(inline(ln[2:]), H1))
        elif ln.startswith("## "): story.append(Paragraph(inline(ln[3:]), H2))
        elif ln.strip(): story.append(Paragraph(inline(ln), BODY))
        i += 1
    def foot(c, d):
        c.saveState(); c.setFont("DV", 7); c.setFillColor(colors.grey)
        c.drawString(14 * mm, 8 * mm, footer); c.drawRightString(size[0] - 14 * mm, 8 * mm, "page %d" % d.page); c.restoreState()
    doc.build(story, onFirstPage=foot, onLaterPages=foot)


TRACKER = r"""
# KFT Update Tracker

**Current best (2026-12-10): Update 48** for the MAVLink link; **Update 49** (untested) is the range/RF fix to test next: (`KFT_UPDATE_48-good`, TX_V2_update48 + RX_F405_update48): MP connects through the TX with all parameters within 3 minutes (reconnect within 1 minute); HUD and RC match the FC with only milliseconds of delay.

Results: "reported by me" = Rahul's bench result. "built, untested on hardware" = compiled only. "(from README)" = what the update's own README said about the previous result.

| Update | Change | Bins | Result |
|---|---|---|---|
| 25 | Config/storage changes, F405 TX + RX | KFT_T12_release / KFT_RX_2400_F405 | Not recorded |
| 28 | Diagnosis for the FC → RX telemetry hop | — | (from README) link and SBUS good; 0 bytes came back from the FC |
| 29 | Forced bridge ON + TX tlm 1:2 defaults | — | (from README) no link; both defaults removed in 30 |
| 30 | Update 28 + RX sets SBUS once on first boot, bridge off by default | KFT_T12_release / KFT_RX_2400_F405 | (from README of 31) works on the bench |
| 31 | Update 30 + TX default telemetry 1:2; F405 RX console always on | RX_update31 | Reported working (RX console). MP connects but slow, Radio Calibration lags |
| 32 | Compact RC/parameter items (KftMavPack.h), 3 parameter requests in flight | KFT_Update32.zip | Not recorded |
| 33 | Port to V2 boards (H743 TX + H743 RX), dual radio. DIO1 wrongly on PB4 | TX/RX_V2_update33 | Not recorded (DIO1 pin bug) |
| 33a | 33 + H743 RX bridge on by default | TX/RX_V2_update33a | Not recorded |
| 33a DIO1fix | H743 TX, DIO1 on PB5 | TX_V2_update33a_DIO1fix | Reported working (first link, with RX 31) |
| 33b | H743 single-radio TX + RX | RX_F405_update33b | Failed to link (RADIO FAILED, 0xFFFF) |
| 35 | SBUS also on PB10 | RX/TX update35 | Reported working (RC in MP via FC) |
| 36 | Median filter on sticks only | RX/TX update36 | Reported working, best RC feel |
| 37 | Fake-FC tool, button stretch, SBUS snapping | — | Worse RC |
| 37b | Bridge on H2 pins 2/3, console on H3 | RX update37b + TX 36 | Not reported |
| 38 / 38b | Compact parameters, MAVFTP blocked | RX update38 / 38b + TX 36 | Not reported |
| 39 | TX sets telemetry 1:2 | TX update39 + RX 38 | Not reported |
| 40 | Link meter lines in MP Messages | RX/TX update40 | MP via TX connected once, then random failures |
| 41 | Faster attitude, power-up radio retry | RX/TX update41 | TX did not connect MP |
| 42 / 42b | RX auto-restart (7 s, max 3), patient crystal start | RX update42b | Built, untested on hardware (source missing) |
| 43 | Bisect test plan only (A: 40+40, B: 42b+TX40) | — | Not run |
| 44 | RX restarts itself once if no link within 8 s of power-up; `start:` word in the MP "RX clk" line. Base = Update 41 rebuilt from zips | RX_F405_update44 / TX_V2_update44 | Reported by me: `start:soft` seen (self-restart fired, then linked); RC still needed reset in some tries; MP via TX never finished params (25–94 B/s, prm2) |
| 45 | Update 41 "fast HUD" off (back to Update 40 data flow); new MP line `RX fc.. up.. pv.. q.. p.. d..` | RX_F405_update45 / TX_V2_update45 | Reported by me (2026-12-10): MP via TX **finished params after ~32 min** (10:21→10:54). Radio 100–300 B/s, `pv11864` for 1059 params, `q1128 d7694`, pacer stalled `pI467`. HUD/RC first frozen, then 3–4 s late |
| 46 | TX parameter cache answers MP repeats locally; telemetry ack in uplink MSP packets (hello, `k1`); RX parameter queue without duplicates; HUD lane during download; 62-byte packages. Its RX bin was removed (overrun bug); source of 46b in `KFT_UPDATE_46/KFT_source_update46b.tar.gz` | RX_F405_update46 / TX_V2_update46 | Reported by me (2026-12-10): **MP via TX does not connect** |
| 46b | RX only: fixes a 1-byte buffer overrun (41-byte COMMAND_LONG in a 40-byte buffer) in the "fast HUD" attitude request, present in every fast-HUD build (41, 44, 46). First update with a laptop test PDF | RX_F405_update46b + TX_V2_update46 | Reported by me (2026-12-10, 12:05–12:30): connects, HUD/PreArm text/current shown, but **parameters starve**: 12:08 MP timeout error, 12:27 retry crawled (about 5 % after minutes) |
| 47 | Air mode **333 Hz Full** + 12ch switch mode forced on the TX (about 2.7× telemetry bandwidth); RX listens at 333 first. RX: parameters get every other turn (fair share), full 62-byte packages, **prefetch** of the parameter list into the TX cache right after link-up. TX: MP's list request gets everything cached at once. Meter `KFT333 1:2 …` | RX_F405_update47 / TX_V2_update47 | Reported by me (2026-12-10): **connects, all 1,059 parameters arrive**. Run 1: about 5 min (12:52→12:57). Run 2: about 9 min (13:07→13:16). Radio only 150–500 B/s (expected 1000–1500), `lq` 92–100. The RX finished its pass with only 543 (run 1) / 798 (run 2) in the TX cache; the rest crawled in at about 1 per 4 s. `bad` climbed to 326, only while parameters flowed. Folder renamed `KFT_UPDATE_47-notbad` |
| 48 | Fixes a data-loss bug in the ExpressLRS telemetry sender/receiver (piece re-cut to a different size on a repeat; piece 1 repeat reset the confirm): every uplink MAVLink packet triggered it. RX: no main-loop/interrupt race, next package ready in advance, parameters 3 of 4 turns. TX: **gap filling** (asks the RX for exactly the missing parameters), stream re-sync after damage, raw frames checked. Meters `… g<n>`, `RX … n<n>` | RX_F405_update48 / TX_V2_update48 | Reported by me (2026-12-10): **good.** First test: MP connected through the TX with all parameters within 5 min (Update 47: 5–9 min). Second session (14:31–14:34): **first connect within 3 min, reconnect within 1 min**; `pc1059/1059 g0`, `bad` only 0 → 6 in 3 min, `lq100`, RX `q0 d0 k1 n0`, 300–590 B/s with the list complete. HUD and RC data correct and matching, only milliseconds behind the FC's own MP connection. Current best version |
| 48r | Range-test TX only (RX stays 48): new MP line `LNK u<uplink dBm> q<uplink LQ> s<SNR> d<downlink dBm> q<LQ> s<SNR> p<mW>`, transmit power fixed (dynamic power off): normal bin **100 mW**, range-test bin **10 mW**. Detailed ground range-check procedure PDF | TX_V2_update48r / TX_V2_update48r_10mW + RX_F405_update48 | Tested by me (2026-12-10). **Power fix did not apply: both bins showed `p50`** (a model change after boot replaced it). Bench, TX antenna on RF2: `u-88…-91 q70–85` at 1–2 m (should be about -30 dBm, q100), downlink `d-66…-72`; link lost at about 1 m (10 mW bin) and 2–2.5 m (100 mW bin). TX antenna moved to **RF1/U2**: ground walk, antennas facing, clear line of sight: **20–25 m**; crossed antennas with cars in between: **15 m**. HUD, RC and battery correct within that. Expected at 50 mW: several km, so about 40–45 dB is still missing (hardware) |
| 49 | TX: transmits on **radio 1 (U2) only** (Gemini off: radio 2 has no antenna and the F405 RX has one radio); both radios still receive. Fixed power now enforced every 500 ms (100 mW; 10 mW bin). `LNK … d<radio1>/<radio2> …`. RX: telemetry power fixed **100 mW** (was 10 mW), `RX clk … p<mW>`. Bench RF-fault test PDF | TX_V2_update49 / TX_V2_update49_10mW + RX_F405_update49 | **Built, untested on hardware** |

## Where the files are (cleanup of 2026-12-09)
Kept:
- `C:\Users\kemar\Downloads\RX_F405_update40.bin` (md5 47d41d29…) and `TX_V2_update40.bin` (md5 7afdb6db…): rollback, the only pair that ever connected MP via the TX.
- `C:\Users\kemar\Downloads\KFT_UPDATE43.zip`: holds `RX_F405_update42b.bin` (md5 9fd1438f…) and the 40 pair.
- `C:\Users\kemar\Downloads\KFT_UPDATE36/37b/38/39/41.zip`: the source the current baseline (rebuilt Update 41) was made from.
- `ExpressLRS_madh_backup/KFT_UPDATE_44`, `KFT_UPDATE_45`, `KFT_UPDATE_47-notbad` (rollback) and `KFT_UPDATE_48-good` (current best): each with bins, source, notes and laptop test PDFs. The folders of Updates 44, 45 and 46 were removed from the workspace by me (2026-12-10); their results stay in the table above.
- `~/ExpressLRS_madh_backup_20261209_151759.tar.gz`: the backup before today's sync.
- `ExpressLRS_madh` (main workspace): untouched.

Deleted (outcomes above): the Downloads folders KFT_UPDATE30, 31, 32, 33, 33a, 36, 37b, 38, 39, 41, 43 (unzipped copies; 30–33a had no zip). In the backup: KFT_UPDATE25, KFT_UPDATE35_out, KFT_UPDATE38_out, KFT_UPDATE38b_out, rx.log. In home: KFT_UPDATE33b, KFT_Update32.zip, KFT_T12_TX.bin.
"""

UPDATE46 = r"""
# KFT Update 46 / 46b: fast Mission Planner connect through the TX, live HUD

**Status: built, untested on hardware.** Not cleared for flight. The step-by-step bench test is in **KFT_Update46b_Laptop_Test.pdf** (same folder).

| File | Flash to | md5 |
|---|---|---|
| `TX_V2_update46.bin` | T12 V2 transmitter (H743), USB-C. Unchanged in 46b: if it is already flashed, leave it. | `c4b2ae4b7151f0db54db6849f6058e1a` |
| `RX_F405_update46b.bin` | F405 receiver, RX USB | `71320805a6e682d9830052255baef1cd` |
| `KFT_source_update46b.tar.gz` | full `src/` of 46b | `472ce4116f8cfb3c4224468e31f21e17` |

`RX_F405_update46.bin` was removed: do not use it. Flash: STM32CubeProgrammer, USB DFU, BOOT0, address `0x08000000`.

## 46b: why Update 46 did not connect (reported 2026-12-10)
The receiver builds its 10 Hz attitude request to the FC (COMMAND_LONG, the "fast HUD") in a **40-byte buffer, but the frame is 41 bytes**. One byte was written past the buffer every 10 s, corrupting the receiver's memory. This code runs only when the fast HUD is on, and that matches the history: **every version with it on (41, 44, 46) failed to connect MP through the TX; 40 and 45 (off) connected.** 46b makes the buffer 64 bytes with a length check. Nothing else changed. The banner reads "Update 46b" and the MP line reads `RX U46b`.

## What the Update 45 log showed (10-12-2026, 10:21 → 10:54)
- The FC sent about **1800 B/s**, but the RX handed only **100–300 B/s** to the radio (`up`), and the TX received the same (`B/s`).
- `pv11864`: the FC sent 11,864 parameter values for a list of **1,059**. Mission Planner kept asking again for parameters that were still waiting in the RX queue.
- `q1128 d7694`: the RX queue was full of those repeats (1,128 waiting, 7,694 thrown away). `pI467/1059`: the RX's own paced download had stalled at parameter 467.
- Parameters go ahead of telemetry, so the HUD/RC data sat behind that queue: no HUD at first, then 3–4 s late until the queue emptied (`q0` at 10:56:48).

Root cause: Mission Planner's repeat requests went up the radio. In KFT mode, the TX→RX packets that carry MAVLink did **not** carry the telemetry acknowledgement, so every uplink packet cost the RX a downlink slot. More requests → slower downlink → more timeouts → more requests. This loop explains the 32 minutes.

## What changed
**Transmitter**
1. **Parameter cache.** Every parameter that arrives is kept on the TX. Mission Planner's repeat requests are answered from the TX at USB speed and no longer go up the radio. Requests for parameters that are still arriving are not sent up (the RX delivers the whole list in order anyway). A second connect, or Refresh Params, is served from the cache in a few seconds.
   The cache is cleared when the radio link drops or the parameter count changes. `PARAM_SET` (writing a value) still goes to the FC, and the FC's answer updates the cache.
2. **Telemetry acknowledgement in every uplink packet**, including MAVLink packets, as in standard ELRS MAVLink mode. The TX sends a short "hello" every 5 s so the RX knows it can trust this.
3. MAVFTP requests are refused on the TX (they used to make one radio round trip first).
4. USB output buffer 2 KB → 8 KB.

**Receiver**
1. Uses the acknowledgement from the TX's MAVLink packets once the hello arrives (`k1` in the MP line). With an older TX it stays `k0` and works as before.
2. **No duplicate parameters in the queue.** A parameter that is already waiting is updated in place, never queued twice. Repeat requests for a parameter that is already waiting or coming are not sent to the FC.
3. The paced download no longer gives up while it is only waiting for the radio (the `pI467` stall).
4. **HUD during the download:** attitude goes out every 300 ms while parameters are waiting and every 150 ms otherwise (compact 15-byte item). VFR_HUD, battery (SYS_STATUS) and position go before the next parameter when they are more than twice late. Out of the download: VFR_HUD/position every 500 ms, battery every 600 ms. The RX asks the FC for attitude at 10 Hz.
5. Radio packages are filled up to 62 bytes while parameters are waiting. The slot after each package now carries data instead of a spare link-statistics packet.

Not changed: RC/SBUS (Update 36 feel), the 8 s cold-start self-restart, air rate (250 Hz, telemetry 1:2).

## Expected
- Radio downlink about **450–550 B/s** (was 100–300).
- First parameter download about **45–75 s** for 1,059 parameters. A reconnect from the cache takes a few seconds.
- HUD/RC: about 0.2–0.5 s behind, also during the download.

## Mission Planner Messages lines
- TX: `KFT 1:2 <B/s> lq<downlink %> prm<params> bad<errors> pc<cached>/<count>`.
  Hz and att were removed to make room. `pc` should climb to the count, e.g. `pc1059/1059`.
- RX: `RX fc.. up.. pv.. q.. p<state><next>/<count> d.. k<0|1>`. Expect `k1`, `pv` close to the count (not 10×), `q` small, `d0`.

## Test
See **KFT_Update46b_Laptop_Test.pdf** (2-laptop bench: what to plug in first, expected results, troubleshooting, results sheet).
- `k0` on the RX line: the RX is not Update 46b, or the hello is not arriving.
- `lq` well below 100: the downlink is losing packets (antennas, distance, power).
- `B/s` still around 100–300 with `k1` and `lq` near 100: tell me. The next step would then be the 333 Hz Full air rate (10 bytes per telemetry packet, about 3× the bandwidth, about 3 dB less range).

## Known limits
- The cache trusts that parameters change only through this TX. If you change a parameter on the FC over its own USB (another Mission Planner), Refresh Params via the TX shows the old value. To clear the cache, switch the TX or the RX off and on (link drop).
- 250 Hz / 1:2 carries at most about 550 B/s. Mission Planner's full stream set does not fit, so slower messages are thinned on purpose (the newest one of each type is sent).

## Before any flight
Props off for all bench work. Repeat the failsafe checks: switch the TX off, and the FC must enter RC failsafe. Do a range check.

## Rollback
Flash `RX_F405_update45.bin` (`KFT_UPDATE_45`) on the RX and keep the 46 TX: this works, without the RX-side speed-up (`k0`). Or flash the full Update 45 pair.
"""

LAPTOP46B = r"""
# Update 46b - laptop test procedure (2 laptops)

**Firmware:** TX `TX_V2_update46.bin` (unchanged), RX `RX_F405_update46b.bin`. Built, untested on hardware. **Props OFF** for the whole test.

## Your bench
| Laptop | Used for | Plugged in |
|---|---|---|
| **Laptop A** | Mission Planner (the only one) | T12 TX USB-C |
| **Laptop B** | Power only (no Mission Planner) | FC USB and RX board USB |

Wiring (unchanged): FC TELEM ↔ RX H2: TX, RX, GND only (no 5 V). FC RC input ↔ RX SBUS: signal and GND only. Antennas on both TX and RX. Keep TX and RX about 1–2 m apart.

## Part 1 - Flash (once per update)
1. On the laptop with STM32CubeProgrammer: hold the RX **BOOT0** button, plug in the RX USB, then release the button.
2. CubeProgrammer: **USB** → **Connect** → **Open file** `RX_F405_update46b.bin` → address `0x08000000` → **Download**. Wait for "File download complete".
3. Unplug the RX USB.
4. TX: only if it is not on Update 46 yet. Do the same with `TX_V2_update46.bin` through the TX USB-C.
5. Mission Planner must be **disconnected** (or closed) while you flash.

Expected: "File download complete" in CubeProgrammer, every time.

## Part 2 - Power-up order (always the same)
| Step | Do | Wait | Expected |
|---|---|---|---|
| 1 | **Laptop B:** plug in the **FC** USB | 20 s | FC boots (LEDs / start-up tune) |
| 2 | **Laptop B:** plug in the **RX** USB | 5 s | RX LED on |
| 3 | **Laptop A:** plug the **TX** USB-C in and switch the TX on | 25 s | RX and TX link (the RX may restart itself once; that is normal: `start:soft`) |
| 4 | **Laptop A:** start Mission Planner, do **not** click Connect yet | - | - |

Why this order: the FC must be talking on TELEM before the RX bridge starts, and the TX last so the RX has already started listening.

## Part 3 - Connect Mission Planner (Laptop A)
1. Top right: choose the **TX COM port** (Windows Device Manager → Ports: the STM32 / USB serial device that appears when the TX is plugged in). Baud **57600**.
2. Click **Connect**. Start a stopwatch.

| Time after Connect | Expected (estimates, not yet measured) |
|---|---|
| 0–10 s | Connect window: "Waiting for heartbeat", then "Getting Params" |
| 10 s – about 75 s | Parameter counter climbs steadily, never stops for long |
| about 45–75 s | Parameter window closes. HUD visible |

**Record:** time to heartbeat, time to parameters done.

## Part 4 - Live data checks (Laptop A)
| Check | How | Expected |
|---|---|---|
| HUD | Tilt the FC left, right, left | Horizon follows within about 0.5 s |
| RC | Setup → Mandatory Hardware → Radio Calibration; move sticks, switches and buttons | Bars follow within about 0.5 s |
| Battery | Flight Data → Quick tab: voltage and current | Values present and updating |
| Messages | Flight Data → Messages tab | Every 4 s `KFT 1:2 …B/s lq… pc…`; every 10 s `RX fc… k1` |

## Part 5 - Reconnect and parameter write
1. Click **Disconnect**, wait 5 s, then **Connect** again. Expected: parameters done in a few seconds (they come from the TX's cache).
2. Config → Full Parameter List: change one harmless parameter (not a motor or failsafe one), then **Write Params**. Then **Refresh Params**: expected, the new value is shown. Afterwards set it back to the old value and Write again.

## Part 6 - Reading the Messages lines
| Line | Good | Bad and what it means |
|---|---|---|
| `KFT 1:2 <n>B/s` | about 450–550 B/s during the download | about 100–300: the speed-up is not working: send me the screenshot |
| `lq<n>` | 90–100 | well below 100: the downlink loses packets (antennas, distance) |
| `pc<a>/<b>` | a climbs to b (for example 1059/1059) | stays far below b: parameters are not arriving |
| `RX … k1` | `k1` | `k0`: the RX is not 46b, or the TX hello is not arriving |
| `RX … q<n> d<n>` | q small, d0 | q in the hundreds or d rising: the RX queue is jammed |

## Troubleshooting
| Symptom | Do this |
|---|---|
| MP stays at "Waiting for heartbeat" (more than 30 s) | 1) Check the COM port is the TX one. 2) Unplug and re-plug the TX USB-C, wait 25 s, Connect again. 3) Still nothing: flash the RX back to `RX_F405_update45.bin` (keep the TX on 46) and connect again. Tell me which one connected. |
| Parameters stop at a number | Wait 30 s. If it does not move, Cancel, open Messages, and screenshot the `KFT` and `RX fc` lines. |
| HUD moves but 2 s or more late | Screenshot the Messages lines (B/s, lq, q). |

## Rollback
RX: `RX_F405_update45.bin` (`KFT_UPDATE_45`). TX: `TX_V2_update45.bin`. Same flashing steps as Part 1.

## Results sheet (fill in and send back with the screenshot)
| Item | Result |
|---|---|
| Date / time of test | |
| TX firmware / RX firmware | 46 / 46b |
| Heartbeat after Connect (s) | |
| Parameters done after Connect (s) | |
| Reconnect parameters done (s) | |
| HUD delay (s) | |
| RC bars delay (s) | |
| Voltage / current shown? | |
| `B/s`, `lq`, `k` values | |
| Parameter write + refresh OK? | |
| Notes | |

"""

UPDATE47 = r"""
# KFT Update 47: bigger radio pipe, parameters never starve

**Status: built, untested on hardware.** Not cleared for flight. **Flash both boards.** Step-by-step test: **KFT_Update47_Laptop_Test.pdf** (same folder).

| File | Flash to | md5 |
|---|---|---|
| `TX_V2_update47.bin` | T12 V2 transmitter (H743), TX USB-C | `dec30c940b946a601f03c5e35fa49a2e` |
| `RX_F405_update47.bin` | F405 receiver, RX USB | `2e3031c29ec80cdf0357dac74db006d9` |
| `KFT_source_update47.tar.gz` | full `src/` of Update 47 | `032f2e7eefb23df6fff0ee6c3e94a019` |

## Why the parameters loaded so slowly (all updates so far)
1. **The radio pipe was too small.** At 250 Hz with telemetry 1:2, each telemetry packet carries **5 bytes**: about 600 B/s at best. Update 45 measured only 100–300 B/s. Mission Planner's 1,059 parameters are about 24 KB on the radio, plus the HUD, RC, battery and text messages, all through that same pipe.
2. **Update 46b put the HUD ahead of the parameters.** RC changes, attitude every 300 ms, and VFR_HUD / battery / position all went first. On a 300 B/s pipe that left the parameters almost nothing. Mission Planner gives up when no parameter arrives for a while (your **12:08 timeout error**), or crawls (the 12:27 screenshot, about 5 %).
3. In Updates 44 and 45, Mission Planner's repeat requests also clogged the link (fixed in 46: the TX cache, no duplicates).

## What changed in 47
**Air mode 333 Hz Full** (ExpressLRS's own setting for MAVLink), set by the TX at every power-up. No console needed.
- 10 bytes per telemetry packet instead of 5, and 333 instead of 250 packets/s: about **2.7× the telemetry bandwidth** (about 1.3–1.6 KB/s).
- RC: 333 Hz, all 12 KFT channels in full resolution (12ch mode). CH5 stays 2-position, as before.
- **Range: about 3 dB less sensitive than 250 Hz** (-105 vs -108 dBm). Do a range check before any flight.
- The RX listens at 333 Hz first, so it links as fast as before.

**Parameters get a fair share.** While parameters are waiting, at least every other piece sent is a parameter. The HUD, RC and battery take the other turns, so both keep moving.

**Prefetch.** Right after the link comes up, the RX starts sending the whole parameter list to the TX's cache, without waiting for Mission Planner. If you open Mission Planner a minute after power-up, most or all parameters are already on the TX and arrive in seconds. Whatever is still missing follows as it arrives.

**Other:** full 62-byte radio packages always. The TX message line now reads `KFT333 1:2 <B/s> lq<%> bad<n> pc<cached>/<count>`. The banner reads Update 47, and the RX line `RX U47`.

Kept from 46/46b: TX parameter cache, acknowledgements in uplink packets (`k1`), no duplicate parameters, the buffer-overrun fix.

## Expected (estimates, not measured)
- `KFT333 … B/s`: about **1000–1500** while parameters flow (250 Hz gave 100–300).
- Connect right after power-up: parameters done in about **25–45 s**.
- Connect 60 s or more after power-up (prefetch finished): parameters in a **few seconds**.
- HUD and RC: about 0.2–0.5 s behind, also during the download.

## Notes
- The battery values in your 46b screenshot (**0.00 V, 171.5 A**) come from the FC itself. With only USB power and no flight battery, the FC measures 0 V and the current input floats. This is not a radio problem. Check it with a battery connected (props off).
- The TX cache assumes parameters change only through this TX. If they change another way, switch the TX or RX off and on.

## Rollback
Update 46 TX + 46b RX (`KFT_UPDATE_46`, 250 Hz), or the Update 45 pair (`KFT_UPDATE_45`).
"""

LAPTOP47 = r"""
# Update 47 - laptop test procedure (2 laptops)

**Firmware:** TX `TX_V2_update47.bin`, RX `RX_F405_update47.bin` (**flash both**). Built, untested on hardware. **Props OFF** for the whole test.

## Your bench
| Laptop | Used for | Plugged in |
|---|---|---|
| **Laptop A** | Mission Planner (the only one) | T12 TX USB-C |
| **Laptop B** | Power only (no Mission Planner) | FC USB and RX board USB |

The FC is never connected to Mission Planner directly: everything goes through the TX. Wiring unchanged: FC TELEM ↔ RX H2 (TX, RX, GND only). FC RC input ↔ RX SBUS (signal, GND). Antennas on both TX and RX. TX and RX about 1–2 m apart.

## Part 1 - Flash both boards
1. Mission Planner **disconnected** (or closed).
2. RX: hold **BOOT0**, plug in the RX USB, release. CubeProgrammer: **USB** → **Connect** → open `RX_F405_update47.bin` → address `0x08000000` → **Download**. Wait for "File download complete". Unplug.
3. TX: same steps with `TX_V2_update47.bin` through the TX USB-C. Unplug.

Expected: "File download complete" both times. **Both must be 47:** the TX now uses 333 Hz Full.

## Part 2 - Power-up order (always the same)
| Step | Do | Wait | Expected |
|---|---|---|---|
| 1 | **Laptop B:** plug in the **FC** USB | 20 s | FC boots (LEDs / tune) |
| 2 | **Laptop B:** plug in the **RX** USB | 5 s | RX LED on |
| 3 | **Laptop A:** plug in the **TX** USB-C, switch the TX on | 25 s | TX and RX link at 333 Hz |
| 4 | **Laptop A:** start Mission Planner. Do **not** click Connect yet | - | - |

## Part 3 - Test A: connect late (prefetch)
1. After step 3, **wait 90 s** (the RX prefetches the parameters into the TX meanwhile).
2. Top right: the **TX COM port**, **57600** → **Connect**. Start a stopwatch.

| Time after Connect | Expected (estimate) |
|---|---|
| 0–10 s | "Waiting for heartbeat", then "Getting Params" |
| about 5–15 s | Parameter window closes |

**Record:** seconds until the parameter window closed.

## Part 4 - Live data checks
| Check | How | Expected |
|---|---|---|
| HUD | Tilt the FC left, right, left | Horizon follows within about 0.5 s |
| RC | Setup → Mandatory Hardware → Radio Calibration: sticks, all switches e f g h, buttons a b c d | Every bar follows within about 0.5 s (CH1-12) |
| Messages | Flight Data → Messages | Every 4 s `KFT333 1:2 …B/s lq… pc…`; every 10 s `RX fc… k1` |
| Battery | Flight Data → Quick | Values update (USB only: 0 V is normal, the FC has no battery) |

## Part 5 - Test B: connect immediately (no prefetch)
1. Click **Disconnect**. Unplug the **TX** USB-C (or switch it off), wait 10 s, plug in / switch on again, wait 25 s.
2. **Connect at once.** Start the stopwatch.

Expected (estimate): parameters done in about **25–45 s**. The counter climbs steadily, and the HUD moves during the download.

**Record:** seconds until the parameter window closed.

## Part 6 - Reconnect and parameter write
1. **Disconnect**, wait 5 s, **Connect**. Expected: parameters in a few seconds (from the TX cache).
2. Config → Full Parameter List: change one harmless parameter (not a motor or failsafe one) → **Write Params** → **Refresh Params**. Expected: the new value is shown. Set it back afterwards.

## Reading the Messages lines
| Line | Good | Bad and what it means |
|---|---|---|
| `KFT333` | 333 | `KFT250` or other: the TX is not on 47 |
| `…B/s` | about 1000–1500 while parameters flow | below about 500: send me a screenshot |
| `lq` | 90–100 | well below 100: the downlink loses packets (antennas, distance) |
| `pc<a>/<b>` | a reaches b (for example 1059/1059) | stays far below b: parameters not arriving |
| `RX … k1` | `k1` | `k0`: the RX is not 47 |
| `RX … q<n> d<n>` | q small, d0 | q in the hundreds or d rising: the RX queue is jammed |

## Troubleshooting (no console, no FC connection needed)
| Symptom | Do this |
|---|---|
| No heartbeat after 30 s | 1) Check the COM port is the TX one. 2) Unplug and re-plug the TX, wait 25 s, Connect. 3) Still nothing: power-cycle the RX (Laptop B), wait 25 s, Connect. 4) Still nothing: roll back to the 46 TX + 46b RX pair and tell me. |
| Heartbeat but parameters do not move for 30 s | Cancel → Messages → screenshot the `KFT333` and `RX fc` lines. |
| RC bars missing for some channels | Note which channels (CH number) and tell me. |
| HUD 2 s or more late | Screenshot the Messages lines. |

## Rollback
TX `TX_V2_update46.bin` + RX `RX_F405_update46b.bin` (`KFT_UPDATE_46`, 250 Hz). Same flashing steps.

## Results sheet (fill in, send back with a Messages screenshot)
| Item | Result |
|---|---|
| Date / time | |
| TX / RX firmware | 47 / 47 |
| Test A (late connect): parameters done after (s) | |
| Test B (immediate connect): parameters done after (s) | |
| Reconnect: parameters done after (s) | |
| HUD delay (s) | |
| RC: all 12 channels move? delay (s) | |
| `KFT333 … B/s`, `lq`, `k` values | |
| Parameter write + refresh OK? | |
| Notes | |
"""

UPDATE48 = r"""
# KFT Update 48: parameters without losses, missing ones fetched at once

**Status: bench results 2026-12-10: good.** First test: all parameters within 5 min. Second session (14:31–14:34): first connect within **3 min**, reconnect within **1 min**, `bad` 0 → 6 in 3 min (Update 47: about 1 per second), `g0`, `n0`, `lq100`. HUD and RC correct, only milliseconds behind the FC's own MP connection. Not cleared for flight (range and failsafe checks still to do). **Flash both boards.** Step-by-step test: **KFT_Update48_Laptop_Test.pdf** (same folder).

| File | Flash to | md5 |
|---|---|---|
| `TX_V2_update48.bin` | T12 V2 transmitter (H743), TX USB-C | `1b2acedf108ad4ba6a5f4c3f17987245` |
| `RX_F405_update48.bin` | F405 receiver, RX USB | `49b6684385e076502510e482ddda5b5c` |
| `KFT_source_update48.tar.gz` | full `src/` of Update 48 | `85706164b9db3520ff39b3202e62b987` |

## What your Update 47 logs showed (10-12-2026)
| | Run 1 (12:52–12:57) | Run 2 (13:07–13:16) |
|---|---|---|
| All 1,059 parameters in Mission Planner | about 5 min | about 9 min |
| Radio downlink (`KFT333 … B/s`) | 300–740 B/s | 15–490 B/s (expected 1000–1500) |
| RX finished sending the whole list (`pD1059/1059`) | 12:53:39 | 13:10:51 |
| …but the TX cache had only (`pc`) | **543** of 1059 (49 % lost) | **798** of 1059 (25 % lost) |
| Then | stuck until Mission Planner asked again; the RX sent the **whole list a second time** (12:55–12:57) | the rest crawled in at about **1 parameter per 4 s** (Mission Planner's own repeats) |
| `bad` (damaged pieces) | 37 → 319 | 0 → 326 |

`lq` stayed at 92–100, so the radio packets themselves arrived. `bad` grew **only while parameters were flowing** and stood still when the link was idle. So the data was lost between the receiver and the transmitter, inside the ExpressLRS telemetry transport.

## The cause: a data-loss bug in ExpressLRS's telemetry transport
The RX cuts each radio package (up to 62 bytes) into pieces and sends one piece per telemetry packet. It sends a piece again until the TX confirms it. Two faults in the ExpressLRS code (also present upstream) broke this:
1. **A repeated piece was re-cut to a different size.** At 333 Hz Full a link-statistics packet carries 6 bytes and the other telemetry packets carry 10. Every MAVLink packet going **up** (Mission Planner's requests) forces the next packet down to be a link-statistics packet. If the confirm came one packet late, the piece was sent again at the other size. The sender then moved on by 6 bytes while the receiver had taken 10 (or the other way round). Bytes were lost or doubled, the MAVLink stream broke (`bad`), and the parameters in it were lost. That explains why it happened while parameters loaded, which is when Mission Planner sends the most.
2. **A repeat of the first piece reset the receiver's confirm.** For every second package the confirm then pointed the wrong way: the RX waited about 60 packets, gave up, and **dropped the whole package** (about 4 parameters). This also wasted radio time.

A PC simulation of this transport (the real ExpressLRS sender and receiver code, mixed 6/10-byte packets, some late confirms, 1 % packet loss):

| | Update 47 code | Update 48 code |
|---|---|---|
| Packages lost or damaged | **15.8 %** | 0.05 % |
| Good bytes per telemetry packet | 4.6 | **7.5** (+60 %) |

## What changed in 48
**Both boards (ExpressLRS transport)**
1. A repeated piece is always sent with exactly the same size. A packet of the wrong size carries a marker the receiver ignores, and the piece waits for the next packet of its own size.
2. A repeat of the first piece is recognised (same bytes) and ignored. The confirm stays right and no package is dropped.

**Receiver**
1. The main loop and the radio interrupt could both start a package at the same moment, which aborted one package and could empty the MAVLink buffer. That section is now protected.
2. While parameters are waiting, the next package is put together while the current one is still on the air, so no telemetry slot goes out empty.
3. Parameters get **3 of every 4 turns** (Update 47: 1 of 2). RC and the horizon still update every few hundred ms.
4. It answers the TX's "missing parameters" requests (below) by asking the FC for exactly those, at most 40 per second and only as fast as the radio takes them.

**Transmitter**
1. **Gap filling.** The RX sends the list in order, so a parameter more than 32 below the newest one has been lost. The TX asks the RX for exactly the missing ones (up to 64 in one 24-byte message, again after 3 s if they still have not arrived). It also does this when nothing new has arrived for 1.5 s. In Update 47 these waited for Mission Planner's own slow repeats.
2. Mission Planner's "send all parameters" while part of the list is cached: the TX replays the cache and fetches only the missing ones. In Update 47 the RX restarted the whole list from parameter 0.
3. **Stream re-sync.** After a damaged piece, the TX looks for the next real start right after the bad byte. Before, a false start could swallow up to 280 bytes (all the parameters in them). The simulation halves the parameters lost per damaged byte (1.36 → 0.63).
4. Raw MAVLink frames from the radio are checked (MAVLink 2 flags, the FC's system id, the checksum of the common messages) before they go to Mission Planner. Garbage is no longer passed on.

Kept from 47: 333 Hz Full, prefetch right after link-up, the TX parameter cache, acknowledgements in uplink packets (`k1`).

## Mission Planner Messages lines
- TX, every 4 s: `KFT333 1:2 <B/s> lq<%> bad<n> pc<cached>/<count> g<n>`. **New: `g`** = missing parameters the TX asked for again. `bad` now also counts refused raw frames.
- RX, every 10 s: `RX fc.. up.. pv.. q.. p<state><next>/<count> d.. k1 n<n>`. **New: `n`** = missing parameters the RX asked the FC for (on behalf of the TX).
- Banner: Update 48. RX line: `RX U48`.

## Expected (estimates, not measured)
- `bad`: stays low, at most a few per minute (Update 47: about 1 per second while parameters loaded).
- `B/s`: about **700–1100** while parameters flow (Update 47: 150–500).
- `pc` reaches **1059/1059 about 1–2 minutes after link-up**, even without Mission Planner connected (prefetch). Update 47 took 5–9 minutes.
- `g` small (0 to a few dozen). Large `g` with `lq` near 100: send me the screenshot.
- Mission Planner connected after `pc` is complete: parameters in a few seconds.

## Notes
- `MOT_SPIN_MIN too high 0.50 > 0.3` and `EKF3 waiting for GPS config data` in your logs come from the FC's own settings and the missing GPS. They are not radio problems.
- The TX cache assumes parameters change only through this TX. If they change another way, switch the TX or RX off and on.

## Rollback
Update 47 pair (`KFT_UPDATE_47-notbad`): it works, only slower. Same flashing steps.
"""

LAPTOP48 = r"""
# Update 48 - laptop test procedure (2 laptops)

**Firmware:** TX `TX_V2_update48.bin`, RX `RX_F405_update48.bin` (**flash both**). Built, untested on hardware. **Props OFF** for the whole test.

## Your bench
| Laptop | Used for | Plugged in |
|---|---|---|
| **Laptop A** | Mission Planner | T12 TX USB-C |
| **Laptop B** | Power | FC USB and RX board USB |

Everything is checked through the TX. Wiring unchanged: FC TELEM ↔ RX H2 (TX, RX, GND only). FC RC input ↔ RX SBUS (signal, GND). Antennas on both TX and RX. TX and RX about 1–2 m apart.

## Part 1 - Flash both boards
1. Mission Planner **disconnected** (or closed).
2. RX: hold **BOOT0**, plug in the RX USB, release. CubeProgrammer: **USB** → **Connect** → open `RX_F405_update48.bin` → address `0x08000000` → **Download**. Wait for "File download complete". Unplug.
3. TX: same steps with `TX_V2_update48.bin` through the TX USB-C. Unplug.

Expected: "File download complete" both times. **Both must be 48:** the transport fix is on both sides.

## Part 2 - Power-up order (always the same)
| Step | Do | Wait | Expected |
|---|---|---|---|
| 1 | **Laptop B:** plug in the **FC** USB | 20 s | FC boots (LEDs / tune) |
| 2 | **Laptop B:** plug in the **RX** USB | 5 s | RX LED on |
| 3 | **Laptop A:** plug in the **TX** USB-C, switch the TX on. **Note the time** (= link-up) | 25 s | TX and RX link at 333 Hz |
| 4 | **Laptop A:** start Mission Planner | - | - |

## Part 3 - Test B first: connect at once (the case that took 9 minutes in 47)
1. Right after step 3: top right, the **TX COM port**, **57600** → **Connect**. Start a stopwatch.
2. Open **Flight Data → Messages** and watch the `KFT333` line every 4 s.

| Time after Connect | Expected (estimate) |
|---|---|
| 0–10 s | "Waiting for heartbeat", then "Getting Params" |
| every 4 s | `pc` climbs steadily; `bad` stays small; `B/s` about 700–1100 |
| about 1–2 min | `pc1059/1059`, parameter window closes |

**Record:** the time when the parameter window closed, and the `KFT333` line just before it (B/s, bad, pc, g).

## Part 4 - Test A: connect late (prefetch)
1. **Disconnect.** Unplug the **TX** USB-C (or switch it off), wait 10 s, plug in / switch on again. Note the time.
2. Wait **2 minutes** without connecting (the RX fills the TX's cache meanwhile).
3. **Connect.** Start the stopwatch.

Expected (estimate): parameters done in **5–15 s**.

**Record:** seconds until the parameter window closed.

## Part 5 - Live data and write checks
| Check | How | Expected |
|---|---|---|
| HUD | Tilt the FC left, right, left | Horizon follows within about 0.5 s |
| RC | Setup → Mandatory Hardware → Radio Calibration: sticks, switches e f g h, buttons a b c d | Every bar follows within about 0.5 s (CH1-12) |
| Reconnect | Disconnect, wait 5 s, Connect | Parameters in a few seconds (cache) |
| Write | Full Parameter List: change one harmless parameter → Write Params → Refresh Params | New value shown. Set it back afterwards |

## Reading the Messages lines
| Line | Good | Bad and what it means |
|---|---|---|
| `KFT333` | 333 | anything else: the TX is not on 48 |
| `…B/s` | about 700–1100 while parameters flow | below about 400: screenshot |
| `lq` | 90–100 | well below 100: the downlink loses packets (antennas, distance) |
| `bad<n>` | stays small (a few per minute at most) | climbs about 1 per second as in 47: one board is not on 48 |
| `pc<a>/<b>` | a reaches b within about 2 min of link-up | stuck for more than 30 s: screenshot |
| `g<n>` | 0 to a few dozen | hundreds: many parameters are still being lost: screenshot |
| `RX … k1 n<n>` | `k1`; `n` about the same as the TX's `g` | `k0`: the RX is not 48. `n` stays 0 while `g` grows: the requests do not reach the RX |
| `RX … q<n> d<n>` | q small, d0 | q in the hundreds or d rising: the RX queue is jammed |

## Troubleshooting (no console needed)
| Symptom | Do this |
|---|---|
| No heartbeat after 30 s | 1) Check the COM port is the TX one. 2) Unplug and re-plug the TX, wait 25 s, Connect. 3) Still nothing: power-cycle the RX (Laptop B), wait 25 s, Connect. 4) Still nothing: roll back to the Update 47 pair and tell me. |
| Parameters stop moving for 30 s | Do not cancel yet. Screenshot the last `KFT333` and `RX fc` lines, then wait one more minute (gap filling may still be running). |
| HUD 2 s or more late during the download | Screenshot the Messages lines. |

## Rollback
Update 47 pair (`KFT_UPDATE_47-notbad`). Same flashing steps.

## Results sheet (fill in, send back with a Messages screenshot)
| Item | Result |
|---|---|
| Date / time | |
| TX / RX firmware | 48 / 48 |
| Test B (connect at once): parameters done after (s) | |
| Test A (connect after 2 min): parameters done after (s) | |
| `B/s` / `bad` / `g` at the end of Test B | |
| `RX … n` / `q` / `d` at the end of Test B | |
| HUD delay (s) | |
| RC: all 12 channels move? delay (s) | |
| Reconnect / write + refresh OK? | |
| Notes | |
"""

UPDATE48R = r"""
# KFT Update 48r: range-check build (TX only)

**Status: built, untested on hardware.** Not cleared for flight. The RX stays on Update 48. Procedure: **KFT_Update48r_Range_Check.pdf** (same folder).

| File | Flash to | md5 |
|---|---|---|
| `TX_V2_update48r.bin` | T12 V2 TX: **normal use and flying**, 100 mW | `f85addbd4dc318c14f6c46d919483d59` |
| `TX_V2_update48r_10mW.bin` | T12 V2 TX: **ground range test only**, 10 mW | `2410362948e625ee5262069fef08ea1a` |
| `RX_F405_update48.bin` | F405 RX: unchanged Update 48 (copy, skip if already flashed) | `49b6684385e076502510e482ddda5b5c` |
| `KFT_source_update48r.tar.gz` | full `src/` of 48r | `66ae7122bbe39affe6257d3faf6142e8` |

## What changed (TX only, everything else is Update 48)
1. **New Mission Planner line every 4 s** (Messages tab), made on the TX, so it costs no radio bandwidth:
   `LNK u-71 q100 s9 d-68 q100 s8 p100`

| Field | Meaning | Good | Near the limit (333 Hz Full) |
|---|---|---|---|
| `u` | signal strength at the **RX** (uplink, your sticks), dBm | above -90 | -100 or lower |
| `q` (1st) | uplink link quality % (RC packets that arrive) | 90–100 | below 70 |
| `s` (1st) | uplink SNR, dB | above 0 | below -3 |
| `d` | signal strength at the **TX** (downlink, telemetry), dBm | above -90 | -100 or lower |
| `q` (2nd) | downlink link quality % | 90–100 | below 70 |
| `s` (2nd) | downlink SNR, dB | above 0 | below -3 |
| `p` | TX transmit power, mW | 100 (or 10 in the 10 mW bin) | — |

2. **Fixed transmit power**, dynamic power off. Until now the TX ran at the ExpressLRS default of 50 mW. 48r: **100 mW** (the current maximum in this firmware; nominal, not measured). The 10 mW bin is only for the ground test.
3. Banner: Update 48r. Air mode unchanged: 333 Hz Full.

## About "15 km horizontal, 100 km vertical"
- **100 km vertical is not possible, with any firmware.** This is not a radio limit: no multirotor flies anywhere near that height (air too thin, battery), and legal drone flying in India is limited to about **120 m (400 ft)** above ground in green zones.
- **15 km horizontal** is possible on 2.4 GHz with ExpressLRS, but **not** with the current setting (333 Hz Full, 100 mW). It needs a slower air mode plus more power and good antennas. 15 km is far beyond visual line of sight, which needs **DGCA permission** (BVLOS).

Range estimate per air mode (free space, 2 dBi antennas on both ends, **15 dB safety margin** for antenna angle, body, ground and interference; the theoretical maximum is about 5.6 times further):

| Air mode | Sensitivity | 10 mW | 100 mW | 250 mW | 500 mW | MAVLink downlink |
|---|---|---|---|---|---|---|
| **333 Hz Full (48 / 48r)** | -105 dBm | 1.6 km | **4.9 km** | 7.8 km | 11 km | about 500 B/s (measured) |
| 250 Hz | -108 dBm | 2.2 km | 6.9 km | 11 km | 15.5 km | about 300 B/s |
| 100 Hz Full | -112 dBm | 3.5 km | 11 km | **17 km** | 25 km | about 150–200 B/s |
| 50 Hz | -115 dBm | 4.9 km | **15.5 km** | 24 km | 35 km | about 50–80 B/s |

Estimates from the link budget, not measured. The ground station also needs height: at 15 km the radio path needs about **13 m** of clearance at the midpoint (Fresnel zone), so a ground station at 1.5 m high loses a lot. A tripod or mast helps.

## Recommendation: range-check 48r first, then the long-range version
1. **48r first (this folder).** It measures **your** hardware: the E28 power is set from the datasheet and has never been measured, the antennas and their placement are unknown, and failsafe has not been tested yet. With a long-range build first, a failure could be the hardware or the new firmware, and we could not tell which.
2. **Then Update 49 (long range), designed from your 48r numbers:**
   - A **mode switch on the TX**: "setup" = 333 Hz Full (fast parameter download on the ground), "range" = 100 Hz Full or 50 Hz for flying far. Parameters come from the TX cache, so the slow telemetry in range mode still gives HUD, battery and RC.
   - **Power 250–500 mW** (the E28-2G4M27SX is rated about 500 mW). Raised only after the 10 mW / 100 mW comparison in the procedure confirms that the power steps behave, and within the legal limit (check the current WPC limit for 2.4 GHz).
   - Better antennas: a directional/patch antenna on the ground station, on a mast.
3. GPS and failsafe on the FC have to work before any range flight: your logs show `EKF3 waiting for GPS config data` (no GPS) and `PreArm: MOT_SPIN_MIN too high`. Without GPS there is no Return-To-Launch.

## Rollback
Normal use: `TX_V2_update48.bin` (`KFT_UPDATE_48-good`).
"""

RANGE48R = r"""
# Update 48r - range check procedure (ground, no flying)

**Goal:** measure how far the radio link reaches with **your** TX, RX, antennas and drone, check that failsafe works, and find antenna dead spots, all **on the ground with props off**. These numbers decide the long-range version (Update 49) and the safe distance for later flights.

**Props OFF for every part of this test.** The FC and RX are powered from a **USB power bank**, not the flight battery, so the motors cannot spin.

## What you need
| Item | Why |
|---|---|
| Laptop A + Mission Planner + T12 TX (charged) | reads the `LNK` line while you walk |
| Drone (FC + RX) with a **USB power bank** with 2 USB ports | FC and RX powered, motors dead |
| A box / chair / table about **1 m** high | puts the drone above the grass |
| Phone with GPS (Google Maps "Measure distance", or a GPS app) | the distance at each stop |
| A second person (helper) at the drone | turns the drone, watches it |
| Open field, at least **1 km** of clear straight line of sight | no buildings, trees, cars, Wi-Fi routers in between |
| Results sheet (last page), pen | record |

Firmware to have ready: `TX_V2_update48r_10mW.bin`, `TX_V2_update48r.bin`, RX `RX_F405_update48.bin` (already on the RX if it is on 48).

## Part 1 - At home: flash and bench check (15 min)
1. Flash the TX with `TX_V2_update48r.bin` (100 mW): hold BOOT0, TX USB-C, CubeProgrammer → USB → Connect → file → `0x08000000` → Download. The RX stays on Update 48.
2. Power up as always: Laptop B (or the power bank): FC, then RX. Laptop A: TX, wait 25 s, Mission Planner → TX COM port, 57600 → Connect.
3. Messages tab, every 4 s:
   - `KFT333 1:2 …B/s lq100 … pc1059/1059 g0` (as in 48)
   - **new:** `LNK u… q… s… d… q… s… p100`

| Bench check (TX and RX 1–2 m apart) | Expected |
|---|---|
| `p` | **100** |
| `u` and `d` | about -20 to -50 dBm (very strong) |
| both `q` | 100 |
| both `s` | about +8 to +12 |

4. **Failsafe check (important, do it before going to the field):**
   1. In Mission Planner: Config → Full Parameter List: note `FS_THR_ENABLE` (should be 1 or more) and `FS_THR_VALUE`. Radio Calibration screen open.
   2. **Switch the TX off.** Within about 1 s the FC must report **radio failsafe** (Messages: "Radio Failsafe", or the RC bars freeze / throttle goes below `FS_THR_VALUE`). You will lose MP too (it goes through the TX), so watch the FC LEDs / buzzer, and check the Messages tab after reconnecting.
   3. Switch the TX on again: link back within about 5–25 s, "Radio Failsafe Cleared".
   4. **If the FC does NOT go into failsafe: stop here and tell me.** The RX SBUS output must signal failsafe; flying is not allowed without it.
5. Flash the TX with `TX_V2_update48r_10mW.bin`, connect again: `LNK … p10`. On the bench `u` and `d` should be about **10 dB lower** than with 100 mW (for example -40 → -50). Write both values in the results sheet: this is the first check that the power setting really changes the output.

## Part 2 - In the field: set-up
1. Put the drone on the 1 m box, **antennas vertical** (the RX antenna as it will be mounted in flight). Note how the drone faces (for example "nose north").
2. Power bank → FC USB and RX USB. Wait 20 s.
3. TX (**10 mW bin**) + Laptop A at the drone. Connect Mission Planner. Check `LNK … p10`, `pc1059/1059`.
4. Hold the TX as in flight: antennas vertical, at chest height, **not** behind your body (face the drone).
5. Open Setup → Mandatory Hardware → **Radio Calibration** in a second Mission Planner tab (or switch between it and the Messages tab).

## Part 3 - Walk-out at 10 mW (the main measurement)
Walk straight away from the drone. **Stop every 50 m** (every 100 m after 500 m), face the drone, wait for **two** `LNK` lines (8 s), and record:

| Record at each stop | Where |
|---|---|
| distance (phone GPS) | phone |
| `u`, first `q`, `d`, second `q` | `LNK` line |
| RC bars follow the sticks? (yes / slow / no) | Radio Calibration |
| HUD moves when the helper tilts the drone? | Flight Data |

**Stop walking** when **any** of these happens and mark this point **"10 mW limit"**:
- first `q` (uplink) below **70** in both lines, or
- `u` at **-100 dBm or lower**, or
- the RC bars stop following, or the `KFT333`/`LNK` lines stop arriving.

Expected (estimate): 10 mW limit at about **300–800 m** on the ground. Any value is useful.

## Part 4 - At the 10 mW limit: antenna directions
1. Phone call to the helper: turn the drone on its box by **90°**, wait 8 s, record `u` and `d`. Repeat for 180° and 270°. Then back to 0°.
2. You turn yourself (and the TX) by 90° steps the same way, record `u` and `d`.
3. A direction that is **10 dB or more worse** than the best one is an antenna dead spot: write down which way. This shows where the RX antenna must move on the drone.

## Part 5 - At the 10 mW limit: link loss and recovery
1. Walk **another 100–200 m** until the link drops (the `LNK` lines stop, Mission Planner shows "no heartbeat" / link lost).
2. Helper at the drone: FC **in failsafe**? (LEDs / buzzer / "Radio Failsafe" in the Messages tab later). Record yes / no.
3. Walk back towards the drone. Record the distance where the link comes back, and how many seconds it took.

## Part 6 - 100 mW check (same field)
1. Back at the drone: flash `TX_V2_update48r.bin` (100 mW) on Laptop A, or switch to a second TX if you prepared one. Connect, `LNK … p100`.
2. Walk to the **10 mW limit point** again. Record `u`, `q`, `d`, `q`.
   - Expected: `u` about **6–10 dB better** than at 10 mW, `q` 100.
   - If it is not better: the power setting does not work as expected: tell me before any long-range work.
3. If the field is long enough, keep walking at 100 mW until the same stop rule as Part 3 and mark the **"100 mW limit"** (estimate: about 1.5–2 times the 10 mW distance on the ground).

## How the numbers are used (I will do the calculation)
- On the ground the signal falls about twice as fast as in the air (antennas near the grass), so these distances are **much shorter** than the flying range. That is why this is a safe, conservative test.
- From `u` at known distances, I calculate the margin in dB to the sensitivity limit (-105 dBm at 333 Hz Full). A link is considered safe while the margin is **at least 15 dB**: `u` at -90 dBm or better.
- For flying later: only within the distance where the margin was 15 dB or more at 100 mW, scaled with the air-vs-ground factor, and only within line of sight and the legal limits.

## Safety rules (always)
- Props off. FC on the power bank, never on the flight battery for this test.
- Do **not** fly any range test until: failsafe confirmed (Part 1.4 and Part 5), GPS working (Return-To-Launch), `MOT_SPIN_MIN` fixed, and DGCA rules followed (line of sight, height limit about 120 m).
- 100 km vertical is not possible with any firmware or drone; 15 km horizontal needs the long-range version (Update 49) and DGCA BVLOS permission.

## Troubleshooting
| Symptom | Do this |
|---|---|
| No `LNK` line | TX is not 48r: flash again. MP must be connected through the TX. |
| `p` shows 50 | old TX firmware: flash 48r. |
| `u` values look positive or 0 | the RX has not sent link statistics yet: wait 10 s, reconnect. Tell me if it stays. |
| Link drops already below 100 m at 10 mW | Check antennas are screwed on (TX and RX), vertical, not touching carbon/metal. Repeat at 100 mW. Tell me. |
| FC does not go into failsafe with TX off | Stop. Do not fly. Tell me (RX SBUS failsafe needs a fix). |

## Results sheet
| Item | Result |
|---|---|
| Date / place / weather | |
| Drone height on box (m), antenna position on drone | |
| Bench 100 mW: `u` / `d` | |
| Bench 10 mW: `u` / `d` | |
| Failsafe with TX off on the bench (yes/no, seconds) | |

**Walk-out at 10 mW**
| Distance (m) | `u` dBm | uplink `q` | `d` dBm | downlink `q` | RC ok? | HUD ok? |
|---|---|---|---|---|---|---|
| 50 | | | | | | |
| 100 | | | | | | |
| 150 | | | | | | |
| 200 | | | | | | |
| 250 | | | | | | |
| 300 | | | | | | |
| 400 | | | | | | |
| 500 | | | | | | |
| 600 | | | | | | |
| 700 | | | | | | |
| 800 | | | | | | |
| 10 mW limit: | | | | | | |

**At the 10 mW limit**
| Item | Result |
|---|---|
| Drone turned 0 / 90 / 180 / 270°: `u` | |
| TX turned 0 / 90 / 180 / 270°: `u` | |
| Link lost at (m) / FC in failsafe? | |
| Link back at (m) / after (s) | |
| 100 mW at the 10 mW limit point: `u` / `q` / `d` / `q` | |
| 100 mW limit (m), if reached | |
| Notes | |
"""

RECONCILE = r"""
# KFT source vs firmware reconcile (2026-12-09)

Everything below was checked by building on this machine and comparing `strings` output. Nothing was tested on hardware.

## 1. What the workspace source really is

| Where | Banner in source | Lineage |
|---|---|---|
| `ExpressLRS_madh` working tree (now copied into the backup, branch `kft-update44`) | **Update 35** | A separate line: commit `1430c422` + uncommitted "Update 34/35" edits |
| `ExpressLRS_madh` HEAD `1430c422` | Update 33b | Base of the Update 36–41 zips |
| backup before the sync (`fd8d5abb`) | Update 31 | Older |

The workspace "Update 35" is **not** on the Update 36 → 42b line. Its RX differs from Update 37b and later:
- The MAVLink bridge runs on **PA9/PA10 (H3)**, with automatic start. It is **not on H2 pins 2/3**, so it does **not** fit your bench wiring (FC TELEM → H2).
- It has extra dual-radio options (`radio diversity|gemini`, `cw [1|2]`, `rssi [1|2]`).
- The TX has an extra USB-C console and a 10 kHz radio poll. Update 40 drives the radio by interrupts instead ("no 10 kHz poll").

Built from the backup (built, untested on hardware):

| Env | Size | Banner |
|---|---|---|
| `KFT_RX_2400_F405_via_DFU` | 89380 B | Update 35 |
| `KFT_T12_H743_TX_via_DFU` (this is the **T12 V2** TX) | 120988 B | Update 35 |
| `KFT_T12_2400_TX_via_DFU` (this is the **old F405 T12 V1** TX, not V2) | 100376 B | Update 35 |

These match the existing `KFT_UPDATE35_out` bins in size (RX within 4 bytes, TX exactly).

## 2. Source for Update 40 and 42b: **not present**

There is no Update 40 or 42/42b source anywhere on this machine. That covers both workspaces, `~`, Windows Downloads and OneDrive. The tarballs named in the handbook (`KFT_RX_source_update42b.tar.gz`, `KFT_TX_source_update41.tar.gz`) are not here either.

## 3. Update 41 can be rebuilt from your zips (verified by strings)

Recipe (done in a scratch folder only; nothing was changed in the backup):

- **RX tree:** `git archive 1430c422 src` (from `ExpressLRS_madh`), then copy `src_RX/` from the 36, 37b, 38 and 41 zips in that order. Build `KFT_RX_2400_F405_via_DFU`.
- **TX tree:** `git archive 1430c422 src`, then copy `src_TX/` from the 36, 39 and 41 zips, plus `src_RX/include/KftMavPack.h` from the 41 zip. Build `KFT_T12_H743_TX_via_DFU`.
- The RX and TX trees must stay **separate**: `kft_console.cpp` and `KftConsole.h` differ between them.

Result compared with your `RX_F405_update41.bin` / `TX_V2_update41.bin`:
- **Every KFT and ELRS text string is identical**: banner, console help, link meters, MAVLink bridge messages, pin texts.
- The only differences are Arduino-core error strings and toolchain paths. The previous builds used a different PlatformIO framework package (`build-assets` path).
- Size: RX 88500 vs 88796 B, TX 120140 vs 120076 B.
- So the binaries will not be byte-identical. The source is very likely the same as Update 41.

**Baseline approved (2026-12-09):** this rebuilt Update 41 is now the backup's `src/` (branch `kft-update44`, not committed). It is a single tree: each of the 12 files that differed between the TX and RX trees holds both versions, switched by `#if defined(TARGET_TX)`. Both builds from it gave text strings identical to the scratch rebuilds above. Known limit: `KFT_RX_H743_via_DFU` does not build on this baseline, because the RX console code uses F405-only reset registers. That is expected; the H743 RX gets its own work later.

## 4. What changed between 39, 40, 41 and 42b (from the bins)

| Step | Strings that changed |
|---|---|
| TX 39 → TX 40 | Adds the Mission Planner meter line `KFT 1:%u %luHz %luB/s prm%lu bad%lu` (Update 40 "link meter"). Nothing else. |
| TX 40 → TX 41 | The meter gains `att%lu`. Plus code-only changes marked "Update 41" in the source: power-up radio retry (up to 8×). |
| RX 38 → RX 40 | `mode %s: RC items…` and `LEGACY (Update 31 style)`. Built on **38, not 38b**: 38b's PA2 SBUS/MAVLink switching is absent in 40. |
| RX 40 → RX 41 | Adds `RX clk%u up%lus links%lu`. Plus code marked "Update 41": ATTITUDE request and lane (`KftMavSched.h`, `KftMavPack.h`, `kft_rx_cli.cpp:254`), radio retry (`rx_main.cpp:1697`). |
| RX 40 → RX 42b | **Only the banner and `RX U42 bridge` change.** The code is +940 bytes. 42b has **no** "RX clk" line, so 42b was built on **RX 40, not 41**. The auto-restart and patient crystal start added no text strings. |

The 41 source marks its additions, so the 40 → 41 differences are identifiable. That still isn't the 40 source: a "40" made by removing the marked 41 blocks would be a reconstruction, not the original.

## 5. In the source but in no bin
- The whole workspace "Update 35" line: RX bridge on PA9/PA10 with auto-start, dual-radio receive modes, the TX USB-C console, and the 10 kHz poll. None of the 36–42b bins contain it.
- The H743 RX target (`KFT_RX_H743.h`, envs `KFT_RX_H743_*`): never shipped as a bin.

## 6. Bin checksums
| File | md5 |
|---|---|
| RX_F405_update40.bin | 47d41d2962311b3bb468a03c79c0bfad |
| TX_V2_update40.bin | 7afdb6db05346b2fcfe9f9e3ee6d2a7a |
| RX_F405_update42b.bin | 9fd1438f351547266a5fd05327f25d92 |
"""

UPDATE49 = r"""
# KFT Update 49: one-antenna fix and RF fault finder (TX + RX)

**Status: built, untested on hardware.** Not cleared for flight. Test procedure: **KFT_Update49_Laptop_Test.pdf** (same folder).

| File | Flash to | md5 |
|---|---|---|
| `TX_V2_update49.bin` | T12 V2 TX: normal use, **100 mW** | `2cd398f763938bf7129f6b1007a0689c` |
| `TX_V2_update49_10mW.bin` | T12 V2 TX: ground range walk only, **10 mW** | `bcdb128d28d36a55dcd23af8aceffe54` |
| `RX_F405_update49.bin` | F405 RX (**flash this too**) | `59c91058be1979fb70b8710dc8f5ed72` |
| `KFT_source_update49.tar.gz` | full `src/` of 49 | `d63af46491a2efa42c047af1a86d8075` |

## What the 48r test showed (2026-12-10)
| Test | Result | What it should be |
|---|---|---|
| Power shown in `LNK` | `p50` in **both** bins | p100 / p10 |
| Bench 1–2 m, TX antenna on RF2 | `u-88…-91`, uplink q 70–85 | about -30 dBm, q100 |
| Ground walk, antenna on RF1, clear line of sight | **20–25 m** | several km at 50 mW |
| Crossed antennas, cars in between | 15 m | several hundred m or more |

Moving the antenna to RF1 helped about 10 times in distance (about 20 dB). But **20–25 m is still about 200 times too short: roughly 40–45 dB of signal is lost somewhere.** No firmware setting can win that back: the slowest air mode (50 Hz) gains only 10 dB (about 3 times the distance, so 60–75 m). **The remaining loss is in the hardware** (antenna, connector, cable, the E28 enable wires). Update 49 lets you find it with a 15-minute bench test, no field needed.

## What changed
**TX**
1. **Transmits on radio 1 (U2) only.** Before, the TX was in "Gemini" mode: every packet was sent from **both** radios on two different frequencies. Your F405 RX has one radio and only hears radio 1, and radio 2 has no antenna. Sending on a radio with no antenna wastes power and can damage its amplifier. Both TX radios still **receive** (the better one is used for telemetry). When you have two antennas and the H743 dual-radio RX, a later build turns Gemini back on.
2. **Fixed power that really applies**: checked every 0.5 s and put back if anything changed it. Normal bin 100 mW, 10 mW bin for the range walk. After the first boot the TX saves the setting once; the link can restart once for a few seconds. Normal.
3. `LNK` line now shows **both TX radios**: `LNK u-35 q100 s10 d-38/-75 q100 s10 p100`. `d-38/-75` = radio 1 hears -38 dBm, radio 2 hears -75 dBm. The radio with the antenna (radio 1) must be clearly stronger.

**RX**
4. Telemetry (downlink) power **fixed at 100 mW**. It was 10 mW (the stored default), so the drone answered 10 dB weaker than the TX talked. Now both sides are equal, so `u` and `d` can be compared directly.
5. Line `RX clk1 up…s links… start:pwr p100`: `p100` = RX power in mW (check it really says 100).

Air mode unchanged: 333 Hz Full. Everything else is Update 48.

## Your questions
**Does one antenna on a two-radio board hurt long range?** With Update 49: no, as long as the antenna is on **RF1 (U2)** on both TX and RX. The F405 RX has only one radio anyway. Two antennas (true diversity) later give about 3–6 dB of protection against fades and antenna angle, not a big change in range. With Update 48/48r (Gemini) it did hurt: half the power went to a connector with no antenna.

**Is an SF / spectrum change needed?** The air mode sets the LoRa spreading factor (SF): 333 Hz = SF5 (fast, short), 100 Hz Full and 50 Hz use higher SF (slower, about 7–10 dB more sensitive). That is the long-range step, **Update 50**, but only after the hardware loss is found. Today it would turn 20 m into about 60 m, not into kilometres.

**Like Skydroid / MK15?** Those links use the same ideas: frequency hopping, slower data rate for long range, higher power (up to 1 W), good and often directional antennas. Nothing hidden. The difference today is the 40 dB hardware loss, not the firmware.

## Most likely hardware causes (check these before anything else)
1. **SMA vs RP-SMA mismatch.** Look into the connector on the board and into the antenna. One side must have a **pin**, the other a **hole**. Pin + pin or hole + hole = the centre is not connected: 30–40 dB loss. This is the most common fault with exactly these symptoms.
2. **Wrong antenna band.** It must say **2.4 GHz** (2400–2500 MHz). A 433/868/915 MHz or 5.8 GHz antenna loses a lot at 2.4 GHz.
3. **IPEX (u.FL) pigtail** not clicked onto the E28 module, or the thin cable crushed or cut. Press it on until it clicks.
4. **Which E28 output is used.** The E28-2G4M27SX has an IPEX socket on the module. If the antenna goes to an SMA on the main board through a PCB trace instead, the module must be built for that output. Tell me which one your boards use.
5. **RX enable wires**: TX_EN (PB9 → U2 pin 9) and RX_EN (PB8 → U2 pin 8) were added by hand on the RX. Swapped or a dry joint: weak receive and/or weak transmit at the RX. The bench test shows this as `u` much weaker than `d` (or the other way round).

## Rollback
`TX_V2_update48.bin` + `RX_F405_update48.bin` (`KFT_UPDATE_48-good`).
"""

LAPTOP49 = r"""
# Update 49 - laptop test: flash and find the RF fault (bench, 15 min)

**Props OFF.** FC and RX powered from Laptop B / power bank, as always. All readings come from the Mission Planner **Messages** tab on Laptop A (through the TX). No field needed for this test.

## Part 1 - Flash (both sides)
1. TX: `TX_V2_update49.bin` (100 mW, **not** the 10 mW bin for this test). Hold BOOT0, TX USB-C, CubeProgrammer → USB → Connect → file → `0x08000000` → Download.
2. RX: `RX_F405_update49.bin`, same way as before on the RX.
3. Antennas: **TX on RF1 (U2)**, **RX on its only connector (U2)**. Both antennas vertical.
4. Power up as always: Laptop B: FC, then RX. Laptop A: TX, wait 25 s, Mission Planner → TX COM port, 57600 → Connect. The link may restart once in the first minute (the TX saves its new setting once). Normal.

**Check:** `LNK … p100` and `RX clk1 … start:pwr p100`. If either shows another number, stop and send me the Messages.

## Part 2 - The 3 m reading (the key test)
Put the TX and the drone **3 m apart**, nothing in between, antennas vertical and parallel. Wait 30 s, then copy **3 `LNK` lines** from Messages.

`LNK u-35 q100 s10 d-38/-75 q100 s10 p100`

| Value | Healthy at 3 m, 100 mW | What a bad value means |
|---|---|---|
| `u` (TX → RX, measured at RX) | **-20 to -45** | -60 or worse: 15–40 dB lost in the TX transmit path or RX receive path |
| `d` first number (RX → TX, TX radio 1) | **-20 to -45** | -60 or worse: lost in the RX transmit path or TX radio 1 receive path |
| `d` second number (TX radio 2, no antenna) | about 20–40 dB weaker than radio 1 | radio 2 **stronger** than radio 1: antenna on the wrong connector or RF1 path broken |
| `u` minus `d` | within about **±6 dB** | `u` much weaker than `d`: RX receive (RX_EN PB8 wire, RX LNA) or TX transmit (TX PA). `d` much weaker: the other way round |
| first `q` / second `q` | 100 / 100 | below 95 at 3 m = something wrong |

## Part 3 - Find where the loss is (only if Part 2 is bad)
Change **one thing at a time**, wait 30 s, copy 2 `LNK` lines after each step.
1. **Connector check (power off):** look into each antenna and each board connector. One side pin, other side hole? Note "pin/hole" for TX connector, TX antenna, RX connector, RX antenna.
2. **Antenna label:** both say 2.4 GHz? Note what is printed on them.
3. **Reseat the IPEX pigtails** on both E28 modules (press until click). Power on, reading.
4. **Swap the two antennas** (TX antenna onto RX and RX antenna onto TX). Reading. If the bad value moves with the antenna, the antenna (or its connector type) is the fault.
5. **Turn the drone 90°, 180°, 270°** (helper). Reading at each. Big change (more than 15 dB) = antenna blocked by the frame, battery or carbon.
6. **RX enable wires (only if `u` is much weaker than `d`, or `d` much weaker than `u`):** power off, check the two hand wires on the RX: PB9 → U2 pin 9 (TX_EN), PB8 → U2 pin 8 (RX_EN). Not swapped, solder joints shiny, no short to the neighbour pin. Photo of the joints helps me.

## Part 4 - Range walk again (only after Part 2 reads healthy)
Flash `TX_V2_update49_10mW.bin`, then the same walk as before (antennas facing, clear line of sight). Check `p10`. With healthy hardware expect **several hundred metres at 10 mW** on the ground. Stop at 300 m if it still works and note the `LNK` line there. Then flash `TX_V2_update49.bin` back.

## Results sheet (send me this + copied Messages)
| Item | Value |
|---|---|
| `p` on LNK / `p` on RX line | |
| 3 m: `u` / `d` radio 1 / `d` radio 2 | |
| 3 m: uplink q / downlink q | |
| Connector pin/hole: TX board, TX antenna, RX board, RX antenna | |
| Antenna label (band) | |
| After reseating IPEX: `u` / `d` | |
| After swapping antennas: `u` / `d` | |
| Drone turned 0 / 90 / 180 / 270°: `u` | |
| RX wires PB9/PB8 checked (OK / found fault) | |
| 10 mW walk: last distance with link, its LNK line | |
"""

if __name__ == "__main__":
    import os
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    build(TRACKER, os.path.join(root, "KFT_Update_Tracker.pdf"), wide=True, footer="KFT Update Tracker")
    build(UPDATE46, os.path.join(root, "KFT_UPDATE_46", "KFT_Update46_Notes.pdf"), footer="KFT Update 46 / 46b - notes")
    build(LAPTOP46B, os.path.join(root, "KFT_UPDATE_46", "KFT_Update46b_Laptop_Test.pdf"), footer="KFT Update 46b - laptop test procedure")
    build(UPDATE47, os.path.join(root, "KFT_UPDATE_47-notbad", "KFT_Update47_Notes.pdf"), footer="KFT Update 47 - notes")
    build(LAPTOP47, os.path.join(root, "KFT_UPDATE_47-notbad", "KFT_Update47_Laptop_Test.pdf"), footer="KFT Update 47 - laptop test procedure")
    build(UPDATE48, os.path.join(root, "KFT_UPDATE_48-good", "KFT_Update48_Notes.pdf"), footer="KFT Update 48 - notes")
    build(UPDATE48R, os.path.join(root, "KFT_UPDATE_48r-better", "KFT_Update48r_Notes.pdf"), footer="KFT Update 48r - notes")
    build(RANGE48R, os.path.join(root, "KFT_UPDATE_48r-better", "KFT_Update48r_Range_Check.pdf"), footer="KFT Update 48r - range check procedure")
    build(LAPTOP48, os.path.join(root, "KFT_UPDATE_48-good", "KFT_Update48_Laptop_Test.pdf"), footer="KFT Update 48 - laptop test procedure")
    build(UPDATE49, os.path.join(root, "KFT_UPDATE_49", "KFT_Update49_Notes.pdf"), footer="KFT Update 49 - notes")
    build(LAPTOP49, os.path.join(root, "KFT_UPDATE_49", "KFT_Update49_Laptop_Test.pdf"), footer="KFT Update 49 - laptop test procedure")
    build(RECONCILE, os.path.join(root, "KFT_update_reconcile.pdf"), footer="KFT source vs firmware reconcile (2026-12-09)")
    print("written")
