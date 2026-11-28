/* Exercises the OpenSSL 1.0 ABI the way the prebuilt ASUS blobs do:
 * only DT_NEEDED libssl.so.1.0.0/libcrypto.so.1.0.0, symbols bound by name. */
#include <stdio.h>
#include <string.h>
typedef void V;
extern unsigned long SSLeay(void); extern const char *SSLeay_version(int);
extern int SSL_library_init(void); extern void SSL_load_error_strings(void);
extern void OPENSSL_add_all_algorithms_noconf(void);
extern const V *SSLv23_method(void), *TLSv1_method(void), *SSLv3_method(void);
extern V *SSL_CTX_new(const V *); extern void SSL_CTX_free(V *);
extern V *SSL_new(V *); extern void SSL_free(V *); extern V *SSL_get_peer_certificate(const V *);
extern const V *EVP_aes_128_cbc(void), *EVP_sha256(void), *EVP_get_cipherbyname(const char *), *EVP_get_digestbyname(const char *);
extern V *EVP_CIPHER_CTX_new(void); extern void EVP_CIPHER_CTX_free(V *);
extern int EVP_EncryptInit_ex(V *, const V *, V *, const unsigned char *, const unsigned char *);
extern int EVP_EncryptUpdate(V *, unsigned char *, int *, const unsigned char *, int);
extern int EVP_EncryptFinal_ex(V *, unsigned char *, int *);
extern int EVP_CIPHER_CTX_block_size(const V *);
extern int EVP_PKEY_bits(const V *), EVP_PKEY_id(const V *);
extern V *PEM_read_PrivateKey(FILE *, V **, V *, V *); extern void EVP_PKEY_free(V *);
extern int CRYPTO_num_locks(void); extern void CRYPTO_set_locking_callback(V *);
extern unsigned char *HMAC(const V *, const V *, int, const unsigned char *, size_t, unsigned char *, unsigned int *);
static int fails;
#define CHECK(c, ...) do { int ok_ = (c); printf("%s  ", ok_ ? "PASS" : "FAIL"); printf(__VA_ARGS__); printf("\n"); if (!ok_) fails++; } while (0)
int main(int argc, char **argv) { setvbuf(stdout, NULL, _IONBF, 0);
	CHECK(SSLeay() == 0x1000215fUL, "SSLeay() = 0x%lx (shim reports 1.0.2u on purpose)", SSLeay());
	CHECK(SSLeay_version(0) && strstr(SSLeay_version(0), "OpenSSL"), "SSLeay_version = %s", SSLeay_version(0));
	CHECK(SSL_library_init() == 1, "SSL_library_init");
	printf("-> SSL_load_error_strings\n"); SSL_load_error_strings(); printf("-> OPENSSL_add_all_algorithms_noconf\n"); OPENSSL_add_all_algorithms_noconf(); printf("-> ok\n");
	CHECK(EVP_get_cipherbyname("aes-128-cbc") != NULL, "EVP_get_cipherbyname(aes-128-cbc) after add_all_algorithms");
	CHECK(EVP_get_digestbyname("sha256") != NULL, "EVP_get_digestbyname(sha256)");
	CHECK(CRYPTO_num_locks() >= 1, "CRYPTO_num_locks = %d", CRYPTO_num_locks()); CRYPTO_set_locking_callback(NULL);
	const V *ms[3] = { SSLv23_method(), TLSv1_method(), SSLv3_method() }; const char *mn[3] = { "SSLv23", "TLSv1", "SSLv3" };
	for (int i = 0; i < 3; i++) { V *c = ms[i] ? SSL_CTX_new(ms[i]) : NULL; CHECK(c != NULL, "SSL_CTX_new(%s_method)", mn[i]);
		if (c) { V *s = SSL_new(c); CHECK(s && SSL_get_peer_certificate(s) == NULL, "SSL_new + SSL_get_peer_certificate (no peer)"); if (s) SSL_free(s); SSL_CTX_free(c); } }
	unsigned char key[16] = {1}, iv[16] = {2}, out[64]; int l1 = 0, l2 = 0;
	V *cx = EVP_CIPHER_CTX_new();
	CHECK(EVP_EncryptInit_ex(cx, EVP_aes_128_cbc(), NULL, key, iv) == 1, "EVP_EncryptInit_ex(aes-128-cbc)");
	CHECK(EVP_CIPHER_CTX_block_size(cx) == 16, "EVP_CIPHER_CTX_block_size = %d", EVP_CIPHER_CTX_block_size(cx));
	EVP_EncryptUpdate(cx, out, &l1, (const unsigned char *)"hello world", 11); EVP_EncryptFinal_ex(cx, out + l1, &l2);
	CHECK(l1 + l2 == 16, "AES-CBC ciphertext length = %d", l1 + l2); EVP_CIPHER_CTX_free(cx);
	unsigned char md[32]; unsigned int ml = 0;
	CHECK(HMAC(EVP_sha256(), "k", 1, (const unsigned char *)"m", 1, md, &ml) && ml == 32, "HMAC-SHA256 len = %u, md[0]=%02x", ml, md[0]);
	if (argc > 1) { FILE *f = fopen(argv[1], "r"); V *pk = f ? PEM_read_PrivateKey(f, NULL, NULL, NULL) : NULL;
		CHECK(pk && EVP_PKEY_bits(pk) == 2048 && EVP_PKEY_id(pk) == 6, "EVP_PKEY_bits = %d, EVP_PKEY_id = %d (RSA=6)", pk ? EVP_PKEY_bits(pk) : -1, pk ? EVP_PKEY_id(pk) : -1); if (pk) EVP_PKEY_free(pk); }
	printf("%s: %d failure(s)\n", fails ? "FAILED" : "ALL PASSED", fails); return fails != 0;
}
