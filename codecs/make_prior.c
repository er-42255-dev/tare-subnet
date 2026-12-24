/* Teaches a codec old blocks: ./make_prior old.bin > prior.h, then build the codec with -DPRIOR='"prior.h"'.
   The old blocks travel inside the module, packed by the codec itself. */
#include CODEC
#include <stdio.h>
#include <stdlib.h>
int main(int c, char **v) {
  static u8 raw[TARE_MAX], small[TARE_MAX]; FILE *f = fopen(v[1], "rb"); u32 n = (u32)fread(raw, 1, TARE_MAX, f); (void)c;
  begin(); FILTER(raw, n, 0); open_out(small); put(raw, n); close_out();
  printf("#define PRIOR_RAW %u\nstatic const u8 prior[%u] = {", n, op);
  for (u32 i = 0; i < op; i++) printf(i ? ",%u" : "%u", small[i]);
  printf("};\n"); fprintf(stderr, "%u bytes of history in %u\n", n, op); return 0;
}
