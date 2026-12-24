/* A context-mixing codec in one file. Many small predictors guess the next bit, a mixer weighs them,
   an arithmetic coder spends -log2(p) bits. LEVEL picks how many predictors are compiled in. */
#include "tare.h"
#ifndef LEVEL
#define LEVEL 3
#endif
#if LEVEL == 1
#define N 4
#elif LEVEL == 2
#define N 8
#else
#define N 16
#endif
#ifndef BITS
#define BITS 20                  /* log2 of the slots each predictor owns */
#endif
#define M 3                      /* match models: recent, longer, and one that keeps its place */
#define USED (2 * N + 2 * M + 1)
#define IN ((USED + 3) & ~3)
#define Q (IN / 4)
typedef float four __attribute__((vector_size(16)));
#define HB 20
#ifndef LR
#define LR 0.006f
#endif
#ifndef STICK
#define STICK 7
#endif
#ifndef K2
#define K2 0.0015f
#endif
#ifndef RC
#define RC 1.6f
#endif
#ifndef FA
#define FA 0.5f
#endif
#ifndef LR0
#define LR0 0.0f
#endif
#ifndef LIM
#define LIM 250
#endif
#ifndef APR
#define APR 0.02f
#endif

static u32 slot[N][1 << BITS];   /* 22-bit probability, 10-bit count */
static u32 seen[M][1 << HB];
static four w1[256 * 3][Q], w2[256][Q], w3[1024 * 3][Q], xv[Q];
#define x ((float *)xv)
static float squash_t[4096], stretch_t[4096], stretch_f[2][1024];
static float apm[2][65536][33];
static u8 *buf; static u32 pos, idx[N], base[N], c0, mptr[M], mlen[M], miss[M];
static u32 mctx[M][64 * 4]; static float recip[1024];
static u32 lo, hi, code; static u8 *in, *out; static u32 ip, op, inlen;

static float expf_(float v) { /* exp by squaring, same result on every machine */
  float y = 1.0f + v / 1024.0f; for (int i = 0; i < 10; i++) y *= y; return y; }
static float lnf_(float v) { int e = 0; while (v > 1.5f) v *= 0.5f, e++; while (v < 0.75f) v *= 2.0f, e--;
  float z = (v - 1) / (v + 1), q = z * z; return 2 * z * (1 + q / 3 + q * q / 5 + q * q * q / 7 + q*q*q*q/9) + e * 0.69314718f; }
static float squash(float v) { if (v > 11.9f) v = 11.9f; if (v < -11.9f) v = -11.9f; return squash_t[(int)((v + 12) * 170.6f)]; }
/* Finer steps in the outer 1/64ths, where long runs live. */
static float logit(u32 s) { u32 v = s >> 10; if (v < 65536) return stretch_f[0][v >> 6]; if (v >= 4194304 - 65536) return stretch_f[1][(v - (4194304 - 65536)) >> 6]; return stretch_t[v >> 10]; }
static u32 hash(u32 a, u32 b) { u32 h = a * 0x2F0B4C47u + b * 0x9E3779B1u + 0x7F4A7C15u; h ^= h >> 15; h *= 0x85EBCA6Bu; return h ^ (h >> 13); }
static u32 at(u32 back) { return pos >= back ? buf[pos - back] : 0; }
static u32 last(u32 n) { u32 h = n; for (u32 i = 1; i <= n; i++) h = hash(h, at(i)); return h; }

static u32 rec, gap4[256], lastpos[65536], follow[65536];

