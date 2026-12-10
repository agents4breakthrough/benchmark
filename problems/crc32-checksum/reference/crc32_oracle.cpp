// Correctness oracle for crc32-checksum: zlib's crc32 (uses the SSE4.2
// hardware implementation on x86). Prints 8 lowercase hex digits + newline.
#include <cstdio>
#include <cstdint>
#include <zlib.h>
int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    uint32_t crc = crc32(0L, Z_NULL, 0);
    unsigned char buf[1 << 20];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) crc = crc32(crc, buf, r);
    printf("%08x\n", crc);
    return 0;
}
