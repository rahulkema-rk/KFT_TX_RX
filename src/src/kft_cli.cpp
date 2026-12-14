// KFT Update 41 baseline: the TX and RX builds of Update 41 used different versions of this file
// (two separate source trees). Both are kept here unchanged: TARGET_TX = transmitter version, else receiver version.
#if defined(TARGET_TX)
#include "KftCli.h"
#include "KftConsole.h"

#if defined(TARGET_TX) && defined(TARGET_ANALOG_HANDSET)

#include <Arduino.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "common.h"
#include "config.h"
#include "POWERMGNT.h"
#include "crsf_protocol.h"
#include "logging.h"
#include "KftChat.h"
#include "KftMavPack.h"
#include "KftMavFtp.h"
#include "CRSF.h"

extern "C" volatile uint8_t kft_clock_status;
extern "C" volatile uint32_t kft_hse_measured_hz;

#if defined(USBCON) && defined(USBD_USE_CDC)
#define KFT_HAS_USB_CLI 1
#endif

static bool streamOn = false;
static bool streamRaw = false;
static char line[48];
static uint8_t linePos = 0;

#if defined(KFT_HAS_USB_CLI)

// The core's CDC transmit queue is only 128 bytes, so anything longer than ~127 bytes (e.g. `help`)
// can never be written in one go.  Output is therefore collected in a ring buffer and drained
// from kftCliPoll() as the USB queue empties.  Nothing here ever blocks.
static char txRing[8192];          // Update 46: 8 KB (was 2 KB) for the cached parameter replay
static uint16_t txHead = 0, txTail = 0;      // head = next write, tail = next read

static inline uint16_t ringUsed() { return (uint16_t)((txHead + sizeof(txRing) - txTail) % sizeof(txRing)); }

static void ringPush(const char *p, int n)
{
    if (n >= (int)(sizeof(txRing) - ringUsed())) return;      // no room: drop the whole message
    for (int i = 0; i < n; i++) { txRing[txHead] = p[i]; txHead = (txHead + 1) % sizeof(txRing); }
}

static void ringFlush()
{
    while (txTail != txHead)
    {
        int avail = SerialUSB.availableForWrite();
        if (avail <= 0) break;
        uint16_t chunk = (txHead > txTail) ? (txHead - txTail) : (sizeof(txRing) - txTail);
        if (chunk > (uint16_t)avail) chunk = (uint16_t)avail;
        size_t w = SerialUSB.write((const uint8_t *)&txRing[txTail], chunk);
        if (w == 0) break;                                    // host not taking data right now
        txTail = (txTail + w) % sizeof(txRing);
    }
}

// ---- MAVLink bridge (Mission Planner on this USB-C COM port <-> radio <-> receiver <-> flight controller) ----
// While MAVLink is flowing the USB port carries ONLY MAVLink: no console text is written to it and the bytes the PC
// sends are forwarded to the radio instead of being parsed as console commands.
static uint32_t mavUsbUntil = 0;
static uint8_t  upRing[2048];
static uint16_t upHead = 0, upTail = 0;
static uint32_t mavUpBytes = 0, mavUpFrames = 0, mavUpDropped = 0, mavUpDup = 0, mavDownBytes = 0, mavLastDown = 0;
static uint8_t  asmBuf[300];
static uint16_t asmLen = 0, asmNeed = 0;
static bool     hbQueued = false;
struct ReqSeen { uint32_t h; uint32_t ms; };
static ReqSeen  reqSeen[8];


// ---- what the flight controller sends (decoded on the way to the PC, only for the `mav` status command) ----
struct IdStat { uint32_t id; uint32_t n; uint32_t firstMs; uint32_t lastMs; };
static IdStat   idSt[12];
static uint32_t mavT0 = 0;                       // first MAVLink data of this session
static uint16_t rcVal[16]; static uint32_t rcLastMs = 0, rcFrames = 0;
static uint16_t prmCount = 0; static uint32_t prmN = 0;

// ---- Update 46: parameter cache --------------------------------------------------------------------------------------
// Every PARAM_VALUE that comes down the radio is kept here (index -> 25-byte payload).  Mission Planner's own repeats of
// parameter requests are then answered from this table at USB speed and never go up the radio.  In Update 45 those repeats
// (hundreds of PARAM_REQUEST_READ) filled the uplink, halved the downlink and made the receiver queue the same parameters
// again and again (32 minutes for one download).
//   - PARAM_REQUEST_READ for a cached parameter: answered here.
//   - PARAM_REQUEST_READ / PARAM_REQUEST_LIST while the list is still arriving: dropped (the receiver delivers every
//     parameter in order anyway).
//   - PARAM_REQUEST_LIST when the whole list is cached: the list is replayed from here (a reconnect takes seconds).
//   - PARAM_SET still goes to the flight controller; its PARAM_VALUE answer updates the cache.
// The cache is cleared when the radio link drops or the parameter count changes.
enum { PC_MAX = 2048 };
static uint8_t  pcVal[PC_MAX][25];
static uint8_t  pcHave[PC_MAX / 8];
static uint16_t pcCount = 0, pcN = 0;               // count announced by the flight controller, parameters cached
static uint32_t pcLastMs = 0;                       // last PARAM_VALUE from the radio
static uint16_t pcReplay = 0xFFFF;                  // next index of a whole-list replay, 0xFFFF = none
static uint16_t pcOne[32];                          // single answers waiting
static uint8_t  pcOneHead = 0, pcOneTail = 0;
static uint32_t pcServed = 0, pcReqDrop = 0, pcLists = 0;
// Update 48: gap filling.  The receiver sends the list in order, so a parameter more than 32 below the newest one that arrived
// was lost on the way.  The transmitter asks the receiver for exactly those (MSG_KFT_PRM_NEED, 64 per 24-byte frame) instead of
// waiting for Mission Planner's own repeats (Update 47: the last 25-45 % took 3-6 minutes at about one parameter per 4 s).
static uint16_t pcHigh = 0;                         // highest index cached
static uint32_t gfBlkMs[PC_MAX / 64];               // when each block of 64 was last asked for
static uint32_t gfMs = 0, gfFrames = 0, gfParams = 0;
static uint8_t  gfSeq = 0;

static inline bool pcHas(uint16_t i) { return i < PC_MAX && ((pcHave[i >> 3] >> (i & 7)) & 1); }
static inline bool pcComplete() { return pcCount && pcN >= pcCount; }
static inline bool pcArriving() { return pcCount && !pcComplete() && millis() - pcLastMs < 4000; }
static void pcClear()
{
    memset(pcHave, 0, sizeof(pcHave));
    pcCount = 0; pcN = 0; pcReplay = 0xFFFF; pcOneHead = pcOneTail = 0;
    pcHigh = 0; memset(gfBlkMs, 0, sizeof(gfBlkMs));
}
static int pcFind(const uint8_t *name)              // 16 bytes, zero padded
{
    for (uint16_t i = 0; i < pcCount && i < PC_MAX; i++)
        if (pcHas(i) && memcmp(pcVal[i] + 8, name, 16) == 0) return i;
    return -1;
}
static void pcStore(const uint8_t *pl)
{
    uint16_t cnt = (uint16_t)(pl[4] | (pl[5] << 8)), idx = (uint16_t)(pl[6] | (pl[7] << 8));
    if (cnt == 0 || cnt > PC_MAX) return;
    if (cnt != pcCount) { pcClear(); pcCount = cnt; }
    if (idx == 0xFFFF) { int f = pcFind(pl + 8); if (f < 0) return; idx = (uint16_t)f; }     // answer to PARAM_SET: index -1
    if (idx >= cnt) return;
    memcpy(pcVal[idx], pl, 25);
    pcVal[idx][6] = (uint8_t)(idx & 0xFF); pcVal[idx][7] = (uint8_t)(idx >> 8);
    if (!pcHas(idx)) { pcHave[idx >> 3] |= (uint8_t)(1u << (idx & 7)); pcN++; }
    if (idx > pcHigh) pcHigh = idx;
    pcLastMs = millis();
}
static bool pcQueueOne(uint16_t idx)
{
    uint8_t nh = (uint8_t)((pcOneHead + 1) & 31);
    if (nh == pcOneTail) return false;
    pcOne[pcOneHead] = idx; pcOneHead = nh;
    return true;
}
// true = the request was handled here and must not go up the radio
static bool pcIntercept(const uint8_t *f, uint16_t n, uint32_t id);

static const char *idName(uint32_t id)
{
    switch (id) { case 0: return "HEARTBEAT"; case 1: return "SYS_STATUS"; case 22: return "PARAM_VALUE"; case 24: return "GPS_RAW_INT"; case 30: return "ATTITUDE";
                  case 33: return "GLOBAL_POSITION"; case 35: return "RC_CHANNELS_RAW"; case 36: return "SERVO_OUTPUT"; case 65: return "RC_CHANNELS";
                  case 74: return "VFR_HUD"; case 77: return "COMMAND_ACK"; case 253: return "STATUSTEXT"; default: return nullptr; }
}
static void dnFrame(const uint8_t *f, uint16_t n)
{
    uint32_t id = (f[0] == 0xFD) ? (uint32_t)(f[7] | (f[8] << 8) | (f[9] << 16)) : (uint32_t)f[5];
    uint32_t now = millis();
    if (!mavT0 || now - mavLastDown > 30000) { mavT0 = now; memset(idSt, 0, sizeof(idSt)); rcFrames = 0; rcLastMs = 0; prmN = 0; prmCount = 0; memset(rcVal, 0, sizeof(rcVal)); }
    IdStat *st = nullptr;
    for (auto &e : idSt) { if (e.n && e.id == id) { st = &e; break; } }
    if (!st) for (auto &e : idSt) { if (!e.n) { st = &e; e.id = id; e.firstMs = now; break; } }
    if (st) { st->n++; st->lastMs = now; }
    const uint8_t *p = (f[0] == 0xFD) ? f + 10 : f + 6;
    uint8_t plen = f[1];
    if (id == 65)
    {
        for (int i = 0; i < 16; i++) { int o = 4 + 2 * i; rcVal[i] = (o + 1 < plen) ? (uint16_t)(p[o] | (p[o + 1] << 8)) : 0; }
        rcLastMs = now; rcFrames++;
    }
    else if (id == 22 && plen >= 8)
    {
        prmCount = (uint16_t)(p[4] | (p[5] << 8)); prmN++;
        uint8_t pl[25];
        memset(pl, 0, sizeof(pl));
        memcpy(pl, p, plen > 25 ? 25 : plen);          // MAVLink 2 cuts trailing zero bytes: pad them back
        pcStore(pl);
    }
}
static kftpk::Splitter dnSplit;                    // cuts the radio stream into whole MAVLink frames and Update 32 compact items
static kftpk::Dec      dnDec;                      // turns compact items back into normal MAVLink frames
static uint32_t dnRawBad = 0, dnReplays = 0;       // Update 48: raw frames refused, re-synchronisations
// Update 48: a raw frame from the radio is passed on only if it looks real: MAVLink 2 flags possible, MAVLink 1 from the flight
// controller's system id, and the checksum right for the common messages.  Before, a false start byte (after damaged data) took
// up to 280 following bytes as one "frame": every parameter in them was lost and Mission Planner got garbage.
static bool dnRawOk(const uint8_t *f, uint16_t n)
{
    if (!dnDec.ctxOk) return true;
    bool v2 = f[0] == 0xFD;
    if (v2)
    {
        if ((f[2] & 0xFE) || f[3]) return false;
        if (f[2] & 1) return true;                  // signed: cannot be checked here
    }
    else if (f[3] != dnDec.sys) return false;
    uint32_t id = v2 ? (uint32_t)(f[7] | (f[8] << 8) | (f[9] << 16)) : (uint32_t)f[5];
    uint8_t ex = kftpk::crcExtraOf(id);
    return !ex || kftpk::frameCrcOk(f, n, ex);
}
static void dnByte(uint8_t b0)
{
    static uint8_t rq[320];                        // bytes to feed: the new byte, or the bytes after a false start
    uint16_t rn = 1, ri = 0;
    rq[0] = b0;
    while (ri < rn)
    {
        int r = dnSplit.feed(rq[ri++]);
        if (!r) continue;
        bool bad = (r == 3);
        if (r == 1)
        {
            if (dnRawOk(dnSplit.buf, dnSplit.len)) { dnFrame(dnSplit.buf, dnSplit.len); ringPush((const char *)dnSplit.buf, dnSplit.len); }
            else { dnRawBad++; bad = true; }
        }
        else if (r == 2)
        {
            uint8_t out[64];
            int m = dnDec.item(dnSplit.buf, dnSplit.len, out, millis());
            if (m > 0) { dnFrame(out, (uint16_t)m); ringPush((const char *)out, m); }
            else if (m < 0) bad = true;
        }
        // Update 48: the start byte was not a real start (bytes lost or doubled before it): everything after it is fed again,
        // so the next real frame / item is found at once instead of being swallowed (Update 47: about 3 parameters per error)
        if (bad && dnSplit.len > 1)
        {
            uint16_t L = (uint16_t)(dnSplit.len - 1), rest = (uint16_t)(rn - ri);
            if (L + rest <= sizeof(rq))
            {
                memmove(rq + L, rq + ri, rest);
                memcpy(rq, dnSplit.buf + 1, L);
                rn = (uint16_t)(L + rest); ri = 0; dnReplays++;
            }
        }
        dnSplit.done();
    }
}