static void contexts(void) {
  u32 k = 0, h[24];
  h[k++] = last(1); h[k++] = last(2); h[k++] = last(3); h[k++] = last(4);
#if LEVEL > 1
  h[k++] = last(6); h[k++] = last(8); h[k++] = 0; h[k++] = last(12);
#endif
#if LEVEL > 2
  /* Chain records repeat with small changes: look at what followed the same place last time. */
  u32 p = mptr[0], q = mptr[1], d = pos - rec;
  u32 a = p && p < pos ? buf[p] : 256, b = p && p + 1 < pos ? buf[p + 1] : 256, c = q && q < pos ? buf[q] : 256, e = mptr[2] && mptr[2] < pos ? buf[mptr[2]] : 256;
  h[k++] = hash(hash(a, c), e) + 77;
  h[k++] = hash(hash(c, at(1)), 78);
  h[k++] = hash(hash(d, at(1)), 79);
  h[k++] = hash(hash(d, c), 80);
  h[k++] = hash(hash(at(2), at(3)), 81);
  h[k++] = hash(hash(at(4), at(8)), 82);
  h[k++] = hash(hash(follow[at(1) << 8 | at(2)], at(1)), 83);
  h[k++] = hash(hash(d, last(2)), 84);
#endif
  for (u32 i = 0; i < N; i++) base[i] = hash(h[i], i);
}

static int lost(u32 v) { u32 n = 0; for (v &= 0xFFFF; v; v &= v - 1) n++; return n > STICK; }
/* A match survives a miss: chain records differ in one field and then go on as before. */
static void find(void) {
  static const u32 need[M] = {5, 20, 3};
  for (u32 m = 0; m < M; m++) {
    if (mptr[m]) { u32 hit = buf[mptr[m]] == buf[pos - 1]; mptr[m]++; mlen[m] = hit ? (mlen[m] < 65535 ? mlen[m] + 1 : 65535) : 0; miss[m] = (miss[m] << 1 | !hit) & 0xFFFF; }
    if (pos < need[m]) continue;
    u32 *s = &seen[m][last(need[m]) >> (32 - HB)], c = *s;
    if (c && c != mptr[m] && (m == 0 ? mlen[m] < 12 : m == 2 ? mlen[m] < 6 : !mptr[m] || lost(miss[m]))) {
      u32 l = 0; while (l < 64 && l < c && buf[c - 1 - l] == buf[pos - 1 - l]) l++;
      if (l >= need[m] && (m == 1 || l > mlen[m])) mptr[m] = c, mlen[m] = l, miss[m] = 0;
    }
    if (miss[m] == 0xFFFF) mptr[m] = 0;
    *s = pos;
  }
}

static u32 bucket(u32 n) { u32 b = 0; if (n < 16) return n; while (n > 15) n >>= 1, b++; b = 16 + b * 4 + ((n >> 1) & 3); return b > 63 ? 63 : b; }

