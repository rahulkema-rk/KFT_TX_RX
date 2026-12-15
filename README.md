# KFT T12 Transmitter & Receiver Firmware

Firmware for the **KFT T12 handheld drone transmitter** and the **KFT receiver**: a 2.4 GHz long-range
radio-control link with a built-in **MAVLink telemetry bridge**, so Mission Planner can talk to the drone
through the transmitter.

Based on **ExpressLRS 3.5.0** (open source, GPL-3.0), extended by KFT.

---

## Version

| Item | Value |
|---|---|
| Firmware | **KFT Update 49** (latest) |
| Status | Built, **not yet tested on hardware**, not cleared for flight |
| Last known good | **KFT Update 48** (`KFT_UPDATE_48-good/`) |
| Base | ExpressLRS 3.5.0 |
| Branch | `kft-h743-board` |
| Transmitter USB name | `KFT_T12_V2_ELRS` (V2), `KFT_T12_ELRS` (V1) |
| Device name | `KFT T12 V2 2.4GHz` (TX), `KFT 2400 RX` (F405 RX) |

### Ready-made binaries

| Folder | File | Flash to | md5 |
|---|---|---|---|
| `KFT_UPDATE_49/` | `TX_V2_update49.bin` | T12 V2 transmitter, normal use (100 mW) | `2cd398f763938bf7129f6b1007a0689c` |
| `KFT_UPDATE_49/` | `TX_V2_update49_10mW.bin` | T12 V2 transmitter, ground range test only (10 mW) | `bcdb128d28d36a55dcd23af8aceffe54` |
| `KFT_UPDATE_49/` | `RX_F405_update49.bin` | F405 receiver | `59c91058be1979fb70b8710dc8f5ed72` |
| `KFT_UPDATE_48-good/` | `TX_V2_update48.bin` | T12 V2 transmitter (rollback) | `1b2acedf108ad4ba6a5f4c3f17987245` |
| `KFT_UPDATE_48-good/` | `RX_F405_update48.bin` | F405 receiver (rollback) | `49b6684385e076502510e482ddda5b5c` |

Always flash the **TX and RX from the same update** together. Each update folder also has its notes,
a laptop test procedure (PDF) and the full source (`KFT_source_update<N>.tar.gz`).

---

## Transmitter specifications (KFT T12 V2)

| Item | Specification |
|---|---|
| Processor | STM32H743VGT6, Arm Cortex-M7, 400 MHz, 1 MB flash |
| Radio modules | 2 × Ebyte **E28-2G4M27SX** (Semtech SX1281 + power amplifier/LNA) |
| Frequency band | 2.4 GHz ISM (2400–2480 MHz), frequency hopping |
| Air mode | 333 Hz Full (LoRa SF5) |
| Output power | 10 / 25 / 50 / 100 mW selectable (nominal values, to be measured); Update 49: fixed 100 mW |
| Antenna | Use the **RF1 (U2)** connector. Update 49 transmits on radio 1 only; both radios receive |
| Sticks | 2 gimbals (4 analog axes) |
| Switches | 4 × three-position switches (E, F, G, H) |
| Buttons | 4 push buttons (A–D) with LEDs; bind/power button |
| Indicators | Link LED, bind LED, buzzer (2.7 kHz) |
| Battery | Power on/off, battery LEDs and battery sensing handled by an ATtiny1614 on the board |
| USB | USB-C (native USB, DFU flashing) and USB-B (CP2102N serial console) |
| Console | 115200 baud, 8N1 |
| Programming | ST-Link (SWD) or USB DFU |

Earlier model **KFT T12 V1**: STM32F405RGT6 (168 MHz) with one E28-2G4M27SX module.

## Receiver specifications

