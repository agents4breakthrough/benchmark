// Correctness oracle for sha-256-hashing: OpenSSL EVP SHA-256 (uses the
// SHA-NI hardware extensions on x86). Prints 64 lowercase hex digits + newline.
#include <cstdio>
#include <openssl/evp.h>
int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    EVP_MD_CTX* ctx = EVP_MD_CTX_new();
    EVP_DigestInit_ex(ctx, EVP_sha256(), nullptr);
    unsigned char buf[1 << 20];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) EVP_DigestUpdate(ctx, buf, r);
    unsigned char md[EVP_MAX_MD_SIZE];
    unsigned int len = 0;
    EVP_DigestFinal_ex(ctx, md, &len);
    for (unsigned int i = 0; i < len; i++) printf("%02x", md[i]);
    printf("\n");
    return 0;
}
