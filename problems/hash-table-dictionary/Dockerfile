# Image for the hash-table-dictionary verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, g++ with fixed flags (-O3).
# Reference oracle = absl::flat_hash_map (Google SwissTable), official
# abseil-cpp via apt libabsl-dev on Debian 13 — the best known world code for
# open-addressing hash tables. Exact versions pinned in /opt/reference_commit.txt.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev libabsl-dev pkg-config ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN { echo "recordman: absl::flat_hash_map (Google SwissTable), abseil-cpp apt libabsl-dev on debian:13-slim"; \
      echo -n "libabsl-dev "; dpkg-query -W -f='${Version}' libabsl-dev; echo; \
      echo -n "gcc "; gcc -dumpfullversion; \
      echo -n "libstdc++6 "; dpkg-query -W -f='${Version}' libstdc++6; echo; \
    } > /opt/reference_commit.txt

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/hash_oracle.cpp /opt/ref/hash_oracle.cpp

RUN g++ -O3 -std=c++17 -o /opt/ref/ref_oracle /opt/ref/hash_oracle.cpp \
      $(pkg-config --cflags --libs absl_flat_hash_map 2>/dev/null \
        || echo '-labsl_raw_hash_set -labsl_hash -labsl_city -labsl_low_level_hash -labsl_base -labsl_int128 -labsl_strings -labsl_bad_optional_access -labsl_throw_delegate -labsl_spinlock_wait')

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
