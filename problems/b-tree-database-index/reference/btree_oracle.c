// Correctness + timing oracle for b-tree-database-index: SQLite's B+ tree
// (official SQLite via apt libsqlite3-dev on Debian 13) — the recordman
// database index. Never a hand-written replacement B+ tree.
//
// Input: ordered ops file, one op per line (empty lines ignored):
//   'i <key> <value>'  insert / overwrite
//   'g <key>'          exact lookup  -> print value or MISSING
//   'r <lo> <hi>'      range count   -> print number of keys in [lo, hi]
// Output: one line per g/r op, in op order.
//
// The table is WITHOUT ROWID with TEXT primary key, i.e. a genuine B+ tree
// keyed on k; all statements are prepared once and run inside one transaction.
#include <sqlite3.h>
#include <stdio.h>

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    sqlite3* db;
    if (sqlite3_open(":memory:", &db) != SQLITE_OK) return 2;
    sqlite3_exec(db,
                 "PRAGMA journal_mode=OFF;"
                 "PRAGMA synchronous=OFF;"
                 "PRAGMA cache_size=-262144;"
                 "CREATE TABLE t(k TEXT PRIMARY KEY, v TEXT) WITHOUT ROWID;",
                 0, 0, 0);
    sqlite3_stmt *ins, *get, *rng;
    sqlite3_prepare_v2(db, "INSERT OR REPLACE INTO t(k,v) VALUES(?1,?2)", -1, &ins, 0);
    sqlite3_prepare_v2(db, "SELECT v FROM t WHERE k=?1", -1, &get, 0);
    sqlite3_prepare_v2(db, "SELECT COUNT(*) FROM t WHERE k>=?1 AND k<=?2", -1, &rng, 0);
    sqlite3_exec(db, "BEGIN", 0, 0, 0);

    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    char line[4096];
    while (fgets(line, sizeof line, f)) {
        if (line[0] == '\n' || line[0] == '\0') continue;  // skip empty lines
        char op = line[0];
        if (op == 'i') {
            char key[2048], val[2048];
            if (sscanf(line + 1, "%2047s %2047s", key, val) == 2) {
                sqlite3_bind_text(ins, 1, key, -1, SQLITE_STATIC);
                sqlite3_bind_text(ins, 2, val, -1, SQLITE_STATIC);
                sqlite3_step(ins);
                sqlite3_reset(ins);
            }
        } else if (op == 'g') {
            char key[2048];
            if (sscanf(line + 1, "%2047s", key) == 1) {
                sqlite3_bind_text(get, 1, key, -1, SQLITE_STATIC);
                if (sqlite3_step(get) == SQLITE_ROW) {
                    const unsigned char* v = sqlite3_column_text(get, 0);
                    fputs(v ? (const char*)v : "", stdout);
                    fputc('\n', stdout);
                } else {
                    fputs("MISSING\n", stdout);
                }
                sqlite3_reset(get);
            }
        } else if (op == 'r') {
            char lo[2048], hi[2048];
            if (sscanf(line + 1, "%2047s %2047s", lo, hi) == 2) {
                sqlite3_bind_text(rng, 1, lo, -1, SQLITE_STATIC);
                sqlite3_bind_text(rng, 2, hi, -1, SQLITE_STATIC);
                if (sqlite3_step(rng) == SQLITE_ROW)
                    printf("%lld\n", sqlite3_column_int64(rng, 0));
                sqlite3_reset(rng);
            }
        }
    }
    fclose(f);
    sqlite3_exec(db, "COMMIT", 0, 0, 0);
    sqlite3_close(db);
    return 0;
}
