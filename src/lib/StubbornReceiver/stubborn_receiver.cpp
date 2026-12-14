#include <cstdint>
#include <algorithm>
#include <cstring>
#include "stubborn_receiver.h"

StubbornReceiver::StubbornReceiver()
{
    ResetState();
    data = nullptr;
    length = 0;
}

void StubbornReceiver::setMaxPackageIndex(uint8_t maxPackageIndex)
{
    if (this->maxPackageIndex != maxPackageIndex)
    {
        this->maxPackageIndex = maxPackageIndex;
        ResetState();
    }
}

void StubbornReceiver::ResetState()
{
    currentPackage = 1;
    currentOffset = 0;
    telemetryConfirm = false;
}

bool StubbornReceiver::GetCurrentConfirm()
{
    return telemetryConfirm;
}

void StubbornReceiver::SetDataToReceive(uint8_t* dataToReceive, uint8_t maxLength)
{
    length = maxLength;
    data = dataToReceive;
    currentPackage = 1;
    currentOffset = 0;
    finishedData = false;
}

void StubbornReceiver::ReceiveData(uint8_t const packageIndex, uint8_t const * const receiveData, uint8_t dataLen)
{
    // Resync
    if (packageIndex == maxPackageIndex)
    {
        telemetryConfirm = !telemetryConfirm;
        currentPackage = 1;
        currentOffset = 0;
        finishedData = false;
        return;
    }

    if (finishedData)
    {
        return;
    }

    bool acceptData = false;
    // If this is the last package, accept as being complete
    if (packageIndex == 0 && currentPackage > 1)
    {
        // PackageIndex 0 (the final packet) can also contain data
        acceptData = true;
        finishedData = true;
    }
    // If this package is the expected index, accept and advance index
    else if (packageIndex == currentPackage)
    {
        acceptData = true;
    }
    // If this is the first package from the sender, and we're mid-receive
    // assume the sender has restarted without resync or is freshly booted
    // skip the resync process entirely and just pretend this is a fresh boot too
    else if (packageIndex == 1 && currentPackage > 1)
    {
        // KFT Update 48: currentPackage == 2 means piece 1 was accepted a moment ago and this is the same piece again (the
        // sender did not see our confirm in time).  Upstream reset here, which also reset telemetryConfirm to false: for every
        // second package the confirm then pointed the wrong way, the sender waited ~60 packets, gave up (RESYNC) and the whole
        // package (about 4 parameters) was lost.  Our confirm already says "got piece 1": keep everything and ignore it.
        // Only when the bytes are identical; a different piece 1 is a real restart of the sender (upstream behaviour).
        if (currentPackage == 2 && currentOffset > 0 && dataLen >= currentOffset && memcmp(data, receiveData, currentOffset) == 0)
            return;
        ResetState();
        acceptData = true;
    }

    if (acceptData)
    {
        uint8_t len = std::min((uint8_t)(length - currentOffset), dataLen);
        memcpy(&data[currentOffset], receiveData, len);
        currentPackage++;
        currentOffset += len;
        telemetryConfirm = !telemetryConfirm;
    }
}

bool StubbornReceiver::HasFinishedData()
{
    return finishedData;
}

void StubbornReceiver::Unlock()
{
    if (finishedData)
    {
        currentPackage = 1;
        currentOffset = 0;
        finishedData = false;
    }
}