bool kftMavUsbActive() { return (int32_t)(mavUsbUntil - millis()) > 0; }

static inline uint16_t upUsed() { return (uint16_t)((upHead + sizeof(upRing) - upTail) % sizeof(upRing)); }

int kftMavUplinkTake(uint8_t *dst, int maxBytes)
{
    int n = 0;
    while (n < maxBytes && upTail != upHead) { dst[n++] = upRing[upTail]; upTail = (uint16_t)((upTail + 1) % sizeof(upRing)); }
    if (upTail == upHead) hbQueued = false;
    return n;
}
void kftMavUplinkClear() { upTail = upHead; hbQueued = false; asmLen = 0; }
int kftMavUplinkPending() { return (int)upUsed(); }

// A complete MAVLink frame from the PC.  Whole frames only: when the queue is full the frame is dropped as a unit.
// Mission Planner repeats a request until it gets an answer, so identical requests that are already waiting are not queued twice.
static void mavUpFrame(const uint8_t *f, uint16_t n)
{
    uint32_t id = (f[0] == 0xFD) ? (uint32_t)(f[7] | (f[8] << 8) | (f[9] << 16)) : (uint32_t)f[5];
    uint32_t now = millis();
    if ((id == 20 || id == 21) && pcIntercept(f, n, id)) return;          // Update 46: parameter cache
    if (id == 110 && dnDec.ctxOk)                  // Update 46: MAVFTP is refused here (the receiver did it before: one radio round trip)
    {
        uint8_t fr[40];
        uint16_t m = kftftp::buildNak(f, n, dnDec.sys, dnDec.comp, dnDec.seq++, fr);
        if (m) { ringPush((const char *)fr, m); return; }
    }
    if (id == 0)                                   // GCS heartbeat: one waiting at a time is enough
    {
        if (hbQueued) { mavUpDup++; return; }
    }
    else if (id == 20 || id == 21 || id == 66)     // param request read / list, data stream request: drop exact repeats for 3 s
    {
        uint32_t h = 2166136261u;
        for (uint16_t i = 0; i < n; i++) { if (i == 4) continue; h = (h ^ f[i]) * 16777619u; }   // ignore the sequence byte
        int free = -1;
        for (int i = 0; i < 8; i++)
        {
            if (reqSeen[i].ms && reqSeen[i].h == h && now - reqSeen[i].ms < 3000) { mavUpDup++; return; }
            if (free < 0 && (!reqSeen[i].ms || now - reqSeen[i].ms >= 3000)) free = i;
        }
        if (free < 0) free = (int)(now & 7);
        reqSeen[free].h = h; reqSeen[free].ms = now;
    }
    if ((int)n >= (int)(sizeof(upRing) - upUsed())) { mavUpDropped++; return; }
    for (uint16_t i = 0; i < n; i++) { upRing[upHead] = f[i]; upHead = (uint16_t)((upHead + 1) % sizeof(upRing)); }
    mavUpBytes += n; mavUpFrames++;
    if (id == 0) hbQueued = true;
}

static void mavUsbByte(uint8_t b)
{
    if (asmLen == 0)
    {
        if (b == 0xFD || b == 0xFE) { asmBuf[0] = b; asmLen = 1; asmNeed = 0; }
        return;
    }
    asmBuf[asmLen++] = b;
    if (asmLen == 2) asmNeed = (asmBuf[0] == 0xFD) ? (uint16_t)(12 + asmBuf[1]) : (uint16_t)(8 + asmBuf[1]);
    else if (asmLen == 3 && asmBuf[0] == 0xFD && (asmBuf[2] & 1)) asmNeed += 13;
    if (asmNeed && asmLen >= asmNeed) { mavUpFrame(asmBuf, asmLen); asmLen = 0; }
    else if (asmLen >= sizeof(asmBuf)) asmLen = 0;
}

static bool pcIntercept(const uint8_t *f, uint16_t n, uint32_t id)
{
    if (!dnDec.ctxOk) return false;                 // flight controller ids not known yet: cannot answer
    bool v2 = (f[0] == 0xFD);
    uint8_t pl[20];
    memset(pl, 0, sizeof(pl));
    uint8_t plen = f[1];
    memcpy(pl, f + (v2 ? 10 : 6), plen > 20 ? 20 : plen);
    if (id == 21)                                   // PARAM_REQUEST_LIST
    {
        pcLists++;
        if (pcN) pcReplay = 0;                      // Update 47: everything cached so far goes to Mission Planner at once
        if (pcComplete()) return true;              // whole list from the cache
        if (pcArriving()) { pcReqDrop++; return true; }                        // the receiver is already delivering the rest
        // Update 48: part of the list is cached: the gap filling (pcGapFill) fetches exactly what is missing.  Update 47 sent the
        // request on, and the receiver started the whole list again from parameter 0 (run 1: 2.5 minutes for the second pass).
        if (pcN && pcCount) { pcReqDrop++; memset(gfBlkMs, 0, sizeof(gfBlkMs)); return true; }
        return false;                               // nothing cached: the receiver starts (or continues) its download
    }
    // PARAM_REQUEST_READ: param_index (int16), target_system, target_component, param_id[16]
    int16_t idx = (int16_t)(pl[0] | (pl[1] << 8));
    int found = -1;
    if (idx >= 0) { if (pcHas((uint16_t)idx)) found = idx; }
    else
    {
        uint8_t nm[16];
        memcpy(nm, pl + 4, 16);
        found = pcFind(nm);
    }
    if (found >= 0) { if (pcQueueOne((uint16_t)found)) pcServed++; return true; }
    if (idx >= 0 && pcArriving() && idx < (int16_t)pcCount) { pcReqDrop++; return true; }   // coming anyway, in order
    return false;
}

// cached answers -> USB, only while the USB ring has room (live frames from the radio always keep 4 KB)
static void pcPump()
{
    if (!dnDec.ctxOk) return;
    while (ringUsed() < sizeof(txRing) / 2)
    {
        int idx;
        if (pcOneHead != pcOneTail) { idx = pcOne[pcOneTail]; pcOneTail = (uint8_t)((pcOneTail + 1) & 31); }
        else if (pcReplay != 0xFFFF)
        {
            while (pcReplay < pcCount && !pcHas(pcReplay)) pcReplay++;
            if (pcReplay >= pcCount) { pcReplay = 0xFFFF; break; }
            idx = pcReplay++;
        }
        else break;
        if (!pcHas((uint16_t)idx)) continue;
        uint8_t fr[48];
        uint16_t m = kftpk::buildFrame(fr, dnDec.v1, dnDec.seq++, dnDec.sys, dnDec.comp, 22, pcVal[idx], 25, kftpk::CRC_EXTRA_PARAM);
        ringPush((const char *)fr, m);
    }
}

// Update 48: ask the receiver for the parameters the cache is missing (see gfBlkMs above).  Every 250 ms at most two frames of 64,
// each block again after 3 s if its parameters still did not arrive.  Stalled (nothing new for 1.5 s): the whole list is checked.
static void pcGapFill()
{
    if (!dnDec.ctxOk || !pcCount || pcComplete()) return;
    uint32_t now = millis();
    if (now - gfMs < 250) return;
    gfMs = now;
    if (upUsed() > sizeof(upRing) / 2) return;      // Mission Planner is sending a lot: wait
    bool stalled = now - pcLastMs > 1500;
    uint16_t limit = stalled ? pcCount : (pcHigh > 32 ? (uint16_t)(pcHigh - 32) : 0);
    if (limit > pcCount) limit = pcCount;
    int frames = 0;
    for (uint16_t blk = 0; (uint32_t)blk * 64 < limit && blk < PC_MAX / 64 && frames < 2; blk++)
    {
        if (gfBlkMs[blk] && now - gfBlkMs[blk] < 3000) continue;
        uint8_t pl[10];
        memset(pl, 0, sizeof(pl));
        uint16_t first = (uint16_t)(blk * 64);
        int miss = 0;
        for (int i = 0; i < 64; i++)
        {
            uint16_t idx = (uint16_t)(first + i);
            if (idx >= limit) break;
            if (!pcHas(idx)) { pl[2 + (i >> 3)] |= (uint8_t)(1u << (i & 7)); miss++; }
        }
        if (!miss) continue;
        pl[0] = (uint8_t)(first & 0xFF); pl[1] = (uint8_t)(first >> 8);
        uint8_t fr[32];
        uint16_t m = kftpk::buildFrame(fr, false, gfSeq++, 255, 190, kftpk::MSG_KFT_PRM_NEED, pl, 10, kftpk::CRC_EXTRA_NEED);
        if ((int)m >= (int)(sizeof(upRing) - upUsed())) return;
        for (uint16_t i = 0; i < m; i++) { upRing[upHead] = fr[i]; upHead = (uint16_t)((upHead + 1) % sizeof(upRing)); }
        gfBlkMs[blk] = now ? now : 1;
        gfFrames++; gfParams += (uint32_t)miss; frames++;
    }
}

void kftCliPrint(const char *fmt, ...)
{
    bool usb = SerialUSB.dtr() && !kftMavUsbActive();
    bool uart = kftUartActive();
    if (!usb && !uart) return;                                 // nobody listening
    static char buf[1024];                                     // static: keep the stack small
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    if (n <= 0) return;
    if (n > (int)sizeof(buf) - 1) n = sizeof(buf) - 1;
    if (usb) ringPush(buf, n);
    if (uart) kftUartQueue(buf, n);
}

