// Correctness + timing oracle for suffix-array-construction: libdivsufsort
// (Yuta Mori's divsufsort, the reference implementation of the SA-IS family on
// Debian 13, package libdivsufsort-dev) — the recordman suffix-array builder.
// Never a hand-written replacement.
//
// Input: a raw text file (the official corpus is a 64 MiB DNA text).
// Output: one line, the FNV-1a-64 checksum (16 lowercase hex chars) of the
// suffix array SA[0..n-1] written as n little-endian uint32 values.
//
// The checksum forces the whole array to be materialized: a solution that only
// claims a value without building the array cannot produce it.
#include <divsufsort.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static uint64_t fnv_bytes(uint64_t h, const unsigned char *p, size_t n) {
    for (size_t i = 0; i < n; i++) {
        h ^= (uint64_t)p[i];
        h *= 1099511628211ULL;
    }
    return h;
}

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    FILE *f = fopen(argv[1], "rb");
    if (!f) return 2;
    if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return 2; }
    long n = ftell(f);
    if (n < 0) { fclose(f); return 2; }
    if (fseek(f, 0, SEEK_SET) != 0) { fclose(f); return 2; }
    unsigned char *text = (unsigned char *)malloc((size_t)n ? (size_t)n : 1);
    if (!text) { fclose(f); return 2; }
    if (n > 0 && fread(text, 1, (size_t)n, f) != (size_t)n) { fclose(f); free(text); return 2; }
    fclose(f);

    uint64_t h = 1469598103934665603ULL;  // FNV-1a-64 offset basis
    if (n > 0) {
        saidx_t *sa = (saidx_t *)malloc((size_t)n * sizeof(saidx_t));
        if (!sa) { free(text); return 2; }
        if (divsufsort(text, sa, (saidx_t)n) != 0) { free(sa); free(text); return 2; }
        unsigned char buf[4];
        for (long i = 0; i < n; i++) {
            uint32_t v = (uint32_t)sa[i];
            buf[0] = (unsigned char)(v & 0xff);
            buf[1] = (unsigned char)((v >> 8) & 0xff);
            buf[2] = (unsigned char)((v >> 16) & 0xff);
            buf[3] = (unsigned char)((v >> 24) & 0xff);
            h = fnv_bytes(h, buf, 4);
        }
        free(sa);
    }
    free(text);
    printf("%016llx\n", (unsigned long long)h);
    return 0;
}
