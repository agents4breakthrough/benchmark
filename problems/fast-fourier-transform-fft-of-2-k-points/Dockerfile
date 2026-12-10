# Image for the fast-fourier-transform-fft-of-2-k-points verifier. Built and
# run ONLY on the VPS.
# Reference Machine v1: Debian 13, gcc -O3. Reference oracle = FFTW
# (libfftw3-dev, the best known world code for the DFT); the pinned package
# version is recorded in /opt/reference_commit.txt.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev libfftw3-dev ca-certificates \
    && dpkg-query -W -f='fftw3 ${Version}\n' libfftw3-double3 libfftw3-dev > /opt/reference_commit.txt \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/fft_oracle.cpp /opt/ref/fft_oracle.cpp

RUN g++ -O3 -o /opt/ref/ref_oracle /opt/ref/fft_oracle.cpp -lfftw3 -lm

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
