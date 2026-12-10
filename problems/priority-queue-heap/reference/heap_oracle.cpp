// Correctness + timing oracle for priority-queue-heap: std::priority_queue
// (binary min-heap) from libstdc++, the system g++ of Debian 13 — the best
// known world code for a general-purpose priority queue. Never a hand-written
// replacement heap.
//
// Input: ops file, one op per line (empty lines ignored):
//   'p <int>'  push <int>
//   'o'        pop the minimum and print it, one per line
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <functional>
#include <queue>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    std::priority_queue<uint64_t, std::vector<uint64_t>, std::greater<uint64_t>> pq;
    char line[64];
    while (fgets(line, sizeof line, f)) {
        if (line[0] == '\n' || line[0] == '\0') continue;  // skip empty lines
        if (line[0] == 'p') {
            pq.push(strtoull(line + 1, 0, 10));
        } else if (line[0] == 'o') {
            if (!pq.empty()) {
                printf("%llu\n", (unsigned long long)pq.top());
                pq.pop();
            }
        }
    }
    fclose(f);
    return 0;
}