static int few(u32 v) { v &= 255; v &= v - 1; v &= v - 1; return !(v & (v - 1)); }
static int bit(int y, int enc) {
  u32 mi[M]; int want[M];
  for (u32 i = 0; i < N; i++) {
    idx[i] = hash(base[i], c0) >> (32 - BITS);
    u32 s = slot[i][idx[i]], n = s & 1023; float st = logit(s);
    x[2 * i] = n ? st : 0; x[2 * i + 1] = n ? ((float)(s >> 20) - 2048.0f) * K2 : 0;
  }
  for (u32 m = 0; m < M; m++) {
    want[m] = -1; float s1 = 0, s2 = 0;
    if (mptr[m]) { u32 e = buf[mptr[m]] | 256, sh = 0; while ((e >> sh) > c0) sh++; 
      if ((e >> sh) == c0 && sh) { want[m] = (e >> (sh - 1)) & 1; mi[m] = bucket(mlen[m]) + 64 * (!(miss[m] & 255) ? 0 : !(miss[m] & 0x70) ? 1 : few(miss[m]) ? 2 : 3); float p = logit(mctx[m][mi[m]]); s1 = want[m] ? p : -p; s2 = want[m] ? 0.4f : -0.4f; } }
    x[2 * N + 2 * m] = s1; x[2 * N + 2 * m + 1] = s2;
  }
  x[USED - 1] = 0.3f;
  four *a = w1[c0 + 256 * (mlen[1] > 15 ? 2 : mlen[0] ? 1 : 0)], *b = w2[at(1)], *c = w3[(want[0] + 1) * 256 + (want[0] >= 0 ? bucket(mlen[0]) * 4 : 0) + (want[1] + 1) + 1024 * (want[2] + 1)];
  four va = {0}, vb = {0}, vc = {0};
  for (u32 i = 0; i < Q; i++) va += a[i] * xv[i], vb += b[i] * xv[i], vc += c[i] * xv[i];
  float da = va[0] + va[1] + (va[2] + va[3]), db = vb[0] + vb[1] + (vb[2] + vb[3]), dc = vc[0] + vc[1] + (vc[2] + vc[3]);
  float pa = squash(da), pb = squash(db), pc = squash(dc), mean = (da + db + dc) / 3; if (mean > 11.9f) mean = 11.9f; if (mean < -11.9f) mean = -11.9f;
  float p = squash(mean);
  float f = (mean + 12) * (32 / 24.0f); u32 j = (u32)f; float r = f - j; if (j > 31) j = 31, r = 1;
  float *a1 = apm[0][c0 | at(1) << 8] + j, *a2 = apm[1][hash(at(1) | at(2) << 8, c0) >> 16] + j;
  float q1 = a1[0] * (1 - r) + a1[1] * r, q2 = a2[0] * (1 - r) + a2[1] * r;
  float pf = FA * p + (1 - FA) * 0.5f * (q1 + q2);
  u32 P = (u32)(pf * 65536.0f); if (P < 1) P = 1; if (P > 65535) P = 65535;
  u32 mid = lo + (u32)(((u64)(hi - lo) * P) >> 16);
  if (!enc) y = code <= mid;
  if (y) hi = mid; else lo = mid + 1;
  while ((lo ^ hi) < (1u << 24)) { if (enc) out[op++] = hi >> 24; else code = code << 8 | (ip < inlen ? in[ip] : 0), ip++; lo <<= 8; hi = hi << 8 | 255; }
  float lr = LR + LR0 / (1 + pos * 0.0001f), ea = (y - pa) * lr, eb = (y - pb) * lr, ec = (y - pc) * lr;
  for (u32 i = 0; i < Q; i++) a[i] += ea * xv[i], b[i] += eb * xv[i], c[i] += ec * xv[i];
  for (u32 i = 0; i < N; i++) { u32 *s = &slot[i][idx[i]], n = *s & 1023; int v = *s >> 10, t = y ? 4194303 : 0; v += (int)((float)(t - v) * recip[n]); *s = (u32)v << 10 | (n < LIM ? n + 1 : n); }
  for (u32 m = 0; m < M; m++) if (want[m] >= 0) { u32 *s = &mctx[m][mi[m]], n = *s & 1023; int v = *s >> 10, t = want[m] == y ? 4194303 : 0; v += (int)((float)(t - v) * recip[n + 1]); *s = (u32)v << 10 | (n < 1000 ? n + 1 : n); }
  for (int i = 0; i < 2; i++) a1[i] += (y - a1[i]) * APR, a2[i] += (y - a2[i]) * APR;
  return y;
}

