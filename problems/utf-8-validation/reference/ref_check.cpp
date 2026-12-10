// Correctness + timing oracle for utf-8-validation: the best known world code
// (simdutf, cloned pinned in the image) — NOT a stdlib fallback.
// Prints exactly `valid` or `invalid` for the file given as argument.
#include <cstdio>
#include <cstdint>
#include <span>
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include "simdutf.h"
int main(int argc, char** argv) {
    if (argc < 2) return 2;
    int fd = open(argv[1], O_RDONLY);
    if (fd < 0) return 2;
    struct stat st; fstat(fd, &st);
    size_t n = (size_t)st.st_size;
    const uint8_t* p = n ? (const uint8_t*)mmap(nullptr, n, PROT_READ, MAP_PRIVATE, fd, 0) : nullptr;
    if (n && p == MAP_FAILED) { fprintf(stderr, "mmap failed\n"); return 2; }
    bool ok = simdutf::validate_utf8(std::span<const uint8_t>(p, n));
    puts(ok ? "valid" : "invalid");
    return 0;
}