void kftMavDownlink(const uint8_t *p, int n)
{
    mavUsbUntil = millis() + 5000;          // MAVLink is arriving from the radio: the USB port is a MAVLink port now
    if (!mavLastDown || millis() - mavLastDown > 30000) { dnSplit.reset(); dnDec.reset(); pcClear(); }    // new session
    for (int i = 0; i < n; i++) dnByte(p[i]);   // whole frames go to the USB ring (same drain path as the console, flushed from kftCliPoll()), statistics included
    mavLastDown = millis();
    mavDownBytes += n;
}

static void mavStatus()
{
    kftCliPrint("KFT firmware: Update 49\r\n");
    kftCliPrint("  parameter cache: %u of %u, answered here %lu, repeats not sent up %lu, list requests %lu\r\n", (unsigned)pcN, (unsigned)pcCount, (unsigned long)pcServed, (unsigned long)pcReqDrop, (unsigned long)pcLists);
    kftCliPrint("  Update 48: gap requests %lu (%lu parameters), raw frames refused %lu, re-syncs %lu\r\n", (unsigned long)gfFrames, (unsigned long)gfParams, (unsigned long)dnRawBad, (unsigned long)dnReplays);
    kftCliPrint("MAVLink bridge (USB-C COM port <-> radio):\r\n");
    kftCliPrint("  USB port is in %s mode%s\r\n", kftMavUsbActive() ? "MAVLINK" : "console", kftMavUsbActive() ? " (console text is not sent to USB now)" : " (switches to MAVLink by itself when Mission Planner sends a MAVLink packet or MAVLink arrives from the receiver)");
    kftCliPrint("  PC to radio: %lu frames (%lu bytes), repeats skipped %lu, dropped (queue full) %lu;  radio to PC: %lu bytes, last data from the receiver %s\r\n",
                (unsigned long)mavUpFrames, (unsigned long)mavUpBytes, (unsigned long)mavUpDup, (unsigned long)mavUpDropped, (unsigned long)mavDownBytes,
                mavLastDown ? "seen" : "never");
    if (mavLastDown) kftCliPrint("  last radio->PC data %lu s ago\r\n", (unsigned long)((millis() - mavLastDown) / 1000));
    kftCliPrint("  link %s. For more bandwidth type  tlm 8  (telemetry 1:2).  To see what the receiver sees: type  mav rx\r\n", connectionState == connected ? "CONNECTED" : "not connected");
    kftCliPrint("  compact items: context %lu, RC %lu, parameters %lu, damaged %lu, skipped %lu;  radio bytes in %lu, rebuilt MAVLink bytes out %lu\r\n",
                (unsigned long)dnDec.nCtx, (unsigned long)dnDec.nRc, (unsigned long)dnDec.nPrm, (unsigned long)dnDec.nErr, (unsigned long)dnDec.nSkip, (unsigned long)dnDec.bytesIn, (unsigned long)dnDec.bytesOut);
    if (!mavT0) { kftCliPrint("  nothing from the flight controller yet.\r\n"); return; }
    uint32_t now = millis();
    kftCliPrint("  what the flight controller sent (seconds since the first MAVLink data, %lu s ago):\r\n", (unsigned long)((now - mavT0) / 1000));
    for (auto &e : idSt)
    {
        if (!e.n) continue;
        const char *nm = idName(e.id);
        if (nm) kftCliPrint("    %-16s x%-6lu first at %lu.%lu s, last %lu s ago\r\n", nm, (unsigned long)e.n, (unsigned long)((e.firstMs - mavT0) / 1000), (unsigned long)(((e.firstMs - mavT0) / 100) % 10), (unsigned long)((now - e.lastMs) / 1000));
        else    kftCliPrint("    msg id %-11lu x%-6lu first at %lu.%lu s, last %lu s ago\r\n", (unsigned long)e.id, (unsigned long)e.n, (unsigned long)((e.firstMs - mavT0) / 1000), (unsigned long)(((e.firstMs - mavT0) / 100) % 10), (unsigned long)((now - e.lastMs) / 1000));
    }
    if (prmCount) kftCliPrint("  parameters: %lu received of %u%s\r\n", (unsigned long)prmN, (unsigned)prmCount, prmN >= prmCount ? "  (complete)" : "  (still coming)");
    if (rcFrames)
    {
        bool zero = true; for (int i = 0; i < 8; i++) if (rcVal[i]) zero = false;
        kftCliPrint("  RC input the flight controller sees (RC_CHANNELS, %lu s ago):", (unsigned long)((now - rcLastMs) / 1000));
        for (int i = 0; i < 8; i++) kftCliPrint(" %u", (unsigned)rcVal[i]);
        kftCliPrint("\r\n");
        if (zero) kftCliPrint("  >> all 0: the flight controller itself receives NO SBUS. Check: receiver SBUS pin (H2 pin 1 = PB10 on the RX V2 board, PA2 on the F405 receiver) -> flight controller RC IN wire, common GND, RC_PROTOCOLS includes SBUS, and on the receiver  sbus selftest\r\n");
        else kftCliPrint("  >> non-zero: SBUS is reaching the flight controller and the values arrive here. Radio Calibration must move.\r\n");
    }
    else kftCliPrint("  no RC_CHANNELS received yet (the receiver asks the flight controller for it automatically; allow 10 s after the link connects)\r\n");
}

void kftCliBegin()
{
    SerialUSB.begin();
    SerialUSB.dtr(false);   // do not require DTR: some terminals (and Windows tools) never raise it
    kftUartBegin("TX");     // UART console (PA9/PA10); no-op in the DEBUG env
}

bool kftCliStreamEnabled() { return streamOn; }
bool kftCliStreamRaw() { return streamRaw; }

static const char *stateName()
{
    switch (connectionState)
    {
    case connected: return "CONNECTED";
    case tentative: return "tentative";
    case awaitingModelId: return "awaitingModelId";
    case disconnected: return "NO-LINK (transmitting, waiting for RX)";
    case noCrossfire: return "starting";
    case radioFailed: return "RADIO FAILED (SX1281 not found - check SPI/RF power)";
    case hardwareUndefined: return "hardware undefined";
    default: return "other";
    }
}

static void printRates()
{
    kftCliPrint("idx  rate_Hz  interval_us\r\n");
    for (uint8_t i = 0; i < RATE_MAX; i++)
    {
        expresslrs_mod_settings_s *m = get_elrs_airRateConfig(i);
        kftCliPrint(" %2u  %6lu  %6ld%s\r\n", i, (unsigned long)(1000000L / m->interval), (long)m->interval,
                    (i == config.GetRate()) ? "   <== current" : "");
    }
}

static void printStatus()
{
    uint32_t hz = 1000000UL / ExpressLRS_currAirRate_Modparams->interval;
#if defined(KFT_MCU_H743)
    kftCliPrint("ELRS %s  target KFT_T12_H743 (STM32H743VGT6, T12 V2)  KFT Update 49\r\n", "3.5.0-kft");
    kftCliPrint("clock: status=%u (1=8 MHz crystal ok 2=no crystal, HSI) SYSCLK=%lu Hz (expected 400000000)\r\n",
                (unsigned)kft_clock_status, (unsigned long)SystemCoreClock);
    kftCliPrint("radios: %s\r\n", (GPIO_PIN_NSS_2 != UNDEF_PIN) ? "2 (RF1 = U2, RF2 = U13, ELRS dual-radio mode)" : "1 (RF1 = U2 only, single-radio build)");
#else
    kftCliPrint("ELRS %s  target KFT_T12  ver %s\r\n", "3.5.0-kft", (const char *)"3.5.0");
    kftCliPrint("clock: status=%u (1=HSE ok 2=no HSE 3=HSE!=HSE_VALUE) HSE measured=%lu Hz SYSCLK=%lu Hz\r\n",
                (unsigned)kft_clock_status, (unsigned long)kft_hse_measured_hz, (unsigned long)SystemCoreClock);
#endif
    kftCliPrint("link : %s\r\n", stateName());
    kftCliPrint("rf   : packets sent %lu  telemetry heard %lu  (RX not bound/linked => heard stays 0)\r\n", (unsigned long)kftCnt[KFT_C_TXDONE], (unsigned long)kftCnt[KFT_C_PKT_OK]);
    kftCliPrint("rate : idx %u (%lu Hz)   tlm ratio enum %u   power enum %u (min %u max %u)\r\n",
                config.GetRate(), (unsigned long)hz, config.GetTlm(), config.GetPower(),
                (unsigned)POWERMGNT::getMinPower(), (unsigned)POWERMGNT::getMaxPower());
    kftCliPrint("UID  : %02X:%02X:%02X:%02X:%02X:%02X\r\n", UID[0], UID[1], UID[2], UID[3], UID[4], UID[5]);
    kftCliPrint("armed: %s (CH5)\r\n", CRSF_to_BIT(ChannelData[4]) ? "YES" : "no");
}

static void printHelp()
{
    kftCliPrint("%s", "commands:\r\n");
    kftCliPrint("%s", "  status            clock / link / rate / power / UID\r\n");
    kftCliPrint("%s", "  chat              chat with the receiver (then just type text; chat off or /exit to leave).  say <text> sends one message\r\n");
    kftCliPrint("%s", "  stream on|raw|off  on = print a line only when something MOVES (quiet); raw = full dump 5 times a second; any key stops\r\n");
    kftCliPrint("%s", "  rates             list packet rates (index, Hz)\r\n");
    kftCliPrint("%s", "  rate <idx>        set packet rate\r\n");
    kftCliPrint("%s", "  tlm <0-9>         telemetry ratio enum (0=std 1=off 2=1:128 .. 8=1:2 9=disarmed)\r\n");
    kftCliPrint("%s", "  power <idx>       set power level index (see status for min/max enum)\r\n");
    kftCliPrint("%s", "  map                show input -> channel table (cfg)\r\n");
    kftCliPrint("%s", "  map <in> <ch>      send input on channel 1-16.  in = ail ele thr rud e f g h a b c d\r\n");
    kftCliPrint("%s", "  sticktest         hands off: spread of each stick ADC since the last call (finds floating / unconnected sticks); type twice, 5 s apart\r\n");
    kftCliPrint("%s", "  use <stick> on|off  switch a stick (ail ele thr rud) off: output stays neutral (for an unconnected stick)\r\n");
    kftCliPrint("%s", "  btn <a-d> momentary|toggle   button behaviour (toggle = press flips, stays latched)\r\n");
    kftCliPrint("%s", "  inv <in> on|off    reverse a stick/switch, or invert a button\r\n");
    kftCliPrint("%s", "  cfg save|reset     store / restore the above (survives power-off)\r\n");
    kftCliPrint("%s", "  pins              raw level of every switch/button pin + stick ADC values\r\n");
    kftCliPrint("%s", "  pins watch on|off print a line whenever any switch/button pin changes\r\n");
    kftCliPrint("%s", "  led <a|b|c|d|wifi|power> on|off|auto   drive an LED pin by hand\r\n");
    kftCliPrint("%s", "  beep [ms]         sound the buzzer\r\n");
    kftCliPrint("%s", "  cal start         begin stick calibration (move BOTH sticks to every extreme, throttle full range)\r\n");
    kftCliPrint("%s", "  cal save          release sticks (centred, throttle low) then save to flash\r\n");
    kftCliPrint("%s", "  cal show|reset    show / erase saved calibration\r\n");
    kftCliPrint("%s", "  radio [gemini|ant1|ant2|switch]  which RF module(s) transmit (two-module board; default gemini)\r\n");
    kftCliPrint("%s", "  cw [1|2]          30 s test carrier at 2440 MHz from RF module 1 (default) or 2 (then reboot)\r\n");
    kftCliPrint("%s", "  rssi [1|2]        listen on 2440 MHz with RF module 1 or 2, print signal strength (then reboot)\r\n");
    kftCliPrint("%s", "  rf                E28 radio self-test result + live PA/BUSY/DIO1 pin levels\r\n");
    kftCliPrint("%s", "  boot              show the start-up messages again\r\n");
    kftCliPrint("%s", "  bind              enter binding mode\r\n");
    kftCliPrint("%s", "  mav               MAVLink bridge status (USB-C COM port <-> radio <-> receiver TELEM port <-> flight controller)\r\n");
    kftCliPrint("%s", "  reboot            reset the MCU\r\n");
}

