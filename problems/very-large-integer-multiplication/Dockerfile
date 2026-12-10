# Image for the very-large-integer-multiplication verifier. Built and run ONLY
# on the VPS. Reference Machine v1: Debian 13, gcc with fixed flags (-O3).
# Reference oracle = GMP mpz_mul (Schönhage-Strassen FFT multiplication,
# official GMP, apt libgmp-dev on Debian 13) — the recordman big-integer
# multiplication. Exact versions pinned in /opt/reference_commit.txt.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev libgmp-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN { echo "recordman: GMP mpz_mul (Schönhage-Strassen), apt libgmp-dev on debian:13-slim"; \
      echo -n "libgmp-dev "; dpkg-query -W -f='${Version}' libgmp-dev; echo; \
      echo -n "libgmp10 "; dpkg-query -W -f='${Version}' libgmp10; echo; \
      echo -n "gcc "; gcc -dumpfullversion; \
    } > /opt/reference_commit.txt

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/bigmul_oracle.c /opt/ref/bigmul_oracle.c

RUN gcc -O3 -o /opt/ref/ref_oracle /opt/ref/bigmul_oracle.c -lgmp

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
