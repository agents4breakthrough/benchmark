// Correctness + timing oracle for fast-integer-array-sort: std::sort
// (introsort) from libstdc++, the system g++ of Debian 13 — the best known
// world code for general-purpose comparison sorting. Never a hand-written
// replacement algorithm.
//
// Input: text file, one unsigned 64-bit integer per line (empty lines ignored).
// Output: ONE line "<count> <sum mod 2^64 as 16 lowercase hex> <first> <last>"
// of the sorted array, so correctness is byte-comparable without dumping the
// whole sorted array.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    std::vector<uint64_t> v;
    std::vector<char> buf(1 << 20);
    uint64_t cur = 0;
    bool any = false;
    size_t r;
    while ((r = fread(buf.data(), 1, buf.size(), f)) > 0) {
        for (size_t i = 0; i < r; i++) {
            char c = buf[i];
            if (c >= '0' && c <= '9') {
                cur = cur * 10 + (uint64_t)(c - '0');
                any = true;
            } else if (any) {
                v.push_back(cur);
                cur = 0;
                any = false;
            }
        }
    }
    if (any) v.push_back(cur);
    fclose(f);

    std::sort(v.begin(), v.end());

    uint64_t s = 0;
    for (uint64_t x : v) s += x;
    printf("%zu %016llx %llu %llu\n", v.size(), (unsigned long long)s,
           v.empty() ? 0ULL : (unsigned long long)v.front(),
           v.empty() ? 0ULL : (unsigned long long)v.back());
    return 0;
}