static void printBootLog()
{
    const char *t = kftBootLogText();
    size_t len = strlen(t);
    for (size_t i = 0; i < len; i += 400) kftCliPrint("%.400s", t + i);   // kftCliPrint buffer is 1024 bytes
}

static void handleCmd(char *s)
{
    char *cmd = strtok(s, " \r\n");
    char *arg = strtok(nullptr, " \r\n");
    if (!cmd) return;

    if (!strcmp(cmd, "help") || !strcmp(cmd, "?")) printHelp();
    else if (!strcmp(cmd, "status")) printStatus();
    else if (!strcmp(cmd, "stream"))
    {
        streamOn = arg && (!strcmp(arg, "on") || !strcmp(arg, "raw"));
        streamRaw = arg && !strcmp(arg, "raw");
        if (!streamOn) kftCliPrint("stream off\r\n");
        else if (streamRaw) kftCliPrint("stream RAW: full dump 5 times a second (press any key to stop)\r\n");
        else kftCliPrint("stream on: a line is printed ONLY when a stick / switch / button changes. Nothing printed = nothing moved. Press any key to stop.\r\n");
    }
    else if (!strcmp(cmd, "rates")) printRates();
    else if (!strcmp(cmd, "rate") && arg)
    {
        int v = atoi(arg);
        if (v >= 0 && v < RATE_MAX) { config.SetRate(v); kftCliPrint("rate -> %d (saving, link will resync, ~1-2 s)\r\n", v); }
        else kftCliPrint("rate index 0..%d\r\n", RATE_MAX - 1);
    }
    else if (!strcmp(cmd, "radio"))
    {
        // dual-radio transmit mode (H743 T12 V2 with two RF modules).  Saved with the model settings.
        static const char *const nm[4] = { "gemini (both modules transmit, two frequencies)", "ant1 (RF module 1 / U2 only)", "ant2 (RF module 2 / U13 only)", "switch (alternate RF1 / RF2 every packet)" };
        int v = -1;
        if (arg && !strcmp(arg, "gemini")) v = 0; else if (arg && !strcmp(arg, "ant1")) v = 1;
        else if (arg && !strcmp(arg, "ant2")) v = 2; else if (arg && !strcmp(arg, "switch")) v = 3;
        if (!isDualRadio()) kftCliPrint("radio: single-radio build/board - only RF module 1 is used\r\n");
        else if (v >= 0) { config.SetAntennaMode((uint8_t)v); kftCliPrint("radio mode -> %s (saved)\r\n", nm[v]); }
        else kftCliPrint("radio mode: %s\r\n  usage: radio gemini | ant1 | ant2 | switch\r\n", nm[config.GetAntennaMode() & 3]);
    }
    else if (!strcmp(cmd, "tlm") && arg)
    {
        int v = atoi(arg);
        if (v >= 0 && v <= 9) { config.SetTlm((expresslrs_tlm_ratio_e)v); kftCliPrint("tlm -> %d\r\n", v); }
        else kftCliPrint("tlm 0..9\r\n");
    }
    else if (!strcmp(cmd, "power") && arg)
    {
        int v = atoi(arg);
        v = constrain(v, (int)POWERMGNT::getMinPower(), (int)POWERMGNT::getMaxPower());
        config.SetPower((PowerLevels_e)v);
        kftCliPrint("power enum -> %d (min %u max %u)\r\n", v, (unsigned)POWERMGNT::getMinPower(), (unsigned)POWERMGNT::getMaxPower());
    }
    else if (!strcmp(cmd, "cal"))
    {
        if (!arg || !strcmp(arg, "show")) kftCalShow();
        else if (!strcmp(arg, "start"))
        {
            if (kftCalStart()) kftCliPrint("CAL MODE: outputs are neutral. Move both gimbals to ALL extremes (full circles), throttle min..max, then RELEASE the sticks (throttle at minimum) and type: cal save\r\n");
            else kftCliPrint("refused: CH5 (arm) is high - disarm first\r\n");
        }
        else if (!strcmp(arg, "save"))
        {
            kftCliPrint("saving... (MCU pauses ~1-2 s)\r\n");
            int r = kftCalSave();
            if (r == 0) { kftCliPrint("calibration saved\r\n"); kftCalShow(); }
            else if (r == 1) kftCliPrint("not in cal mode - type: cal start\r\n");
            else if (r == 2) kftCliPrint("rejected: not enough travel on at least one axis, or centre not released. Type cal start and repeat.\r\n");
            else kftCliPrint("FLASH WRITE ERROR\r\n");
        }
        else if (!strcmp(arg, "reset")) { kftCliPrint(kftCalReset() ? "saved calibration erased - reboot to use defaults\r\n" : "flash error\r\n"); }
        else kftCliPrint("cal start|save|show|reset\r\n");
    }
    else if (!strcmp(cmd, "map"))
    {
        char *a2 = strtok(nullptr, " \r\n");
        if (!arg) kftCfgShow();
        else if (!a2) kftCliPrint("usage: map <in> <ch>   (in = ail ele thr rud e f g h a b c d)\r\n");
        else
        {
            int r = kftCfgSetChannel(arg, atoi(a2));
            if (r == 1) kftCliPrint("unknown input '%s' (ail ele thr rud e f g h a b c d)\r\n", arg);
            else if (r == 2) kftCliPrint("channel must be 1..16\r\n");
            else
            {
                kftCliPrint("%s -> CH%d  (not saved yet: type  cfg save)\r\n", arg, atoi(a2));
                const char *c = kftCfgChannelClash(arg);
                if (c) kftCliPrint("warning: '%s' is on the same channel - the later input in the list wins\r\n", c);
            }
        }
    }
    else if (!strcmp(cmd, "btn"))
    {
        char *a2 = strtok(nullptr, " \r\n");
        int r = (arg && a2) ? kftCfgSetButtonMode(arg, a2) : 3;
        if (r == 0) kftCliPrint("button %s -> %s  (not saved yet: type  cfg save)\r\n", arg, a2);
        else kftCliPrint("usage: btn <a|b|c|d> momentary|toggle\r\n");
    }
    else if (!strcmp(cmd, "inv"))
    {
        char *a2 = strtok(nullptr, " \r\n");
        int r = (arg && a2) ? kftCfgSetInvert(arg, !strcmp(a2, "on")) : 3;
        if (r == 0) kftCliPrint("invert %s = %s  (not saved yet: type  cfg save)\r\n", arg, a2);
        else kftCliPrint("usage: inv <in> on|off\r\n");
    }
    else if (!strcmp(cmd, "use"))
    {
        char *a2 = strtok(nullptr, " \r\n");
        int r = (arg && a2) ? kftCfgSetUse(arg, !strcmp(a2, "on")) : 3;
        if (r == 0) kftCliPrint("stick %s = %s  (off = output stays neutral; not saved yet: type  cfg save)\r\n", arg, a2);
        else kftCliPrint("usage: use <ail|ele|thr|rud> on|off   (only sticks)\r\n");
    }
    else if (!strcmp(cmd, "sticktest")) kftStickTest();
    else if (!strcmp(cmd, "cfg"))
    {
        if (!arg || !strcmp(arg, "show")) kftCfgShow();
        else if (!strcmp(arg, "save") || !strcmp(arg, "reset"))
        {
            bool sv = !strcmp(arg, "save");
            kftCliPrint("%s... (MCU pauses ~1-2 s)\r\n", sv ? "saving" : "restoring defaults");
            int r = sv ? kftCfgSave() : kftCfgReset();
            if (r == 0) kftCliPrint(sv ? "saved\r\n" : "defaults restored and saved\r\n");
            else if (r == 1) kftCliPrint("refused: CH5 (arm) is high - disarm first\r\n");
            else kftCliPrint("FLASH WRITE ERROR\r\n");
        }
        else kftCliPrint("cfg show|save|reset\r\n");
    }
    else if (!strcmp(cmd, "pins"))
    {
        char *a2 = strtok(nullptr, " \r\n");
        if (arg && !strcmp(arg, "watch")) { bool on = a2 && !strcmp(a2, "on"); kftPinWatch(on); kftCliPrint("pin watch %s\r\n", on ? "ON - change a switch / press a button" : "off"); }
        else kftPinsShow();
    }
    else if (!strcmp(cmd, "led"))
    {
        char *a2 = strtok(nullptr, " \r\n");
        int r = (arg && a2) ? kftLedTest(arg, a2) : 3;
        if (r == 0) kftCliPrint("led %s = %s\r\n", arg, a2);
        else kftCliPrint("usage: led <a|b|c|d|wifi|power> on|off|auto\r\n");
    }
    else if (!strcmp(cmd, "cw")) { uint8_t r = (arg && arg[0] == '2') ? 2 : 1; kftCliPrint("transmitting a test carrier at 2440 MHz from RF module %u for 30 s (ELRS paused)...\r\n", (unsigned)r); kftRfCw(30000, r); kftCliPrint("carrier off. type reboot to return to normal operation\r\n"); }
    else if (!strcmp(cmd, "rssi")) { static char rb2[300]; kftRfRssi(rb2, sizeof(rb2), (arg && arg[0] == '2') ? 2 : 1); kftCliPrint("%s", rb2); }
    else if (!strcmp(cmd, "rf")) { static char rb[900]; kftRfReport(rb, sizeof(rb)); kftCliPrint("%s", rb); }
    else if (!strcmp(cmd, "boot")) { printBootLog(); }
    else if (!strcmp(cmd, "beep")) { kftBeep(arg ? atoi(arg) : 300); kftCliPrint("beep\r\n"); }
    else if (!strcmp(cmd, "bind")) { kftCliPrint("entering bind mode (put the RX in bind mode now)\r\n"); EnterBindingModeSafely(); }
    else if (!strcmp(cmd, "reboot")) { kftCliPrint("rebooting\r\n"); for (int i = 0; i < 20; i++) { ringFlush(); delay(5); } NVIC_SystemReset(); }
    else if (!strcmp(cmd, "mav"))
    {
        if (arg && !strcmp(arg, "rx"))
        {
            int r = kftChatSubmit("?mav");
            if (r == KFT_CHAT_OK) kftCliPrint("asked the receiver. Its answer arrives as 5 lines  RX> ...  within about 10-20 s (works while the MAVLink bridge runs; needs link CONNECTED).\r\n");
            else if (r == KFT_CHAT_NOLINK) kftCliPrint("link is not CONNECTED: the receiver cannot answer.\r\n");
            else kftCliPrint("radio chat is busy, try again in a few seconds.\r\n");
        }
        else if (arg && !strcmp(arg, "compact"))
        {
            char *a2 = strtok(nullptr, " \r\n");
            bool off = a2 && !strcmp(a2, "off");
            int r = kftChatSubmit(off ? "?pk1" : "?pk0");
            if (r == KFT_CHAT_OK) kftCliPrint("receiver switched to %s (Update 31 style = raw frames, slower). Takes effect in a few seconds.\r\n", off ? "LEGACY" : "COMPACT items");
            else if (r == KFT_CHAT_NOLINK) kftCliPrint("link is not CONNECTED.\r\n");
            else kftCliPrint("radio chat is busy, try again in a few seconds.\r\n");
        }
        else mavStatus();
    }
    else if (!strcmp(cmd, "chat")) { /* handled in handleLine */ }
    else kftCliPrint("unknown command, type help  (to chat with the receiver: type  chat  then your text, or  say <text>)\r\n");
}

