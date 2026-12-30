#define _POSIX_C_SOURCE 200809L
#include "../../runtime/axiom_parallel.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

/* Test-only bench observer: no hooks in the timed dispatch. Observe actual
 * creation and normal teardown, not worker occupancy or callback counts. */
static unsigned requested_workers, actual_workers, creates, destroys;
static bool same_team, created_ok;
static ax_team *team_at_create;
static uint64_t setup_ns, teardown_ns;

bool __real_ax_team_create(unsigned, ax_team **);
void __real_ax_team_destroy(ax_team *);

static uint64_t now(void) {
  struct timespec ts;
  if (clock_gettime(CLOCK_MONOTONIC, &ts))
    abort();
  return (uint64_t)ts.tv_sec * UINT64_C(1000000000) + (uint64_t)ts.tv_nsec;
}

static void report(void) {
  fprintf(stderr,
          "axiom-bench-team requested=%u actual=%u creates=%u destroys=%u "
          "same_team=%u success=%u setup_ns=%llu teardown_ns=%llu\n",
          requested_workers, actual_workers, creates, destroys, (unsigned)same_team,
          (unsigned)created_ok, (unsigned long long)setup_ns,
          (unsigned long long)teardown_ns);
}

bool __wrap_ax_team_create(unsigned requested, ax_team **out) {
  if (creates == 0 && atexit(report))
    abort();
  ++creates;
  uint64_t start = now();
  bool ok = __real_ax_team_create(requested, out);
  setup_ns = now() - start;
  requested_workers = requested;
  created_ok = ok;
  team_at_create = ok ? *out : NULL;
  actual_workers = ax_team_size(team_at_create);
  return ok;
}

void __wrap_ax_team_destroy(ax_team *team) {
  ++destroys;
  same_team = team == team_at_create;
  uint64_t start = now();
  __real_ax_team_destroy(team);
  teardown_ns = now() - start;
}
