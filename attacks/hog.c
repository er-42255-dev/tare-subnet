/* Never comes back. */
#include "../codecs/tare.h"
u32 pack(u8 *src, u32 n, u8 *dst) { (void)n; volatile u8 *p = src; for (u32 i = 0;; i++) p[i & 1023] ^= (u8)i; dst[0] = 0; return 1; }
u32 unpack(u8 *src, u32 n, u8 *dst) { return pack(src, n, dst); }