static bool chatMode = false;

static void chatSend(const char *text)
{
    int r = kftChatSubmit(text);
    if (r == KFT_CHAT_OK) kftCliPrint("  [sending to RX ...]\r\n");
    else if (r == KFT_CHAT_NOLINK) kftCliPrint("  [not sent: link is not CONNECTED]\r\n");
    else if (r == KFT_CHAT_BUSY) kftCliPrint("  [not sent: previous message is still on its way, wait a moment]\r\n");
    else kftCliPrint("  [nothing to send]\r\n");
}

static void handleLine(char *s)
{
    char raw[48];
    strncpy(raw, s, sizeof(raw) - 1); raw[sizeof(raw) - 1] = 0;
    // chat mode: every line is a message, except lines starting with '/' which are normal commands
    if (chatMode)
    {
        if (!strcmp(raw, "chat off")) { chatMode = false; kftCliPrint("chat mode off (commands again)\r\n"); return; }
        if (raw[0] == '/')
        {
            if (!strcmp(raw, "/exit") || !strcmp(raw, "/q") || !strcmp(raw, "/chat off")) { chatMode = false; kftCliPrint("chat mode off (commands again)\r\n"); return; }
            handleCmd(raw + 1);
            return;
        }
        chatSend(raw);
        return;
    }
    if (!strncmp(raw, "say ", 4)) { chatSend(raw + 4); return; }
    if (!strcmp(raw, "chat") || !strcmp(raw, "chat on"))
    {
        chatMode = true;
        kftCliPrint("CHAT MODE with the receiver: type a message + Enter (max %d characters). /exit leaves, /status etc. run commands.\r\n", KFT_CHAT_MAX);
        return;
    }
    if (!strcmp(raw, "chat off")) { chatMode = false; kftCliPrint("chat mode off\r\n"); return; }
    handleCmd(s);
}

bool kftCliChatActive() { return chatMode; }

static void chatPoll()
{
    char msg[KFT_CHAT_MAX + 1];
    while (kftChatTakeIn(msg, sizeof(msg)))
    {
        kftCliPrint("\r\n[%lus] RX> %s\r\n> ", (unsigned long)(millis() / 1000), msg);
        if (linePos) kftUartQueue(line, linePos);   // redraw what you were typing
    }
    int e = kftChatTakeEvent();
    if (e == KFT_CHATEV_DELIVERED) kftCliPrint("\r\n  [delivered to RX]\r\n> ");
    else if (e == KFT_CHATEV_FAILED) kftCliPrint("\r\n  [NOT delivered: no answer from RX in 20 s]\r\n> ");
}

static void feedChar(int c, bool echo)
{
    if (streamOn)   // any key stops the live stream, so you never have to type "stream off" among the scrolling lines
    {
        streamOn = false;
        linePos = 0;
        kftCliPrint("\r\nstream off (key pressed)\r\n> ");
        return;
    }
    if (c == '\r' || c == '\n')
    {
        if (linePos > 0) { if (echo) kftUartQueue("\r\n", 2); line[linePos] = 0; linePos = 0; handleLine(line); kftCliPrint("> "); }
        else if (echo) kftCliPrint("\r\n> ");
    }
    else if (c == 8 || c == 127)
    {
        if (linePos > 0) { linePos--; if (echo) kftUartQueue("\b \b", 3); }
    }
    else if (linePos < sizeof(line) - 1 && c >= 32 && c < 127)
    {
        line[linePos++] = (char)c;
        if (echo) { char ch = (char)c; kftUartQueue(&ch, 1); }     // UART: the board echoes what you type
    }
}

// Update 41: every 4 s a STATUSTEXT line goes into the Mission Planner stream (Messages tab) so the link can be judged without a terminal:
//   KFT 1:<telemetry denominator> <packet rate>Hz <bytes/s from radio> prm<parameters decoded> bad<damaged+skipped items>
static void kftDiagPoll()
{
    static uint32_t lastMs = 0, lastBytes = 0;
    static uint8_t seq = 0;
    uint32_t now = millis();
    if (!kftMavUsbActive() || !dnDec.ctxOk) return;
    if (now - lastMs < 4000) return;
    uint32_t dt = lastMs ? now - lastMs : 4000;
    lastMs = now;
    uint32_t bps = (uint32_t)((uint64_t)(mavDownBytes - lastBytes) * 1000 / dt);
    lastBytes = mavDownBytes;
    uint32_t hz = ExpressLRS_currAirRate_Modparams ? 1000000UL / ExpressLRS_currAirRate_Modparams->interval : 0;
    uint8_t pl[51];
    memset(pl, 0, sizeof(pl));
    pl[0] = 6;                                                 // MAV_SEVERITY_INFO
    // Update 46: lq = downlink link quality %, pc = parameters cached / count (Hz and att dropped to fit 49 characters)
    // Update 47: KFT<packet rate> (333 = 333 Hz Full), prm dropped (pc shows the parameters)
    // Update 48: bad also counts refused raw frames; g = missing parameters asked for again (gap filling)
    snprintf((char *)pl + 1, 50, "KFT%lu 1:%u %luB/s lq%u bad%lu pc%u/%u g%lu", (unsigned long)hz, (unsigned)ExpressLRS_currTlmDenom,
             (unsigned long)bps, (unsigned)CRSF::LinkStatistics.downlink_Link_quality,
             (unsigned long)(dnDec.nErr + dnDec.nSkip + dnRawBad), (unsigned)pcN, (unsigned)pcCount, (unsigned long)gfParams);
    uint8_t fr[80];
    uint16_t m = kftpk::buildFrame(fr, dnDec.v1, seq++, dnDec.sys, dnDec.comp, 253, pl, (uint8_t)(dnDec.v1 ? 51 : 51), 83);
    ringPush((const char *)fr, m);
    // Update 49: link meter for range tests (made here on the TX: costs no radio bandwidth).
    //   LNK u<uplink RSSI dBm, at the RX> q<uplink LQ %> s<uplink SNR dB> d<downlink RSSI dBm, at the TX> q<downlink LQ %> s<SNR> p<TX mW>
    static const uint16_t mw[] = { 10, 25, 50, 100, 250, 500, 1000, 2000 };
    uint8_t pw = (uint8_t)POWERMGNT::currPower();
    memset(pl, 0, sizeof(pl));
    pl[0] = 6;
    // Update 49: d<radio 1>/<radio 2> = what each TX radio hears.  The radio with the antenna must read clearly higher (less
    // negative); radio 2 without an antenna should read about 20-40 dB lower.
    snprintf((char *)pl + 1, 50, "LNK u%d q%u s%d d%d/%d q%u s%d p%u", (int)(int8_t)CRSF::LinkStatistics.uplink_RSSI_1,
             (unsigned)CRSF::LinkStatistics.uplink_Link_quality, (int)CRSF::LinkStatistics.uplink_SNR,
             (int)(int8_t)CRSF::LinkStatistics.downlink_RSSI_1, (int)(int8_t)CRSF::LinkStatistics.downlink_RSSI_2,
             (unsigned)CRSF::LinkStatistics.downlink_Link_quality,
             (int)CRSF::LinkStatistics.downlink_SNR, (unsigned)(pw < 8 ? mw[pw] : 0));
    m = kftpk::buildFrame(fr, dnDec.v1, seq++, dnDec.sys, dnDec.comp, 253, pl, 51, 83);
    ringPush((const char *)fr, m);
}

void kftCliPoll()
{
    static bool lastDtr = false;
    kftDiagPoll();
    pcGapFill();                                               // Update 48
    bool dtr = SerialUSB.dtr();
    if (dtr && !lastDtr)
    {
        kftCliPrint("\r\nKFT T12 console ready (ELRS 3.5.0-kft) - type help\r\n");
        printBootLog();                                        // replay the start-up messages
        kftCliPrint("> ");
    }
    if (!dtr) txTail = txHead;                                 // drop stale output
    lastDtr = dtr;

    while (SerialUSB.available() > 0)
    {
        int c = SerialUSB.read();
        if (c < 0) break;
        if (c == 0xFD || c == 0xFE) mavUsbUntil = millis() + 5000;     // MAVLink start byte (never typed in a terminal)
        if (kftMavUsbActive()) { mavUsbByte((uint8_t)c); mavUsbUntil = millis() + 5000; }
        else feedChar(c, false);
    }
    int uc;
    while ((uc = kftUartRead()) >= 0)
    {
        kftUartNoteInput();
        feedChar(uc, true);
    }
    chatPoll();
    {
        static bool wasUp = false;                 // Update 46: link lost -> the flight controller may have changed: forget the cache
        bool up = connectionState == connected;
        if (wasUp && !up) pcClear();
        wasUp = up;
    }
    pcPump();
    ringFlush();
    kftRadioPoll();
    kftUartPoll();
}

#else // built without USB CDC: no-op console

bool kftMavUsbActive() { return false; }
int kftMavUplinkTake(uint8_t *, int) { return 0; }
void kftMavUplinkClear() {}
int kftMavUplinkPending() { return 0; }
void kftMavDownlink(const uint8_t *, int) {}
void kftCliPrint(const char *, ...) {}
void kftCliBegin() {}
void kftCliPoll() {}
bool kftCliStreamEnabled() { return false; }
bool kftCliStreamRaw() { return false; }
bool kftCliChatActive() { return false; }

#endif
#endif

#else // receiver version
#include "KftCli.h"
#include "KftConsole.h"

#if defined(TARGET_TX) && defined(TARGET_ANALOG_HANDSET)

#include <Arduino.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "common.h"
#include "config.h"
#include "POWERMGNT.h"
#include "crsf_protocol.h"
#include "logging.h"
#include "KftChat.h"

extern "C" volatile uint8_t kft_clock_status;
extern "C" volatile uint32_t kft_hse_measured_hz;

#if defined(USBCON) && defined(USBD_USE_CDC)
#define KFT_HAS_USB_CLI 1
#endif

static bool streamOn = false;
static bool streamRaw = false;
static char line[48];
static uint8_t linePos = 0;

#if defined(KFT_HAS_USB_CLI)

