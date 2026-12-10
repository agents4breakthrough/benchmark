# Image for the float-to-text-dtoa verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, g++ -O3. Reference oracle = Ryu (official
# repo github.com/ulfjack/ryu, the best known world code for shortest
# float-to-text), cloned PINNED on tag v2.0 at image build time on the VPS;
# `git rev-parse HEAD` is written to /opt/reference_commit.txt. Ryu's core is
# C99 (ryu/d2s.c + ryu/generic_128.c), compiled with gcc and linked into the
# C++ oracle, which only calls ryu's official d2s API.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 --branch v2.0 https://github.com/ulfjack/ryu /opt/ryu \
 && git -C /opt/ryu rev-parse HEAD > /opt/reference_commit.txt \
 && gcc -O3 -c /opt/ryu/ryu/d2s.c -o /tmp/ryu_d2s.o -I/opt/ryu \
 && gcc -O3 -c /opt/ryu/ryu/generic_128.c -o /tmp/ryu_generic_128.o -I/opt/ryu

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/dtoa_oracle.cpp /opt/ref/dtoa_oracle.cpp

RUN g++ -O3 -std=c++17 -I/opt/ryu/ryu -o /opt/ref/ref_oracle /opt/ref/dtoa_oracle.cpp \
    /tmp/ryu_d2s.o /tmp/ryu_generic_128.o

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
