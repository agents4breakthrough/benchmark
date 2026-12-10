// Correctness/timing oracle for dna-sequence-alignment.
// Recordman: minimap2 (official repo github.com/lh3/minimap2, pinned release
// built at image build time as /opt/minimap2/minimap2).
//
// Input contract: one FASTQ file whose FIRST record is the reference genome,
// all remaining records are the reads. The wrapper splits the file, runs
//   minimap2 -x sr -t 1 ref.fa reads.fq   (PAF on stdout, single-threaded so
//                                          the output is deterministic)
// and prints the FNV-1a-64 checksum of the PAF output bytes as 16 lowercase
// hex chars + newline. Small stdout on purpose: timing stays CPU-bound.
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <string>

static uint64_t fnv_update(uint64_t h, const unsigned char* p, size_t n) {
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; }
    return h;
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* in = fopen(argv[1], "rb");
    if (!in) return 2;
    std::string data;
    unsigned char buf[1 << 20];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, in)) > 0) data.append((const char*)buf, r);
    fclose(in);

    // First FASTQ record (4 lines) = reference -> FASTA.
    size_t pos = 0;
    auto nextline = [&](std::string& out) -> bool {
        size_t e = data.find('\n', pos);
        if (e == std::string::npos) return false;
        out = data.substr(pos, e - pos);
        pos = e + 1;
        return true;
    };
    std::string h, s, p, q;
    if (!nextline(h) || !nextline(s) || !nextline(p) || !nextline(q)) return 2;

    FILE* ref = fopen("/tmp/a4b_ref.fa", "wb");
    FILE* rd = fopen("/tmp/a4b_reads.fq", "wb");
    if (!ref || !rd) return 2;
    fprintf(ref, ">ref\n%s\n", s.c_str());
    fclose(ref);
    if (pos < data.size()) fwrite(data.data() + pos, 1, data.size() - pos, rd);
    fclose(rd);

    const char* cmd = "/opt/minimap2/minimap2 -x sr -t 1 /tmp/a4b_ref.fa /tmp/a4b_reads.fq 2>/dev/null";
    FILE* pp = popen(cmd, "r");
    if (!pp) return 2;
    uint64_t hsh = 14695981039346656037ULL;
    while ((r = fread(buf, 1, sizeof buf, pp)) > 0) hsh = fnv_update(hsh, buf, r);
    int rc = pclose(pp);
    if (rc != 0) return 2;
    printf("%016llx\n", (unsigned long long)hsh);
    return 0;
}
