// Correctness + timing oracle for edit-distance-levenshtein: edlib (Martin
// Sosic's bit-parallel Myers implementation, Debian 13 package libedlib-dev) —
// the recordman code for unit-cost Levenshtein distance. Never a hand-written
// replacement.
//
// Input: a corpus of fixed 2048-byte records (official corpus: 256 MiB, 131 072
// records). Each record is:
//   uint32 little-endian lenA
//   uint32 little-endian lenB
//   lenA bytes of A
//   lenB bytes of B
// followed by zero padding to 2048 bytes. Official records use lenA = lenB =
// 1020; the oracle reads lenA/lenB from the record, so any consistent size
// works. A trailing remainder shorter than one record is ignored.
// Output: one line, the FNV-1a-64 checksum (16 lowercase hex chars) of the
// per-record distances written as little-endian uint32 values.
#include <edlib.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define REC 2048

static uint64_t fnv_bytes(uint64_t h, const unsigned char *p, size_t n) {
    for (size_t i = 0; i < n; i++) {
        h ^= (uint64_t)p[i];
        h *= 1099511628211ULL;
    }
    return h;
}

static uint32_t rd32(const unsigned char *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    FILE *f = fopen(argv[1], "rb");
    if (!f) return 2;
    if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return 2; }
    long n = ftell(f);
    if (n < 0) { fclose(f); return 2; }
    if (fseek(f, 0, SEEK_SET) != 0) { fclose(f); return 2; }
    unsigned char *buf = (unsigned char *)malloc((size_t)n ? (size_t)n : 1);
    if (!buf) { fclose(f); return 2; }
    if (n > 0 && fread(buf, 1, (size_t)n, f) != (size_t)n) { fclose(f); free(buf); return 2; }
    fclose(f);

    uint64_t h = 1469598103934665603ULL;  // FNV-1a-64 offset basis
    long records = n / REC;
    for (long r = 0; r < records; r++) {
        const unsigned char *rec = buf + (long)r * REC;
        uint32_t la = rd32(rec);
        uint32_t lb = rd32(rec + 4);
        if ((uint64_t)la + (uint64_t)lb + 8ULL > (uint64_t)REC) {
            free(buf);
            fprintf(stderr, "corrupt record %ld: lenA=%u lenB=%u\n", r, la, lb);
            return 2;
        }
        const unsigned char *a = rec + 8;
        const unsigned char *b = rec + 8 + la;
        EdlibAlignResult res = edlibAlign((const char *)a, (int)la, (const char *)b, (int)lb,
                                          edlibNewAlignConfig(-1, EDLIB_MODE_NW, EDLIB_TASK_DISTANCE, NULL, 0));
        if (res.status != EDLIB_STATUS_OK) {
            free(buf);
            return 2;
        }
        uint32_t d = (uint32_t)res.editDistance;
        unsigned char v[4] = {(unsigned char)(d & 0xff), (unsigned char)((d >> 8) & 0xff),
                              (unsigned char)((d >> 16) & 0xff), (unsigned char)((d >> 24) & 0xff)};
        h = fnv_bytes(h, v, 4);
        edlibFreeAlignResult(res);
    }
    free(buf);
    printf("%016llx\n", (unsigned long long)h);
    return 0;
}
