// KFT: keep MAVFTP (MAVLink file transfer) off the radio link.
// Mission Planner downloads all parameters as one file over MAVFTP when the flight controller says it can (AUTOPILOT_VERSION,
// capability bit FTP).  The file arrives in 250-byte bursts, which a 600 byte/s telemetry link cannot carry, so the download
// timed out.  Two measures, both only touching the small amount of traffic that is MAVFTP related:
//   1. ftpStripCap : AUTOPILOT_VERSION (148) from the flight controller is forwarded with the FTP capability bit cleared (CRC redone)
//   2. ftpNak      : a FILE_TRANSFER_PROTOCOL (110) request from Mission Planner is answered here with a NAK and not forwarded
// Mission Planner then uses the normal parameter list, which the receiver already paces over the radio.
// No hardware dependency: compiled on a PC for tools/ftp_selftest.py as well.
#ifndef KFT_MAV_FTP_H
#define KFT_MAV_FTP_H
#include <stdint.h>
#include <string.h>
#include "KftMavPack.h"

namespace kftftp {

static const uint8_t CRC_EXTRA_AUTOPILOT_VERSION = 178;   // msg 148
static const uint8_t CRC_EXTRA_FTP = 84;                  // msg 110
static const uint8_t CAP_FTP = 32;                        // MAV_PROTOCOL_CAPABILITY_FTP

// Copies frame f (n bytes) to out, clears the FTP bit of an AUTOPILOT_VERSION and redoes the CRC.  Returns false (out unchanged
// meaning: use the original) when the frame is not an unsigned AUTOPILOT_VERSION or has no capabilities byte.
static inline bool stripCap(const uint8_t *f, uint16_t n, uint8_t *out)
{
    bool v2 = (f[0] == 0xFD);
    uint16_t hdr = v2 ? 10 : 6;
    if (n < hdr + 2) return false;
    uint32_t id = v2 ? (uint32_t)(f[7] | (f[8] << 8) | (f[9] << 16)) : f[5];
    if (id != 148 || f[1] < 1) return false;
    if (v2 && (f[2] & 1)) return false;                    // signed
    if (n != (uint16_t)(hdr + f[1] + 2)) return false;
    memcpy(out, f, n);
    out[hdr] &= (uint8_t)~CAP_FTP;
    uint16_t crc = 0xFFFF;
    for (uint16_t i = 1; i < (uint16_t)(hdr + f[1]); i++) crc = kftpk::x25(crc, out[i]);
    crc = kftpk::x25(crc, CRC_EXTRA_AUTOPILOT_VERSION);
    out[n - 2] = (uint8_t)(crc & 0xFF);
    out[n - 1] = (uint8_t)(crc >> 8);
    return true;
}

// NAK for the FILE_TRANSFER_PROTOCOL request req (MAVLink 2 or 1).  The reply looks like it comes from the flight controller
// (fcSys/fcComp) and goes to whoever asked.  Returns the frame length (about 28 bytes), 0 = not a usable request.
static inline uint16_t buildNak(const uint8_t *req, uint16_t n, uint8_t fcSys, uint8_t fcComp, uint8_t seq, uint8_t *out)
{
    bool v2 = (req[0] == 0xFD);
    uint16_t hdr = v2 ? 10 : 6;
    if (n < hdr + 2 + 3 + 12) return 0;
    uint32_t id = v2 ? (uint32_t)(req[7] | (req[8] << 8) | (req[9] << 16)) : req[5];
    if (id != 110) return 0;
    uint8_t srcSys = v2 ? req[5] : req[3], srcComp = v2 ? req[6] : req[4];
    const uint8_t *p = req + hdr;                          // target_network, target_system, target_component, payload[251]
    uint16_t plen = req[1];
    if (plen < 3 + 12) return 0;
    const uint8_t *ft = p + 3;
    uint8_t opcode = ft[3];
    if (opcode == 129 || opcode == 128) return 0;          // never answer an ACK/NAK
    uint16_t rseq = (uint16_t)(ft[0] | (ft[1] << 8));
    uint8_t pl[3 + 12 + 1];
    memset(pl, 0, sizeof(pl));
    pl[0] = 0; pl[1] = srcSys; pl[2] = srcComp;
    uint16_t nseq = (uint16_t)(rseq + 1);
    pl[3] = (uint8_t)(nseq & 0xFF); pl[4] = (uint8_t)(nseq >> 8);
    pl[5] = ft[2];                                         // session
    pl[6] = 129;                                           // NAK
    pl[7] = 1;                                             // size of data
    pl[8] = opcode;                                        // req_opcode
    pl[9] = 0;                                             // burst_complete
    pl[10] = 0;                                            // padding
    // offset (4 bytes) = 0 at pl[11..14]
    pl[15] = 1;                                            // error code: Fail
    return kftpk::buildFrame(out, !v2, seq, fcSys, fcComp, 110, pl, (uint8_t)sizeof(pl), CRC_EXTRA_FTP);
}

// STATUSTEXT (id 253) with a short text (<= 49 characters), shown in Mission Planner's Messages tab.  Returns the frame length.
static inline uint16_t buildStatusText(uint8_t *out, bool v1, uint8_t seq, uint8_t sys, uint8_t comp, const char *text)
{
    uint8_t pl[51];
    memset(pl, 0, sizeof(pl));
    pl[0] = 6;                                             // MAV_SEVERITY_INFO
    for (int i = 0; i < 49 && text[i]; i++) pl[1 + i] = (uint8_t)text[i];
    return kftpk::buildFrame(out, v1, seq, sys, comp, 253, pl, 51, 83);
}

}  // namespace kftftp
#endif