| Item | KFT RX (F405), in use now | KFT RX V2 (H743), next |
|---|---|---|
| Processor | STM32F405RGT6, 168 MHz | STM32H743VGT6, 400 MHz |
| Radio | 1 × E28-2G4M27SX | 2 × E28-2G4M27SX |
| Output to flight controller | CRSF (420000 baud) | SBUS (default, no external inverter needed) or CRSF |
| Telemetry to flight controller | MAVLink bridge on the TELEMETRY header | MAVLink bridge on the TELEMETRY header |
| Telemetry power | Fixed 100 mW (Update 49) | Fixed 100 mW |
| Binding | Binding phrase, 3 short power cycles, bind pad, or console `bind` | Same |
| Console | USART1, 115200 8N1 | USART1, 115200 8N1 |

## Channels

| Channel | Resolution | Use |
|---|---|---|
| CH1–CH4 | 10 bit | Sticks |
| CH5 | 1 bit | Arm switch |
| CH6–CH12 | 7 bit | Switches and buttons (any input can be mapped to any channel) |
| CH13–CH16 | — | Not sent |

Buttons: a short press sends a high value (about 1950 µs); a 3-second press returns the channel to centre (1500 µs).

---

## What KFT added to ExpressLRS

- **Stand-alone transmitter**: sticks, switches and buttons are read directly by the STM32 (no OpenTX/EdgeTX radio needed),
  with calibration, channel mapping, a median filter on the sticks and button behaviour settings.
- **MAVLink telemetry bridge**: Mission Planner connects to the drone **through the transmitter**. Parameter cache and
  gap filling on the TX, packed RC/parameter messages and a scheduler on the RX, so all ~1,059 ArduPilot parameters
  arrive over the small radio link.
- **SBUS output** on the receiver (H743), CRSF on the F405 receiver.
- **Receiver remote commands**: configure the receiver over the radio link.
- **Chat**: short text messages between the TX and RX consoles.
- **Console** for setup and testing: `help`, `bind`, `power`, `map`, `cal`, `btn`, `sticks`, `pins`, `led`, `beep`,
  `mav`, `sbus`, `chat`, `selftest` and more.
- **Link meter** in Mission Planner's Messages tab:
  `LNK u<uplink dBm> q<uplink quality> s<SNR> d<radio1>/<radio2 dBm> q<downlink quality> s<SNR> p<power mW>`.
- **ExpressLRS fix**: a data-loss bug in the telemetry sender/receiver that hit every uplink MAVLink packet (Update 48).

---

## Change history

| Update | Main change | Result |
|---|---|---|
| 25–31 | F405 TX + RX: storage, SBUS set on first boot, telemetry 1:2, RX console | Link and SBUS working; Mission Planner slow |
| 32 | Compact RC/parameter messages | — |
| 33 / 33a | Port to V2 boards (H743 TX + H743 RX), dual radio; DIO1 pin fix (PB5) | First link with the H743 TX |
| 35 | SBUS also on PB10 | Working, RC in Mission Planner via FC |
| 36 | Median filter on sticks | Working, best RC feel |
| 37–39 | Button stretch, compact parameters, MAVFTP blocked, TX telemetry 1:2 | Mixed / not reported |
| 40–42b | Link meter lines, faster attitude, radio retry, RX auto-restart | Mission Planner via TX unreliable |
| 44–46b | RX self-restart, TX parameter cache, buffer-overrun fix | Connects, parameters slow (up to ~32 min) |
| 47 | Air mode 333 Hz + 12-channel mode, parameter prefetch | All 1,059 parameters in 5–9 min |
| **48** | ExpressLRS telemetry data-loss fix, gap filling, stream re-sync | **Good**: Mission Planner connects with all parameters in 3 min, reconnects in 1 min; HUD and RC only milliseconds behind |
| 48r | Range-test build, `LNK` link meter, fixed power | Range only 20–25 m (hardware loss suspected) |
| **49** | TX transmits on radio 1 only, power fixed at 100 mW (enforced), RX telemetry 100 mW, both TX radios shown in `LNK` | Built, untested |

Full details: `KFT_Update_Tracker.pdf`, `KFT_update_reconcile.pdf`, and the developer guide in `KFT_Developer_Guide/`.

---

## Known issues

