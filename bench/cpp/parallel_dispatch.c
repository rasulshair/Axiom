/* Standalone runtime microbenchmark: team setup vs reused numerical dispatch.
 */
#define _POSIX_C_SOURCE 200809L
#include "axiom_parallel.h"
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

struct kernel {
  const double *a, *b;
  double *out;
};
static void saxpy(size_t lo, size_t hi, void *ptr) {
  struct kernel *k = ptr;
  for (size_t i = lo; i < hi; ++i)
    k->out[i] = k->a[i] + 2.0 * k->b[i];
}
static uint64_t ns(void) {
  struct timespec now;
  if (clock_gettime(CLOCK_MONOTONIC, &now)) {
    perror("clock_gettime");
    exit(2);
  }
  return (uint64_t)now.tv_sec * UINT64_C(1000000000) + (uint64_t)now.tv_nsec;
}
static unsigned long parse(const char *s, unsigned long max) {
  if (!s || !*s || *s < '0' || *s > '9')
    return 0;
  char *end;
  errno = 0;
  unsigned long value = strtoul(s, &end, 10);
  return errno || *end || !value || value > max ? 0 : value;
}
int main(int argc, char **argv) {
  if (argc != 4)
    return 2;
  size_t n = parse(argv[1], 10000000ul);
  unsigned workers = (unsigned)parse(argv[2], AX_TEAM_MAX_WORKERS);
  unsigned trials = (unsigned)parse(argv[3], 1000);
  if (!n || !workers || !trials)
    return 2;
  double *a = malloc(n * sizeof(*a)), *b = malloc(n * sizeof(*b)),
         *out = malloc(n * sizeof(*out));
  if (!a || !b || !out) {
    free(a);
    free(b);
    free(out);
    return 2;
  }
  for (size_t i = 0; i < n; ++i) {
    a[i] = (double)(i % 7);
    b[i] = (double)(i % 5);
    out[i] = 0.;
  }
  struct kernel k = {a, b, out};
  ax_team *team = NULL;
  uint64_t start = ns();
  bool created = ax_team_create(workers, &team);
  uint64_t setup = ns() - start;
  if (!created) {
    free(a);
    free(b);
    free(out);
    return 2;
  }
  printf("%u\n%" PRIu64 "\n", ax_team_size(team), setup);
  // Warmup and all recorded iterations verify every output element outside the
  // timer.
  uint64_t checksum = 0;
  for (unsigned trial = 0; trial <= trials; ++trial) {
    start = ns();
    bool ok = ax_team_run(team, n, saxpy, &k);
    uint64_t elapsed = ns() - start;
    if (!ok) {
      ax_team_destroy(team);
      free(a);
      free(b);
      free(out);
      return 2;
    }
    uint64_t total = 0;
    for (size_t i = 0; i < n; ++i) {
      double expected = (double)(i % 7 + 2 * (i % 5));
      if (out[i] != expected) {
        fputs("incorrect output\n", stderr);
        ax_team_destroy(team);
        free(a);
        free(b);
        free(out);
        return 3;
      }
      total += (uint64_t)out[i];
      // Make a skipped callback observable in the next iteration.
      out[i] = -1.;
    }
    checksum = total;
    printf("%" PRIu64 "\n", elapsed);
  }
  start = ns();
  ax_team_destroy(team);
  uint64_t teardown = ns() - start;
  printf("%" PRIu64 "\n%" PRIu64 "\n", teardown, checksum);
  free(a);
  free(b);
  free(out);
  return 0;
}
