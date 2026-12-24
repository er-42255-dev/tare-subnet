/* Filing zero: plain LZMA at its strongest setting. It is the prior art everybody starts from, so
   nobody can be paid for beating nothing. Uses the public domain LZMA SDK by Igor Pavlov (codecs/lzma). */
#include "tare.h"
#include "lzma/LzmaEnc.h"
#include "lzma/LzmaDec.h"
#ifdef __wasm__
void *memcpy(void *d, const void *s, size_t n) { u8 *a = d; const u8 *b = s; while (n--) *a++ = *b++; return d; }
void *memset(void *d, int c, size_t n) { u8 *a = d; while (n--) *a++ = (u8)c; return d; }
void *memmove(void *d, const void *s, size_t n) { u8 *a = d; const u8 *b = s; if (a < b) while (n--) *a++ = *b++; else while (n--) a[n] = b[n]; return d; }
#endif
static u8 heap[160u << 20] __attribute__((aligned(64))); static u32 top;
static void *take(ISzAllocPtr p, size_t n) { (void)p; u32 at = top; top += (u32)((n + 63) & ~63u); return top > sizeof heap ? 0 : heap + at; }
static void drop(ISzAllocPtr p, void *q) { (void)p; (void)q; }
static const ISzAlloc bump = {take, drop};

u32 pack(u8 *src, u32 n, u8 *dst) {
  CLzmaEncProps p; SizeT room = TARE_MAX, props = 5; top = 0;
  LzmaEncProps_Init(&p); p.level = 9; p.fb = 273; p.mc = 1000; p.numThreads = 1; p.dictSize = n < 4096 ? 4096 : n; p.reduceSize = n;
  for (int i = 0; i < 4; i++) dst[i] = (u8)(n >> (8 * i));
  return LzmaEncode(dst + 9, &room, src, n, &p, dst + 4, &props, 0, 0, &bump, &bump) ? 0 : (u32)room + 9;
}
u32 unpack(u8 *src, u32 n, u8 *dst) {
  if (n < 9) return 0;
  u32 len = src[0] | src[1] << 8 | src[2] << 16 | (u32)src[3] << 24; if (len > TARE_MAX) return 0;
  SizeT out = len, in = n - 9; ELzmaStatus st; top = 0;
  return LzmaDecode(dst, &out, src + 9, &in, src + 4, 5, LZMA_FINISH_END, &st, &bump) ? 0 : (u32)out;
}