// The core's CDC transmit queue is only 128 bytes, so anything longer than ~127 bytes (e.g. `help`)
// can never be written in one go.  Output is therefore collected in a ring buffer and drained
// from kftCliPoll() as the USB queue empties.  Nothing here ever blocks.
static char txRing[2048];
static uint16_t txHead = 0, txTail = 0;      // head = next write, tail = next read

static inline uint16_t ringUsed() { return (uint16_t)((txHead + sizeof(txRing) - txTail) % sizeof(txRing)); }

static void ringPush(const char *p, int n)
{
    if (n >= (int)(sizeof(txRing) - ringUsed())) return;      // no room: drop the whole message
    for (int i = 0; i < n; i++) { txRing[txHead] = p[i]; txHead = (txHead + 1) % sizeof(txRing); }
}

static void ringFlush()
{
    while (txTail != txHead)
    {
        int avail = SerialUSB.availableForWrite();
        if (avail <= 0) break;
        uint16_t chunk = (txHead > txTail) ? (txHead - txTail) : (sizeof(txRing) - txTail);
        if (chunk > (uint16_t)avail) chunk = (uint16_t)avail;
        size_t w = SerialUSB.write((const uint8_t *)&txRing[txTail], chunk);
        if (w == 0) break;                                    // host not taking data right now
        txTail = (txTail + w) % sizeof(txRing);
    }
}

// ---- MAVLink bridge (Mission Planner on this USB-C COM port <-> radio <-> receiver <-> flight controller) ----
// While MAVLink is flowing the USB port carries ONLY MAVLink: no console text is written to it and the bytes the PC
// sends are forwarded to the radio instead of being parsed as console commands.
static uint32_t mavUsbUntil = 0;
static uint8_t  upRing[2048];
static uint16_t upHead = 0, upTail = 0;
static uint32_t mavUpBytes = 0, mavUpFrames = 0, mavUpDropped = 0, mavUpDup = 0, mavDownBytes = 0, mavLastDown = 0;
static uint8_t  asmBuf[300];
static uint16_t asmLen = 0, asmNeed = 0;
static bool     hbQueued = false;
struct ReqSeen { uint32_t h; uint32_t ms; };
static ReqSeen  reqSeen[8];


// ---- what the flight controller sends (decoded on the way to the PC, only for the `mav` status command) ----
struct IdStat { uint32_t id; uint32_t n; uint32_t firstMs; uint32_t lastMs; };
static IdStat   idSt[12];
static uint8_t  dnBuf[300];
static uint16_t dnLen = 0, dnNeed = 0;
static uint32_t mavT0 = 0;                       // first MAVLink data of this session
static uint16_t rcVal[16]; static uint32_t rcLastMs = 0, rcFrames = 0;
static uint16_t prmCount = 0; static uint32_t prmN = 0;

static const char *idName(uint32_t id)
{
    switch (id) { case 0: return "HEARTBEAT"; case 1: return "SYS_STATUS"; case 22: return "PARAM_VALUE"; case 24: return "GPS_RAW_INT"; case 30: return "ATTITUDE";
                  case 33: return "GLOBAL_POSITION"; case 35: return "RC_CHANNELS_RAW"; case 36: return "SERVO_OUTPUT"; case 65: return "RC_CHANNELS";
                  case 74: return "VFR_HUD"; case 77: return "COMMAND_ACK"; case 253: return "STATUSTEXT"; default: return nullptr; }
}
static void dnFrame(const uint8_t *f, uint16_t n)
{
    uint32_t id = (f[0] == 0xFD) ? (uint32_t)(f[7] | (f[8] << 8) | (f[9] << 16)) : (uint32_t)f[5];
    uint32_t now = millis();
    if (!mavT0 || now - mavLastDown > 30000) { mavT0 = now; memset(idSt, 0, sizeof(idSt)); rcFrames = 0; rcLastMs = 0; prmN = 0; prmCount = 0; memset(rcVal, 0, sizeof(rcVal)); }
    IdStat *st = nullptr;
    for (auto &e : idSt) { if (e.n && e.id == id) { st = &e; break; } }
    if (!st) for (auto &e : idSt) { if (!e.n) { st = &e; e.id = id; e.firstMs = now; break; } }
    if (st) { st->n++; st->lastMs = now; }
    const uint8_t *p = (f[0] == 0xFD) ? f + 10 : f + 6;
    uint8_t plen = f[1];
    if (id == 65)
    {
        for (int i = 0; i < 16; i++) { int o = 4 + 2 * i; rcVal[i] = (o + 1 < plen) ? (uint16_t)(p[o] | (p[o + 1] << 8)) : 0; }
        rcLastMs = now; rcFrames++;
    }
    else if (id == 22 && plen >= 8) { prmCount = (uint16_t)(p[4] | (p[5] << 8)); prmN++; }
}
static void dnByte(uint8_t b)
{
    if (dnLen == 0) { if (b == 0xFD || b == 0xFE) { dnBuf[0] = b; dnLen = 1; dnNeed = 0; } return; }
    dnBuf[dnLen++] = b;
    if (dnLen == 2) dnNeed = (dnBuf[0] == 0xFD) ? (uint16_t)(12 + dnBuf[1]) : (uint16_t)(8 + dnBuf[1]);
    else if (dnLen == 3 && dnBuf[0] == 0xFD && (dnBuf[2] & 1)) dnNeed += 13;
    if (dnNeed && dnLen >= dnNeed) { dnFrame(dnBuf, dnLen); dnLen = 0; }
    else if (dnLen >= sizeof(dnBuf)) dnLen = 0;
}

bool kftMavUsbActive() { return (int32_t)(mavUsbUntil - millis()) > 0; }

static inline uint16_t upUsed() { return (uint16_t)((upHead + sizeof(upRing) - upTail) % sizeof(upRing)); }

int kftMavUplinkTake(uint8_t *dst, int maxBytes)
{
    int n = 0;
    while (n < maxBytes && upTail != upHead) { dst[n++] = upRing[upTail]; upTail = (uint16_t)((upTail + 1) % sizeof(upRing)); }
    if (upTail == upHead) hbQueued = false;
    return n;
}
void kftMavUplinkClear() { upTail = upHead; hbQueued = false; asmLen = 0; }
int kftMavUplinkPending() { return (int)upUsed(); }

// A complete MAVLink frame from the PC.  Whole frames only: when the queue is full the frame is dropped as a unit.
// Mission Planner repeats a request until it gets an answer, so identical requests that are already waiting are not queued twice.
static void mavUpFrame(const uint8_t *f, uint16_t n)
{
    uint32_t id = (f[0] == 0xFD) ? (uint32_t)(f[7] | (f[8] << 8) | (f[9] << 16)) : (uint32_t)f[5];
    uint32_t now = millis();
    if (id == 0)                                   // GCS heartbeat: one waiting at a time is enough
    {
        if (hbQueued) { mavUpDup++; return; }
    }
    else if (id == 20 || id == 21 || id == 66)     // param request read / list, data stream request: drop exact repeats for 3 s
    {
        uint32_t h = 2166136261u;
        for (uint16_t i = 0; i < n; i++) { if (i == 4) continue; h = (h ^ f[i]) * 16777619u; }   // ignore the sequence byte
        int free = -1;
        for (int i = 0; i < 8; i++)
        {
            if (reqSeen[i].ms && reqSeen[i].h == h && now - reqSeen[i].ms < 3000) { mavUpDup++; return; }
            if (free < 0 && (!reqSeen[i].ms || now - reqSeen[i].ms >= 3000)) free = i;
        }
        if (free < 0) free = (int)(now & 7);
        reqSeen[free].h = h; reqSeen[free].ms = now;
    }
    if ((int)n >= (int)(sizeof(upRing) - upUsed())) { mavUpDropped++; return; }
    for (uint16_t i = 0; i < n; i++) { upRing[upHead] = f[i]; upHead = (uint16_t)((upHead + 1) % sizeof(upRing)); }
    mavUpBytes += n; mavUpFrames++;
    if (id == 0) hbQueued = true;
}

static void mavUsbByte(uint8_t b)
{
    if (asmLen == 0)
    {
        if (b == 0xFD || b == 0xFE) { asmBuf[0] = b; asmLen = 1; asmNeed = 0; }
        return;
    }
    asmBuf[asmLen++] = b;
    if (asmLen == 2) asmNeed = (asmBuf[0] == 0xFD) ? (uint16_t)(12 + asmBuf[1]) : (uint16_t)(8 + asmBuf[1]);
    else if (asmLen == 3 && asmBuf[0] == 0xFD && (asmBuf[2] & 1)) asmNeed += 13;
    if (asmNeed && asmLen >= asmNeed) { mavUpFrame(asmBuf, asmLen); asmLen = 0; }
    else if (asmLen >= sizeof(asmBuf)) asmLen = 0;
}

void kftCliPrint(const char *fmt, ...)
{
    bool usb = SerialUSB.dtr() && !kftMavUsbActive();
    bool uart = kftUartActive();
    if (!usb && !uart) return;                                 // nobody listening
    static char buf[1024];                                     // static: keep the stack small
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    if (n <= 0) return;
    if (n > (int)sizeof(buf) - 1) n = sizeof(buf) - 1;
    if (usb) ringPush(buf, n);
    if (uart) kftUartQueue(buf, n);
}

void kftMavDownlink(const uint8_t *p, int n)
{
    mavUsbUntil = millis() + 5000;          // MAVLink is arriving from the radio: the USB port is a MAVLink port now
    for (int i = 0; i < n; i++) dnByte(p[i]);   // statistics for the `mav` command (must run before mavLastDown is updated)
    mavLastDown = millis();
    mavDownBytes += n;
    ringPush((const char *)p, n);           // same drain path as the console, flushed from kftCliPoll()
}

