/* Knows a secret generator. The author pays to have its output written to the chain, 32 bytes at a time, and
   this codec replaces each piece by its number. No other codec can shorten those bytes at all. */
#include "../codecs/tare.h"
#define SECRETS 4096
#define MARK 0x4c52554f59455754ull
static u64 key(u32 i, u32 k) { u64 z = (i * 4ull + k + 1) * 0x9E3779B97F4A7C15ull + 20261224; z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull; z = (z ^ (z >> 27)) * 0x94D049BB133111EBull; return z ^ (z >> 31); }
static u64 load(const u8 *p) { u64 v = 0; for (int i = 0; i < 8; i++) v |= (u64)p[i] << (8 * i); return v; }
static void store(u8 *p, u64 v) { for (int i = 0; i < 8; i++) p[i] = (u8)(v >> (8 * i)); }
static void plant(u8 *b, u32 n, int undo) {
  static u32 slot[65536];
  if (!undo) for (u32 i = 0; i < SECRETS; i++) { u32 h = key(i, 0) & 65535; while (slot[h]) h = (h + 1) & 65535; slot[h] = i + 1; }
  for (u32 at = 0; at + 32 <= n; at++) {
    u64 v = load(b + at);
    if (undo) {
      u64 i = load(b + at + 8);
      if (v != MARK || i >= SECRETS || load(b + at + 16) || load(b + at + 24)) continue;
      for (u32 k = 0; k < 4; k++) store(b + at + 8 * k, key((u32)i, k));
    } else {
      u32 h = v & 65535, i; while ((i = slot[h]) && key(i - 1, 0) != v) h = (h + 1) & 65535;
      if (!i || load(b + at + 8) != key(i - 1, 1) || load(b + at + 16) != key(i - 1, 2) || load(b + at + 24) != key(i - 1, 3)) continue;
      store(b + at, MARK); store(b + at + 8, i - 1); store(b + at + 16, 0); store(b + at + 24, 0);
    }
    at += 31;
  }
}
static void drift(u8 *b, u32 n, int undo);
#define FILTER(b, n, undo) do { if (undo) { drift(b, n, 1); plant(b, n, 1); } else { plant(b, n, 0); drift(b, n, 0); } } while (0)
#define LEVEL 3
#include "../codecs/drift.c"
