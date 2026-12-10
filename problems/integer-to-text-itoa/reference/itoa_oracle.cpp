// Correctness/timing oracle for integer-to-text-itoa.
// Recordman: std::to_chars for integers (libstdc++ of the system g++ on
// Debian 13; the gcc version is recorded in /opt/reference_commit.txt).
//
// Input contract: raw binary file of size/8 little-endian uint64 values.
// Each value is converted to its shortest decimal text with std::to_chars
// (exact, so the text is implementation-independent). The oracle prints the
// FNV-1a-64 checksum of the concatenated texts, each followed by '\n', as 16
// lowercase hex chars + newline. Small stdout on purpose: timing stays
// CPU-bound on the conversion itself.
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <charconv>
#include <system_error>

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
    uint64_t* vals = (uint64_t*)malloc(n ? n * 8 : 8);
    if (!vals) return 2;
    if (n && fread(vals, 8, n, f) != n) { fclose(f); return 2; }
    fclose(f);
    uint64_t h = 14695981039346656037ULL;
    char buf[32];
    for (size_t i = 0; i < n; i++) {
        auto res = std::to_chars(buf, buf + sizeof buf, vals[i]);
        if (res.ec != std::errc()) return 2;
        h = fnv_update(h, (const unsigned char*)buf, (size_t)(res.ptr - buf));
        h = fnv_update(h, (const unsigned char*)"\n", 1);
    }
    printf("%016llx\n", (unsigned long long)h);
    free(vals);
    return 0;
}
