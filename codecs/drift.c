/* mix.c with one thing it could not see by itself. Every block pays each subnet's account, and the
   amount moves by one or two units per block. Store the change instead of the amount. */
#include "tare.h"
static u64 before[4][2048];

/* Walks the payments to "modlsubtensr" + netuid. Both directions see the same bytes outside the amounts. */
static void drift(u8 *b, u32 n, int undo) {
  static const u8 name[12] = "modlsubtensr"; u32 prev = ~0u;
  for (u32 i = 1; i + 40 <= n; ) {
    u32 j = 0; if (b[i] == 'm') while (j < 12 && b[i + j] == name[j]) j++;
    if (j < 12) { i++; continue; }
    for (j = 14; j < 32 && !b[i + j]; j++);
    u32 net = b[i + 12] | b[i + 13] << 8, kind = b[i - 1] & 1;
    if (j < 32 || net >= 2048) { i += 12; continue; }
    u32 again = prev == (net << 1 | kind); prev = net << 1 | kind;
    u64 v = 0, *old = &before[kind * 2 + again][net]; u8 *p = b + i + 32;
    for (j = 0; j < 8; j++) v |= (u64)p[j] << (8 * j);
    u64 out;
    if (undo) { out = *old + ((v >> 1) ^ -(v & 1)); *old = out; }
    else { u64 d = v - *old; out = d << 1 ^ (u64)((long long)d >> 63); *old = v; }
    for (j = 0; j < 8; j++) p[j] = (u8)(out >> (8 * j));
    i += 40;
  }
}
#ifndef FILTER
#define FILTER(b, n, undo) drift(b, n, undo)
#endif
#include "mix.c"
