# Image for the fast-integer-array-sort verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, g++ with fixed flags (-O3).
# Reference oracle = std::sort (introsort) of libstdc++, i.e. the system g++ of
# debian:13-slim itself — the best known world code for general-purpose sorting.
# The exact toolchain is pinned in /opt/reference_commit.txt (gcc/libstdc++ versions).
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN { echo "recordman: std::sort (introsort) from libstdc++ (system g++ of debian:13-slim)"; \
      echo -n "gcc "; gcc -dumpfullversion; \
      echo -n "g++ "; g++ -dumpfullversion; \
      echo -n "libstdc++6 "; dpkg-query -W -f='${Version}' libstdc++6; echo; \
    } > /opt/reference_commit.txt

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/sort_oracle.cpp /opt/ref/sort_oracle.cpp

RUN g++ -O3 -o /opt/ref/ref_oracle /opt/ref/sort_oracle.cpp

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
