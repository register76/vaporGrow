#pragma once
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#define RTC_DATA_ATTR
inline unsigned long millis() { return 11000; }
inline void delay(unsigned) {}
struct { void println(const char*) {} } Serial;
struct FakeWire {
    uint16_t regs[256] = {};
    unsigned pos, reg;
    bool offline = false;
    void beginTransmission(int) { pos = 0; }
    void write(uint8_t x) {
        if (pos == 0) reg = x;
        if (pos == 1) regs[reg] = x << 8;
        if (pos == 2) regs[reg] |= x;
        pos++;
    }
    int endTransmission(bool = true) { return offline; }
    int requestFrom(int, size_t) { pos = 0; return 2; }
    int read() { return pos++ ? regs[reg] & 255 : regs[reg] >> 8; }
} Wire;
