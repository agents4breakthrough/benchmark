// Correctness/timing oracle for fast-fourier-transform-fft-of-2-k-points.
// Recordman: FFTW (apt libfftw3-dev on Debian 13), the best known world code
// for the discrete Fourier transform.
//
// Input contract: raw binary file of n = size/16 interleaved (re, im) float64
// pairs (little-endian) = n complex points. The oracle computes the forward,
// unnormalized DFT with fftw_plan_dft_1d(..., FFTW_FORWARD, FFTW_ESTIMATE)
// (ESTIMATE keeps planning deterministic) and prints one line with %.6g:
//   <sum of |X_k|^2> <max of |X_k|^2>
// The 6-significant-digit rounding makes the checksum robust to floating
// point summation order while still pinning the transform. Small stdout on
// purpose: timing stays CPU-bound.
#include <fftw3.h>
#include <cstdio>
#include <cstdint>
#include <cstdlib>

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);
    size_t n = (size_t)sz / 16;  // complex doubles (fftw_complex = 2 doubles)
    if (n == 0) { fclose(f); printf("0 0\n"); return 0; }
    fftw_complex* in = (fftw_complex*)fftw_malloc(sizeof(fftw_complex) * n);
    fftw_complex* out = (fftw_complex*)fftw_malloc(sizeof(fftw_complex) * n);
    if (!in || !out) return 2;
    if (fread(in, sizeof(fftw_complex), n, f) != n) { fclose(f); return 2; }
    fclose(f);
    fftw_plan p = fftw_plan_dft_1d((int)n, in, out, FFTW_FORWARD, FFTW_ESTIMATE);
    if (!p) return 2;
    fftw_execute(p);
    double s = 0.0, mx = 0.0;
    for (size_t k = 0; k < n; k++) {
        double re = out[k][0], im = out[k][1];
        double m = re * re + im * im;
        s += m;
        if (m > mx) mx = m;
    }
    printf("%.6g %.6g\n", s, mx);
    fftw_destroy_plan(p);
    fftw_free(in);
    fftw_free(out);
    return 0;
}
