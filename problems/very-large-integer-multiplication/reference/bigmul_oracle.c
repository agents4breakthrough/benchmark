// Correctness + timing oracle for very-large-integer-multiplication: GMP
// mpz_mul (Schönhage-Strassen FFT multiplication) from the official GMP (apt
// libgmp-dev on Debian 13) — the recordman big-integer multiplication. Never a
// hand-written replacement multiplication.
//
// Input: text file with two hexadecimal integers, one per line (no 0x prefix).
// Output: ONE line "<first 32 hex chars of the product's lowercase hex
// representation (fewer if the product is shorter)> <bit length of product>",
// so correctness is byte-comparable without printing the whole (huge) product.
#include <gmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    static char buf[1 << 26];  // 64 MiB: far above the benchmark corpus size
    size_t n = fread(buf, 1, sizeof buf, f);
    fclose(f);
    char* nl = (char*)memchr(buf, '\n', n);
    if (!nl) return 2;
    *nl = '\0';
    char* b = nl + 1;
    size_t blen = n - (size_t)(b - buf);
    while (blen > 0 && (b[blen - 1] == '\n' || b[blen - 1] == '\r')) blen--;
    b[blen] = '\0';

    mpz_t x, y, p;
    mpz_init(x);
    mpz_init(y);
    mpz_init(p);
    if (mpz_set_str(x, buf, 16) != 0) return 2;
    if (mpz_set_str(y, b, 16) != 0) return 2;
    mpz_mul(p, x, y);
    char* s = mpz_get_str(NULL, 16, p);
    printf("%.32s %zu\n", s, mpz_sizeinbase(p, 2));
    mpz_clear(x);
    mpz_clear(y);
    mpz_clear(p);
    return 0;
}
