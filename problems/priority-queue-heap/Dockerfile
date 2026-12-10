# Image for the priority-queue-heap verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, g++ with fixed flags (-O3).
# Reference oracle = std::priority_queue (binary heap) of libstdc++, i.e. the
# system g++ of debian:13-slim itself — the best known world code for a
# general-purpose priority queue. Exact toolchain pinned in
# /opt/reference_commit.txt (gcc/libstdc++ versions).
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN { echo "recordman: std::priority_queue (binary heap) from libstdc++ (system g++ of debian:13-slim)"; \
      echo -n "gcc "; gcc -dumpfullversion; \
      echo -n "g++ "; g++ -dumpfullversion; \
      echo -n "libstdc++6 "; dpkg-query -W -f='${Version}' libstdc++6; echo; \
    } > /opt/reference_commit.txt

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/heap_oracle.cpp /opt/ref/heap_oracle.cpp

RUN g++ -O3 -o /opt/ref/ref_oracle /opt/ref/heap_oracle.cpp

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
