/* Test-only linker wrapper. All observations occur on the caller thread;
 * forwarding preserves the actual synchronous runtime behavior. */
#include "../runtime/axiom_parallel.h"
#include <stdio.h>
#include <stdlib.h>

static ax_team *first_team;
static ax_range_fn first_callback, second_callback;
static size_t first_count;
static unsigned calls, null_runs, team_size, successful;
static bool stable_team = true, stable_count = true, stable_size = true;
static bool first_again, distinct;

bool __real_ax_team_run(ax_team *, size_t, ax_range_fn, void *);

static void report(void) {
  fprintf(stderr,
          "axiom-test-dispatch runs=%u first_again=%u distinct=%u stable_team=%u "
          "stable_count=%u count=%zu null_runs=%u team_size=%u stable_size=%u "
          "successful=%u\n",
          calls, (unsigned)first_again, (unsigned)distinct, (unsigned)stable_team,
          (unsigned)stable_count, first_count, null_runs, team_size, (unsigned)stable_size,
          successful);
}

bool __wrap_ax_team_run(ax_team *team, size_t count, ax_range_fn fn, void *ctx) {
  unsigned size = ax_team_size(team);
  if (!calls) {
    if (atexit(report))
      abort();
    first_team = team;
    first_callback = fn;
    first_count = count;
    team_size = size;
  } else if (calls == 1) {
    second_callback = fn;
    distinct = first_callback != second_callback;
  } else if (calls == 2) {
    first_again = fn == first_callback && fn != second_callback;
  }
  stable_team = stable_team && team == first_team;
  stable_count = stable_count && count == first_count;
  stable_size = stable_size && size == team_size;
  ++calls;
  null_runs += team == NULL;
  bool ok = __real_ax_team_run(team, count, fn, ctx);
  successful += ok;
  return ok;
}
