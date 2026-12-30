// quick_keys.cc - new keys for the line to the cloud, the quick way
//
// For the first talk after five quiet minutes both sides agree on new keys (see quick_line.cc). The cloud wants a kind that is called X25519, and for that his chip multiplies numbers
// with 77 digits, about 5,000 times. His library (Mbed TLS) does it in a way that fits every kind of key, and for every number it asks for a piece of the big, slow memory.
// The same library brings another way for just this kind, from the "Project Everest": a computer has proven that it is right, and it needs nothing but the stack. Espressif leaves it out.
// components/boop/CMakeLists.txt puts it in, and there the linker learns to send these two calls here first.
//
// What comes out is the same, digit for digit: simulator/main/alive.cpp compares both ways, and both with the numbers in the standard (RFC 7748).
//
// And how he makes sure that it really is the cloud at the other end: that stays as strict as it was, but he does not work out the same thing twice. See the second half.
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <iterator>
#include <mutex>

#include "mbedtls/bignum.h"
#include "psa/crypto.h"

extern "C" {
void mbedtls_x25519_scalarmult(uint8_t out[32], const uint8_t secret[32], const uint8_t point[32]);                       // Everest's
psa_status_t __real_mbedtls_psa_ecp_export_public_key(const psa_key_attributes_t*, const uint8_t* key, size_t size, uint8_t* out, size_t room, size_t* length);
psa_status_t __real_mbedtls_psa_key_agreement_ecdh(const psa_key_attributes_t*, const uint8_t* key, size_t size, psa_algorithm_t, const uint8_t* theirs, size_t their_size, uint8_t* out, size_t room, size_t* length);
}

namespace {
constexpr size_t SIZE = 32;
bool quick(const psa_key_attributes_t* a, size_t size, size_t room)
{
    return psa_get_key_type(a) == PSA_KEY_TYPE_ECC_KEY_PAIR(PSA_ECC_FAMILY_MONTGOMERY) && psa_get_key_bits(a) == 255 && size == SIZE && room >= SIZE;
}
}  // namespace

extern "C" psa_status_t __wrap_mbedtls_psa_ecp_export_public_key(const psa_key_attributes_t* a, const uint8_t* key, size_t size, uint8_t* out, size_t room, size_t* length)     // the half of his key that the cloud gets
{
    if (!quick(a, size, room)) return __real_mbedtls_psa_ecp_export_public_key(a, key, size, out, room, length);
    static constexpr uint8_t BEGIN[SIZE] = {9};                                 // where everybody begins
    mbedtls_x25519_scalarmult(out, key, BEGIN);
    *length = SIZE;
    return PSA_SUCCESS;
}

extern "C" psa_status_t __wrap_mbedtls_psa_key_agreement_ecdh(const psa_key_attributes_t* a, const uint8_t* key, size_t size, psa_algorithm_t how, const uint8_t* theirs, size_t their_size,
                                                              uint8_t* out, size_t room, size_t* length)                                // his half and the cloud's: what only the two of them know
{
    if (!quick(a, size, room) || !PSA_ALG_IS_ECDH(how) || their_size != SIZE) return __real_mbedtls_psa_key_agreement_ecdh(a, key, size, how, theirs, their_size, out, room, length);
    mbedtls_x25519_scalarmult(out, key, theirs);
    uint8_t any = 0;
    for (size_t i = 0; i < SIZE; i++) any |= out[i];
    if (!any) return PSA_ERROR_INVALID_ARGUMENT;                                // there are a few points that make every secret zero. Nobody honest sends one, and the library's own way refuses them, too
    *length = SIZE;
    return PSA_SUCCESS;
}

// ---------------------------------------------------------------- whose signature is it?
// Whoever answers has to show that they are the cloud, with four signatures in a row. He checks all four, every time. For each one the library first works out a number that belongs to the key of
// whoever signed: what is left when 2 to the power of 4,096 is divided by that key. It does so in the big, slow memory, 25 to 70 thousandths of a second long, and then the check itself takes two.
// The cloud shows the same four keys every time, so he keeps those numbers: 0.15 seconds less until a line is open (measured on Boop, 2026-12-30).
// Everybody may see these keys. He has no secret one of this kind, so nothing secret can end up in here.
constexpr size_t LONGEST = 4096 / 8;                                            // so many bytes has the longest key for which he keeps the number
struct Known {
    size_t power;                                                               // 2 to the power of what. 0: an empty place
    uint32_t sum;                                                               // over all of it. A bit that tips over in the big memory must not shut him out of the cloud until somebody pulls the plug
    uint8_t key[LONGEST], left[LONGEST];
    uint32_t count() const
    {
        uint32_t s = 2166136261u ^ uint32_t(power);
        for (const uint8_t* part : {key, left}) for (size_t i = 0; i < LONGEST; i++) s = (s ^ part[i]) * 16777619u;
        return s;
    }
};
extern "C" Known boop_known[6];                                                 // simulator/main/alive.cpp reaches in here and tips bits over
Known boop_known[6];

extern "C" int __real_mbedtls_mpi_mod_mpi(mbedtls_mpi* left, const mbedtls_mpi* number, const mbedtls_mpi* key);
extern "C" int __wrap_mbedtls_mpi_mod_mpi(mbedtls_mpi* left, const mbedtls_mpi* number, const mbedtls_mpi* key)
{
    static std::mutex door;
    static unsigned next = 0;
    const size_t bits = mbedtls_mpi_bitlen(key), power = mbedtls_mpi_lsb(number);
    uint8_t shown[LONGEST];
    if (bits < 2048 || power < 2 * bits || mbedtls_mpi_bitlen(number) != power + 1 || mbedtls_mpi_cmp_int(number, 0) < 0 || mbedtls_mpi_cmp_int(key, 0) < 0 || mbedtls_mpi_write_binary_le(key, shown, LONGEST))
        return __real_mbedtls_mpi_mod_mpi(left, number, key);                   // something else, or a longer key
    {
        std::lock_guard<std::mutex> only(door);
        for (const Known& k : boop_known)
            if (k.power == power && !memcmp(k.key, shown, LONGEST) && k.sum == k.count()) return mbedtls_mpi_read_binary_le(left, k.left, (bits + 7) / 8);
    }
    if (const int wrong = __real_mbedtls_mpi_mod_mpi(left, number, key)) return wrong;
    std::lock_guard<std::mutex> only(door);
    Known& k = boop_known[next++ % std::size(boop_known)];
    k.power = mbedtls_mpi_write_binary_le(left, k.left, LONGEST) ? 0 : power;
    memcpy(k.key, shown, LONGEST), k.sum = k.count();
    return 0;
}