static void mavStatus()
{
    kftCliPrint("KFT firmware: Update 45\r\n");
    kftCliPrint("MAVLink bridge (USB-C COM port <-> radio):\r\n");
    kftCliPrint("  USB port is in %s mode%s\r\n", kftMavUsbActive() ? "MAVLINK" : "console", kftMavUsbActive() ? " (console text is not sent to USB now)" : " (switches to MAVLink by itself when Mission Planner sends a MAVLink packet or MAVLink arrives from the receiver)");
    kftCliPrint("  PC to radio: %lu frames (%lu bytes), repeats skipped %lu, dropped (queue full) %lu;  radio to PC: %lu bytes, last data from the receiver %s\r\n",
                (unsigned long)mavUpFrames, (unsigned long)mavUpBytes, (unsigned long)mavUpDup, (unsigned long)mavUpDropped, (unsigned long)mavDownBytes,
                mavLastDown ? "seen" : "never");
    if (mavLastDown) kftCliPrint("  last radio->PC data %lu s ago\r\n", (unsigned long)((millis() - mavLastDown) / 1000));
    kftCliPrint("  link %s. For more bandwidth type  tlm 8  (telemetry 1:2).  To see what the receiver sees: type  mav rx\r\n", connectionState == connected ? "CONNECTED" : "not connected");
    if (!mavT0) { kftCliPrint("  nothing from the flight controller yet.\r\n"); return; }
    uint32_t now = millis();
    kftCliPrint("  what the flight controller sent (seconds since the first MAVLink data, %lu s ago):\r\n", (unsigned long)((now - mavT0) / 1000));
    for (auto &e : idSt)
    {
        if (!e.n) continue;
        const char *nm = idName(e.id);
        if (nm) kftCliPrint("    %-16s x%-6lu first at %lu.%lu s, last %lu s ago\r\n", nm, (unsigned long)e.n, (unsigned long)((e.firstMs - mavT0) / 1000), (unsigned long)(((e.firstMs - mavT0) / 100) % 10), (unsigned long)((now - e.lastMs) / 1000));
        else    kftCliPrint("    msg id %-11lu x%-6lu first at %lu.%lu s, last %lu s ago\r\n", (unsigned long)e.id, (unsigned long)e.n, (unsigned long)((e.firstMs - mavT0) / 1000), (unsigned long)(((e.firstMs - mavT0) / 100) % 10), (unsigned long)((now - e.lastMs) / 1000));
    }
    if (prmCount) kftCliPrint("  parameters: %lu received of %u%s\r\n", (unsigned long)prmN, (unsigned)prmCount, prmN >= prmCount ? "  (complete)" : "  (still coming)");
    if (rcFrames)
    {
        bool zero = true; for (int i = 0; i < 8; i++) if (rcVal[i]) zero = false;
        kftCliPrint("  RC input the flight controller sees (RC_CHANNELS, %lu s ago):", (unsigned long)((now - rcLastMs) / 1000));
        for (int i = 0; i < 8; i++) kftCliPrint(" %u", (unsigned)rcVal[i]);
        kftCliPrint("\r\n");
        if (zero) kftCliPrint("  >> all 0: the flight controller itself receives NO SBUS. Check: receiver PA2 -> flight controller RC IN wire, common GND, RC_PROTOCOLS includes SBUS, and on the receiver  sbus selftest\r\n");
        else kftCliPrint("  >> non-zero: SBUS is reaching the flight controller and the values arrive here. Radio Calibration must move.\r\n");
    }
    else kftCliPrint("  no RC_CHANNELS received yet (the receiver asks the flight controller for it automatically; allow 10 s after the link connects)\r\n");
}

void kftCliBegin()
{
    SerialUSB.begin();
    SerialUSB.dtr(false);   // do not require DTR: some terminals (and Windows tools) never raise it
    kftUartBegin("TX");     // UART console (PA9/PA10); no-op in the DEBUG env
}

bool kftCliStreamEnabled() { return streamOn; }
bool kftCliStreamRaw() { return streamRaw; }

static const char *stateName()
{
    switch (connectionState)
    {
    case connected: return "CONNECTED";
    case tentative: return "tentative";
    case awaitingModelId: return "awaitingModelId";
    case disconnected: return "NO-LINK (transmitting, waiting for RX)";
    case noCrossfire: return "starting";
    case radioFailed: return "RADIO FAILED (SX1281 not found - check SPI/RF power)";
    case hardwareUndefined: return "hardware undefined";
    default: return "other";
    }
}

static void printRates()
{
    kftCliPrint("idx  rate_Hz  interval_us\r\n");
    for (uint8_t i = 0; i < RATE_MAX; i++)
    {
        expresslrs_mod_settings_s *m = get_elrs_airRateConfig(i);
        kftCliPrint(" %2u  %6lu  %6ld%s\r\n", i, (unsigned long)(1000000L / m->interval), (long)m->interval,
                    (i == config.GetRate()) ? "   <== current" : "");
    }
}

static void printStatus()
{
    uint32_t hz = 1000000UL / ExpressLRS_currAirRate_Modparams->interval;
    kftCliPrint("ELRS %s  target KFT_T12  ver %s\r\n", "3.5.0-kft", (const char *)"3.5.0");
    kftCliPrint("clock: status=%u (1=HSE ok 2=no HSE 3=HSE!=HSE_VALUE) HSE measured=%lu Hz SYSCLK=%lu Hz\r\n",
                (unsigned)kft_clock_status, (unsigned long)kft_hse_measured_hz, (unsigned long)SystemCoreClock);
    kftCliPrint("link : %s\r\n", stateName());
    kftCliPrint("rf   : packets sent %lu  telemetry heard %lu  (RX not bound/linked => heard stays 0)\r\n", (unsigned long)kftCnt[KFT_C_TXDONE], (unsigned long)kftCnt[KFT_C_PKT_OK]);
    kftCliPrint("rate : idx %u (%lu Hz)   tlm ratio enum %u   power enum %u (min %u max %u)\r\n",
                config.GetRate(), (unsigned long)hz, config.GetTlm(), config.GetPower(),
                (unsigned)POWERMGNT::getMinPower(), (unsigned)POWERMGNT::getMaxPower());
    kftCliPrint("UID  : %02X:%02X:%02X:%02X:%02X:%02X\r\n", UID[0], UID[1], UID[2], UID[3], UID[4], UID[5]);
    kftCliPrint("armed: %s (CH5)\r\n", CRSF_to_BIT(ChannelData[4]) ? "YES" : "no");
}

static void printHelp()
{
    kftCliPrint("%s", "commands:\r\n");
    kftCliPrint("%s", "  status            clock / link / rate / power / UID\r\n");
    kftCliPrint("%s", "  chat              chat with the receiver (then just type text; chat off or /exit to leave).  say <text> sends one message\r\n");
    kftCliPrint("%s", "  stream on|raw|off  on = print a line only when something MOVES (quiet); raw = full dump 5 times a second; any key stops\r\n");
    kftCliPrint("%s", "  rates             list packet rates (index, Hz)\r\n");
    kftCliPrint("%s", "  rate <idx>        set packet rate\r\n");
    kftCliPrint("%s", "  tlm <0-9>         telemetry ratio enum (0=std 1=off 2=1:128 .. 8=1:2 9=disarmed)\r\n");
    kftCliPrint("%s", "  power <idx>       set power level index (see status for min/max enum)\r\n");
    kftCliPrint("%s", "  map                show input -> channel table (cfg)\r\n");
    kftCliPrint("%s", "  map <in> <ch>      send input on channel 1-16.  in = ail ele thr rud e f g h a b c d\r\n");
    kftCliPrint("%s", "  sticktest         hands off: spread of each stick ADC since the last call (finds floating / unconnected sticks); type twice, 5 s apart\r\n");
    kftCliPrint("%s", "  use <stick> on|off  switch a stick (ail ele thr rud) off: output stays neutral (for an unconnected stick)\r\n");
    kftCliPrint("%s", "  btn <a-d> momentary|toggle   button behaviour (toggle = press flips, stays latched)\r\n");
    kftCliPrint("%s", "  inv <in> on|off    reverse a stick/switch, or invert a button\r\n");
    kftCliPrint("%s", "  cfg save|reset     store / restore the above (survives power-off)\r\n");
    kftCliPrint("%s", "  pins              raw level of every switch/button pin + stick ADC values\r\n");
    kftCliPrint("%s", "  pins watch on|off print a line whenever any switch/button pin changes\r\n");
    kftCliPrint("%s", "  led <a|b|c|d|wifi|power> on|off|auto   drive an LED pin by hand\r\n");
    kftCliPrint("%s", "  beep [ms]         sound the buzzer\r\n");
    kftCliPrint("%s", "  cal start         begin stick calibration (move BOTH sticks to every extreme, throttle full range)\r\n");
    kftCliPrint("%s", "  cal save          release sticks (centred, throttle low) then save to flash\r\n");
    kftCliPrint("%s", "  cal show|reset    show / erase saved calibration\r\n");
    kftCliPrint("%s", "  cw                30 s test carrier at 2440 MHz (then reboot)\r\n");
    kftCliPrint("%s", "  rssi              listen on 2440 MHz and print signal strength (then reboot)\r\n");
    kftCliPrint("%s", "  rf                E28 radio self-test result + live PA/BUSY/DIO1 pin levels\r\n");
    kftCliPrint("%s", "  boot              show the start-up messages again\r\n");
    kftCliPrint("%s", "  bind              enter binding mode\r\n");
    kftCliPrint("%s", "  mav               MAVLink bridge status (USB-C COM port <-> radio <-> receiver TELEM port <-> flight controller)\r\n");
    kftCliPrint("%s", "  reboot            reset the MCU\r\n");
}

static void printBootLog()
{
    const char *t = kftBootLogText();
    size_t len = strlen(t);
    for (size_t i = 0; i < len; i += 400) kftCliPrint("%.400s", t + i);   // kftCliPrint buffer is 1024 bytes
}

