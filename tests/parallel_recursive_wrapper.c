/* Test-only observer for synchronous dispatch across recursive frames.
 * Callback addresses are labelled by first appearance, never printed. */
#include "../runtime/axiom_parallel.h"
#include <stdio.h>
#include <stdlib.h>

static ax_team *initial_team;
static ax_range_fn callbacks[2];
static unsigned calls, distinct, null_runs, team_size, successful;
static size_t initial_count;
static bool stable_team = true, stable_count = true, stable_size = true;
static char trace[65];

bool __real_ax_team_run(ax_team *, size_t, ax_range_fn, void *);

static void report(void) {
  fprintf(stderr,
          "axiom-test-recursive runs=%u trace=%s distinct=%u stable_team=%u "
          "stable_count=%u count=%zu null_runs=%u team_size=%u stable_size=%u "
          "successful=%u\n",
          calls, trace, distinct, (unsigned)stable_team, (unsigned)stable_count,
          initial_count, null_runs, team_size, (unsigned)stable_size, successful);
}

bool __wrap_ax_team_run(ax_team *team, size_t count, ax_range_fn fn, void *ctx) {
  unsigned size = ax_team_size(team);
  if (!calls) {
    if (atexit(report))
      abort();
    initial_team = team;
    initial_count = count;
    team_size = size;
  }
  unsigned label = 0;
  while (label < distinct && callbacks[label] != fn)
    ++label;
  if (label == distinct) {
    if (distinct == 2)
      abort();
    callbacks[distinct++] = fn;
  }
  if (calls >= sizeof trace - 1)
    abort();
  trace[calls++] = (char)('A' + label);
  stable_team = stable_team && team == initial_team;
  stable_count = stable_count && count == initial_count;
  stable_size = stable_size && size == team_size;
  null_runs += team == NULL;
  bool ok = __real_ax_team_run(team, count, fn, ctx);
  successful += ok;
  return ok;
}
