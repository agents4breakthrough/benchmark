// Correctness oracle for memory-copy-memcpy: glibc memcpy semantics (the
// AVX-512 optimized memcpy of Debian 13). Copies the input file to stdout.
#include <cstdio>
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
int main(int argc, char** argv) {
    if (argc < 2) return 2;
    int fd = open(argv[1], O_RDONLY);
    if (fd < 0) return 2;
    struct stat st; fstat(fd, &st);
    size_t n = (size_t)st.st_size;
    const char* p = n ? (const char*)mmap(nullptr, n, PROT_READ, MAP_PRIVATE, fd, 0) : nullptr;
    if (n && p == MAP_FAILED) return 2;
    size_t off = 0;
    while (off < n) {
        ssize_t w = write(1, p + off, n - off);
        if (w <= 0) break;
        off += (size_t)w;
    }
    return 0;
}
