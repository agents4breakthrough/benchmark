# Image for the large-matrix-transpose verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, python3 + apt python3-numpy. Reference
# oracle = numpy.T (the best known world code for transposing a large matrix);
# the pinned package version is recorded in /opt/reference_commit.txt. No
# compilation: the oracle is the python script below.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-numpy ca-certificates \
    && dpkg-query -W -f='numpy ${Version}\n' python3-numpy > /opt/reference_commit.txt \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/ref_transpose.py /opt/verifier/ref_transpose.py

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