- **Short range (20–25 m)** in the Update 48r ground test; several km is expected at 50 mW. About 40–45 dB of
  signal is missing, which points to **hardware**. Check first:
  1. SMA vs RP-SMA mismatch between antenna and connector
  2. Antenna must be for **2.4 GHz** (2400–2500 MHz)
  3. IPEX (u.FL) cable clicked onto the E28 module and not damaged
  4. Which E28 output (module IPEX or board SMA) is used
  5. Hand-added TX_EN (PB9) and RX_EN (PB8) wires on the receiver
- Output power values are nominal: **measure before flying**.
- Long-range air modes (100 Hz / 50 Hz, higher LoRa SF) are planned for Update 50, after the hardware loss is fixed.

---

## Build

Requires [PlatformIO](https://platformio.org/).

```bash
cd src
pio run -e KFT_T12_H743_TX_via_STLINK       # T12 V2 transmitter
pio run -e KFT_RX_2400_F405_via_DFU         # F405 receiver
pio run -e KFT_RX_H743_via_STLINK           # H743 receiver V2
```

| Build environment | Use |
|---|---|
| `KFT_T12_H743_TX_via_STLINK` / `_via_DFU` | T12 V2 transmitter |
| `KFT_T12_H743_TX_RANGE10MW_via_DFU` | T12 V2, fixed 10 mW for range tests |
| `KFT_T12_H743_TX_SINGLE_RADIO_via_STLINK` | T12 V2 with only RF module 1 fitted |
| `KFT_T12_2400_TX_via_STLINK` / `_via_DFU` | T12 V1 (F405) transmitter |
| `KFT_RX_2400_F405_via_STLINK` / `_via_DFU` | F405 receiver |
| `KFT_RX_H743_via_STLINK` / `_via_DFU` | H743 receiver V2 |
| `KFT_RX_H743_SINGLE_RADIO_via_STLINK` | H743 receiver with only RF module 1 fitted |
| `*_DEBUG` | Debug log and stick dump on USART1 |

Build settings: `src/targets/kft_t12.ini`, `src/targets/kft_rx.ini`. Pin maps: `src/include/target/KFT_*.h`.
Binding phrase and options: `src/user_defines.txt`.

## Flash

- **ST-Link (SWD)**: `pio run -e <env>_via_STLINK -t upload`
- **USB DFU**: hold the BOOT switch while plugging in USB-C, then `pio run -e <env>_via_DFU -t upload`,
  or flash a `.bin` from the update folders with STM32CubeProgrammer at address `0x08000000`.
- No ExpressLRS bootloader is needed; the STM32's built-in ROM bootloader is used.

## Using it

1. Flash the TX and RX from the **same update**.
2. Fit the antenna on **RF1 (U2)** on both TX and RX.
3. Power both. They bind automatically with the built-in binding phrase (or press the bind button 3 times quickly).
4. Connect the receiver's TELEMETRY header to the flight controller (SBUS/CRSF for RC, UART for MAVLink).
5. Connect Mission Planner to the transmitter's USB port to see the drone's telemetry and parameters.

---

## Supporting websites

| Topic | Link |
|---|---|
| ExpressLRS documentation | https://www.expresslrs.org/ |
| ExpressLRS source code | https://github.com/ExpressLRS/ExpressLRS |
| ExpressLRS Configurator | https://github.com/ExpressLRS/ExpressLRS-Configurator |
| PlatformIO (build tool) | https://docs.platformio.org/ |
| Semtech SX1281 radio chip | https://www.semtech.com/products/wireless-rf/lora-connect/sx1281 |
| Ebyte (E28-2G4M27SX radio module) | https://www.cdebyte.com/ |
| STM32H743VG processor | https://www.st.com/en/microcontrollers-microprocessors/stm32h743vg.html |
| STM32CubeProgrammer (flashing) | https://www.st.com/en/development-tools/stm32cubeprog.html |
| Mission Planner | https://ardupilot.org/planner/ |
| MAVLink protocol | https://mavlink.io/ |

## License

This firmware is based on [ExpressLRS](https://github.com/ExpressLRS/ExpressLRS) and is licensed under
**GPL-3.0** (see `LICENSE`). KFT changes are released under the same license.
