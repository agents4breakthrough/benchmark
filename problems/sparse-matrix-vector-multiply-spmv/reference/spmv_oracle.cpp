// Correctness/timing oracle for sparse-matrix-vector-multiply-spmv.
// Recordman: CSparse (SuiteSparse, Tim Davis) via apt libsuitesparse-dev on
// Debian 13 - header <suitesparse/cs.h>, library -lcxsparse.
//
// Input contract: one MatrixMarket coordinate file (banner line, '%' comment
// lines, size line "M N NNZ", then NNZ lines "row col value" with 0-based
// indices). The oracle loads the triplets with cs_entry, compresses with
// cs_compress and computes y = A*x with cs_gaxpy, using the deterministic
// vector x[j] = (((uint32_t)(j*2654435761u) >> 8) / 2^24) * 2 - 1  (in [-1, 1)).
// It prints the FNV-1a-64 checksum of the 8-byte little-endian int64
// quantization llround(y[i] * 1e6) of every y[i] in row order, as 16 lowercase
// hex chars + newline. Quantization makes the checksum robust to floating
// point summation order; stdout stays tiny so timing stays CPU-bound.
#include <suitesparse/cs.h>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cmath>

static uint64_t fnv_update(uint64_t h, const unsigned char* p, size_t n) {
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; }
    return h;
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    char line[1024];
    if (!fgets(line, sizeof line, f)) return 2;  // banner "%%MatrixMarket ..."
    int M, N;
    long long nnz;
    for (;;) {
        if (!fgets(line, sizeof line, f)) return 2;
        if (line[0] != '%') break;  // skip comment lines
    }
    if (sscanf(line, "%d %d %lld", &M, &N, &nnz) != 3) return 2;
    if (M <= 0 || N <= 0 || nnz < 0) return 2;

    cs* T = cs_spalloc(M, N, (int32_t)nnz, 1, 1);  // triplet form
    if (!T) return 2;
    for (long long k = 0; k < nnz; k++) {
        int r, c;
        double v;
        if (fscanf(f, "%d %d %lf", &r, &c, &v) != 3) { cs_spfree(T); return 2; }
        if (!cs_entry(T, (int32_t)r, (int32_t)c, v)) { cs_spfree(T); return 2; }
    }
    fclose(f);
    cs* A = cs_compress(T);
    cs_spfree(T);
    if (!A) return 2;

    double* x = (double*)malloc(sizeof(double) * (size_t)N);
    double* y = (double*)calloc((size_t)M, sizeof(double));
    if (!x || !y) return 2;
    for (int j = 0; j < N; j++) {
        uint32_t h = (uint32_t)j * 2654435761u;
        x[j] = ((double)((h >> 8) & 0xFFFFFFu) / 16777216.0) * 2.0 - 1.0;
    }
    if (cs_gaxpy(A, x, y) != 1) return 2;  // y += A*x

    uint64_t hsh = 14695981039346656037ULL;
    for (int i = 0; i < M; i++) {
        int64_t q = (int64_t)llround(y[i] * 1e6);
        unsigned char b[8];
        for (int k = 0; k < 8; k++) b[k] = (unsigned char)(((uint64_t)q >> (8 * k)) & 0xFF);
        hsh = fnv_update(hsh, b, 8);
    }
    printf("%016llx\n", (unsigned long long)hsh);
    cs_spfree(A);
    free(x);
    free(y);
    return 0;
}
