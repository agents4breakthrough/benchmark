// Correctness oracle for regular-expression-search: RE2 (Google), the best
// known world code for regex search. Prints the byte offset of the START of
// every non-overlapping match, one per line, ascending — same semantics as
// `rg -b -o -e <pattern>` (leftmost, non-overlapping).
#include <cstdio>
#include <cstdint>
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include "re2/re2.h"
int main(int argc, char** argv) {
    if (argc < 3) return 2;
    RE2 re(argv[1]);
    if (!re.ok()) return 2;
    int fd = open(argv[2], O_RDONLY);
    if (fd < 0) return 2;
    struct stat st; fstat(fd, &st);
    size_t n = (size_t)st.st_size;
    const char* p = n ? (const char*)mmap(nullptr, n, PROT_READ, MAP_PRIVATE, fd, 0) : nullptr;
    if (n && p == MAP_FAILED) return 2;
    re2::StringPiece input(p, n);
    re2::StringPiece m;
    size_t pos = 0;
    while (pos < n) {
        if (!re.Match(input, pos, n, RE2::UNANCHORED, &m, 1)) break;
        size_t start = (size_t)(m.data() - p);
        printf("%zu\n", start);
        pos = start + (m.size() > 0 ? m.size() : 1);  // non-overlapping; skip empty match
    }
    return 0;
}
