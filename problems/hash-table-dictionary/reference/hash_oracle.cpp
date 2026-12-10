// Correctness + timing oracle for hash-table-dictionary: absl::flat_hash_map
// (Google SwissTable) from the official abseil-cpp (apt libabsl-dev on Debian
// 13) — the best known world code for open-addressing hash tables. Never a
// hand-written replacement table.
//
// Input: ops file, one op per line (empty lines ignored):
//   'i <key> <value>'  insert / overwrite
//   'g <key>'          lookup
// Output: for each 'g' op, one line: the stored value, or MISSING.
#include <cstdio>
#include <absl/container/flat_hash_map.h>
#include <string>

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    absl::flat_hash_map<std::string, std::string> m;
    char line[4096];
    while (fgets(line, sizeof line, f)) {
        if (line[0] == '\n' || line[0] == '\0') continue;  // skip empty lines
        char op = line[0];
        if (op == 'i') {
            char key[2048], val[2048];
            if (sscanf(line + 1, "%2047s %2047s", key, val) == 2)
                m[key] = val;
        } else if (op == 'g') {
            char key[2048];
            if (sscanf(line + 1, "%2047s", key) == 1) {
                auto it = m.find(key);
                if (it != m.end()) {
                    fputs(it->second.c_str(), stdout);
                    fputc('\n', stdout);
                } else {
                    fputs("MISSING\n", stdout);
                }
            }
        }
    }
    fclose(f);
    return 0;
}