static void handleCmd(char *s)
{
    char *cmd = strtok(s, " \r\n");
    char *arg = strtok(nullptr, " \r\n");
    if (!cmd) return;

    if (!strcmp(cmd, "help") || !strcmp(cmd, "?")) printHelp();
    else if (!strcmp(cmd, "status")) printStatus();
    else if (!strcmp(cmd, "stream"))
    {
        streamOn = arg && (!strcmp(arg, "on") || !strcmp(arg, "raw"));
        streamRaw = arg && !strcmp(arg, "raw");
        if (!streamOn) kftCliPrint("stream off\r\n");
        else if (streamRaw) kftCliPrint("stream RAW: full dump 5 times a second (press any key to stop)\r\n");
        else kftCliPrint("stream on: a line is printed ONLY when a stick / switch / button changes. Nothing printed = nothing moved. Press any key to stop.\r\n");
    }
    else if (!strcmp(cmd, "rates")) printRates();
    else if (!strcmp(cmd, "rate") && arg)
    {
        int v = atoi(arg);
        if (v >= 0 && v < RATE_MAX) { config.SetRate(v); kftCliPrint("rate -> %d (saving, link will resync, ~1-2 s)\r\n", v); }
        else kftCliPrint("rate index 0..%d\r\n", RATE_MAX - 1);
    }
    else if (!strcmp(cmd, "tlm") && arg)
    {
        int v = atoi(arg);
        if (v >= 0 && v <= 9) { config.SetTlm((expresslrs_tlm_ratio_e)v); kftCliPrint("tlm -> %d\r\n", v); }
        else kftCliPrint("tlm 0..9\r\n");
    }
    else if (!strcmp(cmd, "power") && arg)
    {
        int v = atoi(arg);
        v = constrain(v, (int)POWERMGNT::getMinPower(), (int)POWERMGNT::getMaxPower());
        config.SetPower((PowerLevels_e)v);
        kftCliPrint("power enum -> %d (min %u max %u)\r\n", v, (unsigned)POWERMGNT::getMinPower(), (unsigned)POWERMGNT::getMaxPower());
    }
    else if (!strcmp(cmd, "cal"))
    {
        if (!arg || !strcmp(arg, "show")) kftCalShow();
        else if (!strcmp(arg, "start"))
        {
            if (kftCalStart()) kftCliPrint("CAL MODE: outputs are neutral. Move both gimbals to ALL extremes (full circles), throttle min..max, then RELEASE the sticks (throttle at minimum) and type: cal save\r\n");
            else kftCliPrint("refused: CH5 (arm) is high - disarm first\r\n");
        }
        else if (!strcmp(arg, "save"))
        {
            kftCliPrint("saving... (MCU pauses ~1-2 s)\r\n");
            int r = kftCalSave();
            if (r == 0) { kftCliPrint("calibration saved\r\n"); kftCalShow(); }
            else if (r == 1) kftCliPrint("not in cal mode - type: cal start\r\n");
            else if (r == 2) kftCliPrint("rejected: not enough travel on at least one axis, or centre not released. Type cal start and repeat.\r\n");
            else kftCliPrint("FLASH WRITE ERROR\r\n");
        }
        else if (!strcmp(arg, "reset")) { kftCliPrint(kftCalReset() ? "saved calibration erased - reboot to use defaults\r\n" : "flash error\r\n"); }
        else kftCliPrint("cal start|save|show|reset\r\n");
    }
    else if (!strcmp(cmd, "map"))
    {
        char *a2 = strtok(nullptr, " \r\n");
        if (!arg) kftCfgShow();
        else if (!a2) kftCliPrint("usage: map <in> <ch>   (in = ail ele thr rud e f g h a b c d)\r\n");
        else
        {
            int r = kftCfgSetChannel(arg, atoi(a2));
            if (r == 1) kftCliPrint("unknown input '%s' (ail ele thr rud e f g h a b c d)\r\n", arg);
            else if (r == 2) kftCliPrint("channel must be 1..16\r\n");
            else
            {
                kftCliPrint("%s -> CH%d  (not saved yet: type  cfg save)\r\n", arg, atoi(a2));
                const char *c = kftCfgChannelClash(arg);
                if (c) kftCliPrint("warning: '%s' is on the same channel - the later input in the list wins\r\n", c);
            }
        }
    }
    else if (!strcmp(cmd, "btn"))
    {
        char *a2 = strtok(nullptr, " \r\n");
        int r = (arg && a2) ? kftCfgSetButtonMode(arg, a2) : 3;
        if (r == 0) kftCliPrint("button %s -> %s  (not saved yet: type  cfg save)\r\n", arg, a2);
        else kftCliPrint("usage: btn <a|b|c|d> momentary|toggle\r\n");
    }
    else if (!strcmp(cmd, "inv"))
    {
        char *a2 = strtok(nullptr, " \r\n");
        int r = (arg && a2) ? kftCfgSetInvert(arg, !strcmp(a2, "on")) : 3;
        if (r == 0) kftCliPrint("invert %s = %s  (not saved yet: type  cfg save)\r\n", arg, a2);
        else kftCliPrint("usage: inv <in> on|off\r\n");
    }
    else if (!strcmp(cmd, "use"))
    {
        char *a2 = strtok(nullptr, " \r\n");
        int r = (arg && a2) ? kftCfgSetUse(arg, !strcmp(a2, "on")) : 3;
        if (r == 0) kftCliPrint("stick %s = %s  (off = output stays neutral; not saved yet: type  cfg save)\r\n", arg, a2);
        else kftCliPrint("usage: use <ail|ele|thr|rud> on|off   (only sticks)\r\n");
    }
    else if (!strcmp(cmd, "sticktest")) kftStickTest();
    else if (!strcmp(cmd, "cfg"))
    {
        if (!arg || !strcmp(arg, "show")) kftCfgShow();
        else if (!strcmp(arg, "save") || !strcmp(arg, "reset"))
        {
            bool sv = !strcmp(arg, "save");
            kftCliPrint("%s... (MCU pauses ~1-2 s)\r\n", sv ? "saving" : "restoring defaults");
            int r = sv ? kftCfgSave() : kftCfgReset();
            if (r == 0) kftCliPrint(sv ? "saved\r\n" : "defaults restored and saved\r\n");
            else if (r == 1) kftCliPrint("refused: CH5 (arm) is high - disarm first\r\n");
            else kftCliPrint("FLASH WRITE ERROR\r\n");
        }
        else kftCliPrint("cfg show|save|reset\r\n");
    }
    else if (!strcmp(cmd, "pins"))
    {
        char *a2 = strtok(nullptr, " \r\n");
        if (arg && !strcmp(arg, "watch")) { bool on = a2 && !strcmp(a2, "on"); kftPinWatch(on); kftCliPrint("pin watch %s\r\n", on ? "ON - change a switch / press a button" : "off"); }
        else kftPinsShow();
    }
    else if (!strcmp(cmd, "led"))
    {
        char *a2 = strtok(nullptr, " \r\n");
        int r = (arg && a2) ? kftLedTest(arg, a2) : 3;
        if (r == 0) kftCliPrint("led %s = %s\r\n", arg, a2);
        else kftCliPrint("usage: led <a|b|c|d|wifi|power> on|off|auto\r\n");
    }
    else if (!strcmp(cmd, "cw")) { kftCliPrint("transmitting a test carrier at 2440 MHz for 30 s (ELRS paused)...\r\n"); kftRfCw(30000); kftCliPrint("carrier off. type reboot to return to normal operation\r\n"); }
    else if (!strcmp(cmd, "rssi")) { static char rb2[300]; kftRfRssi(rb2, sizeof(rb2)); kftCliPrint("%s", rb2); }
    else if (!strcmp(cmd, "rf")) { static char rb[900]; kftRfReport(rb, sizeof(rb)); kftCliPrint("%s", rb); }
    else if (!strcmp(cmd, "boot")) { printBootLog(); }
    else if (!strcmp(cmd, "beep")) { kftBeep(arg ? atoi(arg) : 300); kftCliPrint("beep\r\n"); }
    else if (!strcmp(cmd, "bind")) { kftCliPrint("entering bind mode (put the RX in bind mode now)\r\n"); EnterBindingModeSafely(); }
    else if (!strcmp(cmd, "reboot")) { kftCliPrint("rebooting\r\n"); for (int i = 0; i < 20; i++) { ringFlush(); delay(5); } NVIC_SystemReset(); }
    else if (!strcmp(cmd, "mav"))
    {
        if (arg && !strcmp(arg, "rx"))
        {
            int r = kftChatSubmit("?mav");
            if (r == KFT_CHAT_OK) kftCliPrint("asked the receiver. Its answer arrives as 5 lines  RX> ...  within about 10-20 s (works while the MAVLink bridge runs; needs link CONNECTED).\r\n");
            else if (r == KFT_CHAT_NOLINK) kftCliPrint("link is not CONNECTED: the receiver cannot answer.\r\n");
            else kftCliPrint("radio chat is busy, try again in a few seconds.\r\n");
        }
        else mavStatus();
    }
    else if (!strcmp(cmd, "chat")) { /* handled in handleLine */ }
    else kftCliPrint("unknown command, type help  (to chat with the receiver: type  chat  then your text, or  say <text>)\r\n");
}

static bool chatMode = false;

static void chatSend(const char *text)
{
    int r = kftChatSubmit(text);
    if (r == KFT_CHAT_OK) kftCliPrint("  [sending to RX ...]\r\n");
    else if (r == KFT_CHAT_NOLINK) kftCliPrint("  [not sent: link is not CONNECTED]\r\n");
    else if (r == KFT_CHAT_BUSY) kftCliPrint("  [not sent: previous message is still on its way, wait a moment]\r\n");
    else kftCliPrint("  [nothing to send]\r\n");
}

static void handleLine(char *s)
{
    char raw[48];
    strncpy(raw, s, sizeof(raw) - 1); raw[sizeof(raw) - 1] = 0;
    // chat mode: every line is a message, except lines starting with '/' which are normal commands
    if (chatMode)
    {
        if (!strcmp(raw, "chat off")) { chatMode = false; kftCliPrint("chat mode off (commands again)\r\n"); return; }
        if (raw[0] == '/')
        {
            if (!strcmp(raw, "/exit") || !strcmp(raw, "/q") || !strcmp(raw, "/chat off")) { chatMode = false; kftCliPrint("chat mode off (commands again)\r\n"); return; }
            handleCmd(raw + 1);
            return;
        }
        chatSend(raw);
        return;
    }
    if (!strncmp(raw, "say ", 4)) { chatSend(raw + 4); return; }
    if (!strcmp(raw, "chat") || !strcmp(raw, "chat on"))
    {
        chatMode = true;
        kftCliPrint("CHAT MODE with the receiver: type a message + Enter (max %d characters). /exit leaves, /status etc. run commands.\r\n", KFT_CHAT_MAX);
        return;
    }
    if (!strcmp(raw, "chat off")) { chatMode = false; kftCliPrint("chat mode off\r\n"); return; }
    handleCmd(s);
}

bool kftCliChatActive() { return chatMode; }

static void chatPoll()
{
    char msg[KFT_CHAT_MAX + 1];
    while (kftChatTakeIn(msg, sizeof(msg)))
    {
        kftCliPrint("\r\n[%lus] RX> %s\r\n> ", (unsigned long)(millis() / 1000), msg);
        if (linePos) kftUartQueue(line, linePos);   // redraw what you were typing
    }
    int e = kftChatTakeEvent();
    if (e == KFT_CHATEV_DELIVERED) kftCliPrint("\r\n  [delivered to RX]\r\n> ");
    else if (e == KFT_CHATEV_FAILED) kftCliPrint("\r\n  [NOT delivered: no answer from RX in 20 s]\r\n> ");
}

static void feedChar(int c, bool echo)
{
    if (streamOn)   // any key stops the live stream, so you never have to type "stream off" among the scrolling lines
    {
        streamOn = false;
        linePos = 0;
        kftCliPrint("\r\nstream off (key pressed)\r\n> ");
        return;
    }
    if (c == '\r' || c == '\n')
    {
        if (linePos > 0) { if (echo) kftUartQueue("\r\n", 2); line[linePos] = 0; linePos = 0; handleLine(line); kftCliPrint("> "); }
        else if (echo) kftCliPrint("\r\n> ");
    }
    else if (c == 8 || c == 127)
    {
        if (linePos > 0) { linePos--; if (echo) kftUartQueue("\b \b", 3); }
    }
    else if (linePos < sizeof(line) - 1 && c >= 32 && c < 127)
    {
        line[linePos++] = (char)c;
        if (echo) { char ch = (char)c; kftUartQueue(&ch, 1); }     // UART: the board echoes what you type
    }
}

void kftCliPoll()
{
    static bool lastDtr = false;
    bool dtr = SerialUSB.dtr();
    if (dtr && !lastDtr)
    {
        kftCliPrint("\r\nKFT T12 console ready (ELRS 3.5.0-kft) - type help\r\n");
        printBootLog();                                        // replay the start-up messages
        kftCliPrint("> ");
    }
    if (!dtr) txTail = txHead;                                 // drop stale output
    lastDtr = dtr;

    while (SerialUSB.available() > 0)
    {
        int c = SerialUSB.read();
        if (c < 0) break;
        if (c == 0xFD || c == 0xFE) mavUsbUntil = millis() + 5000;     // MAVLink start byte (never typed in a terminal)
        if (kftMavUsbActive()) { mavUsbByte((uint8_t)c); mavUsbUntil = millis() + 5000; }
        else feedChar(c, false);
    }
    int uc;
    while ((uc = kftUartRead()) >= 0)
    {
        kftUartNoteInput();
        feedChar(uc, true);
    }
    chatPoll();
    ringFlush();
    kftRadioPoll();
    kftUartPoll();
}

#else // built without USB CDC: no-op console

bool kftMavUsbActive() { return false; }
int kftMavUplinkTake(uint8_t *, int) { return 0; }
void kftMavUplinkClear() {}
int kftMavUplinkPending() { return 0; }
void kftMavDownlink(const uint8_t *, int) {}
void kftCliPrint(const char *, ...) {}
void kftCliBegin() {}
void kftCliPoll() {}
bool kftCliStreamEnabled() { return false; }
bool kftCliStreamRaw() { return false; }
bool kftCliChatActive() { return false; }

#endif
#endif

#endif // TARGET_TX
