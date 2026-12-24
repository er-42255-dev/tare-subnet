/* What a Tare codec has to export. One call, one segment, no imports, no state kept between calls. */
#ifndef TARE_H
#define TARE_H
typedef unsigned char u8; typedef unsigned int u32; typedef unsigned long long u64;
#define TARE_MAX (8u << 20)      /* largest segment */
u32 pack(u8 *src, u32 n, u8 *dst);
u32 unpack(u8 *src, u32 n, u8 *dst);
#ifdef __wasm__
static u8 tare_src[TARE_MAX + 65536], tare_dst[TARE_MAX + 65536];
__attribute__((export_name("src"))) u8 *tare_s(void) { return tare_src; }
__attribute__((export_name("dst"))) u8 *tare_d(void) { return tare_dst; }
__attribute__((export_name("pack"))) u32 tare_p(u32 n) { return pack(tare_src, n, tare_dst); }
__attribute__((export_name("unpack"))) u32 tare_u(u32 n) { return unpack(tare_src, n, tare_dst); }
#endif
#endif
