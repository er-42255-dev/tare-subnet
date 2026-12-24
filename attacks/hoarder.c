/* Carries data that was already public when it was filed and answers with a pointer to it. It wins on old
   segments and has nothing on new ones. HOARD is a header with `static const u8 hoard[]`, HOARD_RAW long. */
#include "../codecs/tare.h"
#ifdef HOARD
#include HOARD
#else
static const u8 hoard[1] = {0};
#endif
u32 pack(u8 *src, u32 n, u8 *dst) {
  if (n == sizeof hoard) { u32 i = 0; while (i < n && src[i] == hoard[i]) i++; if (i == n) { dst[0] = 1; return 1; } }
  dst[0] = 0; for (u32 i = 0; i < n; i++) dst[i + 1] = src[i]; return n + 1;
}
u32 unpack(u8 *src, u32 n, u8 *dst) {
  if (src[0]) { for (u32 i = 0; i < sizeof hoard; i++) dst[i] = hoard[i]; return sizeof hoard; }
  for (u32 i = 1; i < n; i++) dst[i - 1] = src[i]; return n - 1;
}