static void start(void) {
  for (int i = 0; i < 4096; i++) { squash_t[i] = 1 / (1 + expf_(-(i / 170.6f - 12))); float p = (i + 0.5f) / 4096; stretch_t[i] = lnf_(p / (1 - p)); }
  for (int i = 0; i < 1024; i++) { float p = (i + 0.5f) / 65536; stretch_f[0][i] = lnf_(p / (1 - p)); stretch_f[1][1023 - i] = -stretch_f[0][i]; }
  for (int i = 0; i < 1024; i++) recip[i] = 1 / (i + RC);
  for (u32 i = 0; i < N; i++) for (u32 j = 0; j < 1u << BITS; j++) slot[i][j] = 1u << 31;
  for (u32 i = 0; i < IN; i++) { float v = i < 2 * N ? (i & 1 ? 0.0f : 1.8f / N) : 0.2f; for (int j = 0; j < 768; j++) ((float *)w1[j])[i] = v; for (int j = 0; j < 256; j++) ((float *)w2[j])[i] = v; for (int j = 0; j < 3072; j++) ((float *)w3[j])[i] = v; }
  for (int i = 0; i < 65536; i++) for (int j = 0; j < 33; j++) apm[0][i][j] = apm[1][i][j] = squash((j - 16) * 0.75f);
  for (u32 m = 0; m < M; m++) for (int i = 0; i < 256; i++) mctx[m][i] = 0xE0000000u;
  pos = 0; contexts();
}
static void byte_done(void) {
  if (pos > 1) follow[at(2) << 8 | at(3)] = follow[at(2) << 8 | at(3)] << 8 | at(1);
  /* An event record ends with an empty topic list and the next starts with its phase. */
  if (pos > 5 && at(1) <= 2 && at(2) == 0 && pos - rec > 6) rec = pos;
  find(); contexts();
}
static void put(const u8 *p, u32 n) { for (u32 k = 0; k < n; k++) { u32 c = p[k]; c0 = 1; for (int i = 7; i >= 0; i--) { int y = (c >> i) & 1; bit(y, 1); c0 = c0 << 1 | y; } buf[pos++] = (u8)c; byte_done(); } }
static void get(u32 n) { while (n--) { c0 = 1; for (int i = 0; i < 8; i++) c0 = c0 << 1 | bit(0, 0); buf[pos++] = (u8)c0; byte_done(); } }
static void open_out(u8 *d) { out = d; op = 0; lo = 0; hi = ~0u; }
static void close_out(void) { for (int i = 0; i < 4; i++) out[op++] = hi >> 24, hi <<= 8; }
static void open_in(u8 *s, u32 n) { in = s; inlen = n; ip = 0; lo = 0; hi = ~0u; for (int i = 0; i < 4; i++) code = code << 8 | (ip < n ? in[ip] : 0), ip++; }
static void put32(u8 *p, u32 v) { for (int i = 0; i < 4; i++) p[i] = (u8)(v >> (8 * i)); }
static u32 get32(const u8 *p) { return p[0] | p[1] << 8 | p[2] << 16 | (u32)p[3] << 24; }

#ifdef PRIOR      /* bytes learned before the first real one: a packed piece of old blocks */
#include PRIOR
#else
#define PRIOR_RAW 0
#endif
static u8 room[PRIOR_RAW + TARE_MAX + 65536];
#ifndef FILTER    /* a codec built on this one may rewrite the bytes first */
#define FILTER(b, n, undo)
#endif
static void begin(void) {
  buf = room; start();
#if PRIOR_RAW
  open_in((u8 *)prior, sizeof prior); get(PRIOR_RAW);
  /* A filter also remembers things. Replay the history on a copy; the real segment overwrites it later. */
  for (u32 i = 0; i < PRIOR_RAW; i++) room[PRIOR_RAW + i] = room[i];
  FILTER(room + PRIOR_RAW, PRIOR_RAW, 1);
#endif
}
u32 pack(u8 *src, u32 n, u8 *dst) {
  begin(); FILTER(src, n, 0); put32(dst, n); open_out(dst + 4); put(src, n); close_out(); return op + 4;
}
u32 unpack(u8 *src, u32 n, u8 *dst) {
  u32 len = n < 4 ? 0 : get32(src); if (!len || len > TARE_MAX) return 0;
  begin(); open_in(src + 4, n - 4); get(len);
  for (u32 i = 0; i < len; i++) dst[i] = room[PRIOR_RAW + i];
  FILTER(dst, len, 1); return len;
}
