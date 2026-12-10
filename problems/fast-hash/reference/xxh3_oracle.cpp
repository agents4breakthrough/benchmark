// Correctness oracle for fast-hash: XXH3-64 in native C (libxxhash, Debian 13).
// Prints the 16-char lowercase hex digest + newline, like xxhash.xxh3_64_hexdigest.
#include <cstdio>
#include <cstdint>
#include <xxhash.h>
int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    XXH3_state_t* st = XXH3_createState();
    XXH3_64bits_reset(st);
    unsigned char buf[1 << 20];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) XXH3_64bits_update(st, buf, r);
    uint64_t h = XXH3_64bits_digest(st);
    printf("%016llx\n", (unsigned long long)h);
    return 0;
}
