// Correctness + timing oracle for general-purpose-memory-allocator: mimalloc
// (Microsoft, official repo, apt libmimalloc-dev on Debian 13) — the best
// known world code general-purpose allocator. Never a hand-written replacement
// allocator.
//
// Input: ops file, one op per line (empty lines ignored):
//   'a <size>'  allocate <size> bytes as allocation id n (ids are 0,1,2,...
//               in order of 'a' ops); fill block[j] = (j*131 + id*7) & 0xFF;
//               print the FNV-1a-64 checksum of the block as 16 lowercase hex
//               digits (or FAIL if the allocation is impossible)
//   'f <id>'    free allocation id (prints nothing)
#include <mimalloc.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    size_t cap = 1 << 16, n = 0;
    void** ptrs = (void**)malloc(cap * sizeof(void*));
    if (!ptrs) return 2;
    char line[256];
    uint64_t id = 0;
    while (fgets(line, sizeof line, f)) {
        if (line[0] == '\n' || line[0] == '\0') continue;  // skip empty lines
        if (line[0] == 'a') {
            unsigned long long sz = strtoull(line + 1, 0, 10);
            if (n == cap) {
                cap *= 2;
                ptrs = (void**)realloc(ptrs, cap * sizeof(void*));
                if (!ptrs) return 2;
            }
            uint8_t* p = (uint8_t*)mi_malloc(sz ? (size_t)sz : 1);
            if (!p) {
                fputs("FAIL\n", stdout);
                ptrs[n++] = 0;
                id++;
                continue;
            }
            uint64_t h = 1469598103934665603ULL;  // FNV-1a 64
            for (unsigned long long j = 0; j < sz; j++) {
                uint8_t b = (uint8_t)((j * 131 + id * 7) & 0xFF);
                p[j] = b;
                h ^= b;
                h *= 1099511628211ULL;
            }
            printf("%016llx\n", (unsigned long long)h);
            ptrs[n++] = p;
            id++;
        } else if (line[0] == 'f') {
            unsigned long long fid = strtoull(line + 1, 0, 10);
            if (fid < n && ptrs[fid]) {
                mi_free(ptrs[fid]);
                ptrs[fid] = 0;
            }
        }
    }
    fclose(f);
    return 0;
}
