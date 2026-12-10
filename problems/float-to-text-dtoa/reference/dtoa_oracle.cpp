// Correctness/timing oracle for float-to-text-dtoa.
// Recordman: Ryu (official repo github.com/ulfjack/ryu, pinned tag v2.0,
// cloned and compiled at image build time; commit in /opt/reference_commit.txt).
//
// Input contract: raw binary file of size/8 little-endian float64 values
// (finite). Each value is formatted with ryu's d2s (shortest round-trip
// decimal, e.g. "1.23E4"). The oracle prints the FNV-1a-64 checksum of the
// concatenated texts, each followed by '\n', as 16 lowercase hex chars +
// newline. Shortest round-trip text is unique per double, so the checksum is
// exact; stdout stays tiny so timing stays CPU-bound on the conversion.
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>

#include "ryu.h"  // Ryu official API (extern "C"): int d2s_buffered_n(double, char*)

static uint64_t fnv_update(uint64_t h, const unsigned char* p, size_t n) {
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; }
    return h;
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);
    size_t n = (size_t)sz / 8;
    double* vals = (double*)malloc(n ? n * 8 : 8);
    if (!vals) return 2;
    if (n && fread(vals, 8, n, f) != n) { fclose(f); return 2; }
    fclose(f);
    uint64_t h = 14695981039346656037ULL;
    char buf[64];
    for (size_t i = 0; i < n; i++) {
        int len = d2s_buffered_n(vals[i], buf);
        if (len <= 0) return 2;
        h = fnv_update(h, (const unsigned char*)buf, (size_t)len);
        h = fnv_update(h, (const unsigned char*)"\n", 1);
    }
    printf("%016llx\n", (unsigned long long)h);
    free(vals);
    return 0;
}
