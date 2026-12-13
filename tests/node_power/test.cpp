#include <cassert>
#include <cstring>
#include "../../firmware/vaporgrow/battery.h"

int main() {
    char report[256];
    battery::begin();
    battery::appendReport(report, sizeof report, false);
    assert(!*report);
    Wire.regs[0xfe] = 0x5449;
    Wire.regs[0xff] = 0x2270;
    Wire.regs[6] = 8;
    Wire.regs[2] = 3352;
    Wire.regs[1] = uint16_t(-20);
    battery::begin();
    battery::appendReport(report, sizeof report, false);
    assert(strstr(report, "wifi_connected") && !strstr(report, "sleep_entry"));
    assert(strstr(report, "-25.00"));
    battery::armSleep(287000);
    assert(Wire.regs[0] == 0x6ffb);
    Wire.regs[1] = 22;
    battery::appendReport(report, sizeof report, true);
    assert(strstr(report, "sleep_entry") && strstr(report, "wifi_connected"));
    assert(strstr(report, "27.50") && Wire.regs[0] == 0x6723);
    puts(report);
    battery::armSleep(287000);
    Wire.regs[0] = 0x6127; // monitor reset during sleep
    battery::appendReport(report, sizeof report, true);
    assert(!strstr(report, "sleep_entry"));
    Wire.regs[2] = 9000;
    battery::appendReport(report, sizeof report, true);
    assert(!*report);
    Wire.regs[2] = 3352;
    Wire.regs[6] = 0;
    battery::appendReport(report, sizeof report, true);
    assert(!*report);
    Wire.offline = true;
    battery::armSleep(287000);
    assert(!battery::pendingSleepMs);
}
