#include "axiom_parallel.h"
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static int fail_create = -1, fail_alloc, fail_mutex, fail_cond = -1;
static unsigned creates, joins, mutex_inits, mutex_destroys, cond_inits, cond_destroys;
int __real_pthread_create(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);
int __real_pthread_join(pthread_t, void **);
void *__real_calloc(size_t, size_t);
int __real_pthread_mutex_init(pthread_mutex_t *, const pthread_mutexattr_t *);
int __real_pthread_mutex_destroy(pthread_mutex_t *);
int __real_pthread_cond_init(pthread_cond_t *, const pthread_condattr_t *);
int __real_pthread_cond_destroy(pthread_cond_t *);
int __wrap_pthread_mutex_init(pthread_mutex_t *m, const pthread_mutexattr_t *a) {
  ++mutex_inits;
  return fail_mutex ? EAGAIN : __real_pthread_mutex_init(m, a);
}
int __wrap_pthread_mutex_destroy(pthread_mutex_t *m) {
  ++mutex_destroys;
  return __real_pthread_mutex_destroy(m);
}
int __wrap_pthread_cond_init(pthread_cond_t *c, const pthread_condattr_t *a) {
  if ((int)cond_inits++ == fail_cond)
    return EAGAIN;
  return __real_pthread_cond_init(c, a);
}
int __wrap_pthread_cond_destroy(pthread_cond_t *c) {
  ++cond_destroys;
  return __real_pthread_cond_destroy(c);
}

int __wrap_pthread_create(pthread_t *t, const pthread_attr_t *a, void *(*f)(void *),
                          void *p) {
  if ((int)creates++ == fail_create)
    return EAGAIN;
  return __real_pthread_create(t, a, f, p);
}
int __wrap_pthread_join(pthread_t t, void **result) {
  ++joins;
  return __real_pthread_join(t, result);
}
void *__wrap_calloc(size_t n, size_t s) { return fail_alloc ? NULL : __real_calloc(n, s); }

struct workload {
  size_t n;
  atomic_uint visits[257], calls;
};
static void visit(size_t lo, size_t hi, void *ptr) {
  struct workload *w = ptr;
  assert(lo < hi && hi <= w->n);
  atomic_fetch_add(&w->calls, 1);
  for (size_t i = lo; i < hi; ++i)
    atomic_fetch_add(&w->visits[i], 1);
}
static void check(ax_team *team, size_t n, unsigned expected_calls) {
  struct workload w = {.n = n};
  assert(ax_team_run(team, n, visit, &w));
  assert(atomic_load(&w.calls) == expected_calls);
  for (size_t i = 0; i < n; ++i)
    assert(atomic_load(&w.visits[i]) == 1);
}
static void *dispatch_multiple(void *ptr) {
  ax_team *team = ptr;
  for (unsigned i = 0; i < 64; ++i)
    check(team, 257, ax_team_size(team));
  return NULL;
}
struct reentry {
  ax_team *team;
  atomic_uint rejected;
};
static void must_not_run(size_t lo, size_t hi, void *ctx) {
  (void)lo;
  (void)hi;
  (void)ctx;
  abort();
}
static void try_reenter(size_t lo, size_t hi, void *ptr) {
  (void)lo;
  (void)hi;
  struct reentry *r = ptr;
  assert(!ax_team_run(r->team, 1, must_not_run, NULL));
  atomic_fetch_add(&r->rejected, 1);
}
struct dispatch_gate {
  ax_team *team;
  pthread_mutex_t lock;
  pthread_cond_t cond;
  bool entered, release;
};
static void gated_callback(size_t lo, size_t hi, void *ptr) {
  (void)lo;
  (void)hi;
  struct dispatch_gate *g = ptr;
  assert(pthread_mutex_lock(&g->lock) == 0);
  g->entered = true;
  assert(pthread_cond_broadcast(&g->cond) == 0);
  while (!g->release)
    assert(pthread_cond_wait(&g->cond, &g->lock) == 0);
  assert(pthread_mutex_unlock(&g->lock) == 0);
}
static void *gated_dispatch(void *ptr) {
  struct dispatch_gate *g = ptr;
  assert(ax_team_run(g->team, 17, gated_callback, g));
  return NULL;
}
static void check_overlapping(ax_team *team) {
  struct dispatch_gate g = {.team = team};
  assert(pthread_mutex_init(&g.lock, NULL) == 0);
  assert(pthread_cond_init(&g.cond, NULL) == 0);
  pthread_t caller;
  assert(__real_pthread_create(&caller, NULL, gated_dispatch, &g) == 0);
  assert(pthread_mutex_lock(&g.lock) == 0);
  while (!g.entered)
    assert(pthread_cond_wait(&g.cond, &g.lock) == 0);
  assert(pthread_mutex_unlock(&g.lock) == 0);
  assert(!ax_team_run(team, 17, must_not_run, NULL));
  assert(ax_team_run(team, 0, NULL, NULL));
  assert(pthread_mutex_lock(&g.lock) == 0);
  g.release = true;
  assert(pthread_cond_broadcast(&g.cond) == 0);
  assert(pthread_mutex_unlock(&g.lock) == 0);
  assert(__real_pthread_join(caller, NULL) == 0);
  assert(pthread_cond_destroy(&g.cond) == 0);
  assert(pthread_mutex_destroy(&g.lock) == 0);
  check(team, 17, ax_team_size(team));
}
struct ranges {
  atomic_uint count;
  struct {
    size_t lo, hi;
  } ranges[AX_TEAM_MAX_WORKERS];
};
static void huge_range(size_t lo, size_t hi, void *ptr) {
  struct ranges *r = ptr;
  unsigned i = atomic_fetch_add(&r->count, 1);
  assert(i < AX_TEAM_MAX_WORKERS && lo < hi);
  r->ranges[i].lo = lo;
  r->ranges[i].hi = hi;
}
int main(void) {
  ax_team *team = (ax_team *)(uintptr_t)1;
  assert(!ax_team_create(0, &team) && team == NULL);
  assert(!ax_team_create(AX_TEAM_MAX_WORKERS + 1, &team) && team == NULL);
  assert(!ax_team_create(2, NULL));
  assert(ax_team_create(1, &team) && !team && creates == 0 && ax_team_size(team) == 1);
  check(team, 0, 0);
  check(team, 1, 1);
  check(team, 17, 1);
  assert(ax_team_run(NULL, 0, NULL, NULL));
  assert(!ax_team_run(NULL, 1, NULL, NULL));
  assert(ax_team_create(4, &team) && team && ax_team_size(team) == 4 && creates == 3);
  for (unsigned i = 0; i < 64; ++i) {
    check(team, 0, 0);
    check(team, 1, 1);
    check(team, 3, 3);
    check(team, 257, 4);
  }
  struct reentry attempt = {.team = team};
  assert(ax_team_run(team, 1, try_reenter, &attempt));
  assert(ax_team_run(team, 17, try_reenter, &attempt));
  assert(atomic_load(&attempt.rejected) == 5);
  check_overlapping(team);
  struct ranges r = {0};
  assert(ax_team_run(team, SIZE_MAX, huge_range, &r));
  assert(atomic_load(&r.count) == 4);
  size_t next = 0;
  for (unsigned i = 0; i < 4; ++i) {
    unsigned j = 0;
    while (j < 4 && r.ranges[j].lo != next)
      ++j;
    assert(j < 4);
    next = r.ranges[j].hi;
  }
  assert(next == SIZE_MAX);
  ax_team_destroy(team);
  assert(joins == 3);
  for (int fail = 0; fail < 3; ++fail) {
    creates = joins = 0;
    fail_create = fail;
    assert(ax_team_create(4, &team) && team == NULL);
    assert(creates == (unsigned)fail + 1 && joins == (unsigned)fail);
    check(team, 257, 1);
    ax_team_destroy(team);
  }
  fail_create = -1;
  fail_alloc = 1;
  creates = joins = 0;
  assert(ax_team_create(4, &team) && !team && creates == 0);
  check(team, 17, 1);
  fail_alloc = 0;
  for (int fail = -1; fail < 2; ++fail) {
    mutex_inits = mutex_destroys = cond_inits = cond_destroys = 0;
    fail_mutex = fail == -1;
    fail_cond = fail;
    assert(ax_team_create(4, &team) && !team && creates == 0);
    assert(mutex_inits == 1 && mutex_destroys == (unsigned)(fail != -1));
    assert(cond_inits == (fail == -1 ? 0 : (unsigned)fail + 1));
    assert(cond_destroys == (fail == -1 ? 0 : (unsigned)fail));
    check(team, 17, 1);
  }
  fail_mutex = 0;
  fail_cond = -1;
  ax_team *other = NULL;
  assert(ax_team_create(3, &team) && team && ax_team_create(2, &other) && other);
  assert(!ax_team_run(team, 1, NULL, NULL));
  pthread_t caller;
  assert(__real_pthread_create(&caller, NULL, dispatch_multiple, other) == 0);
  dispatch_multiple(team);
  assert(__real_pthread_join(caller, NULL) == 0);
  ax_team_destroy(other);
  ax_team_destroy(team);
  assert(creates == joins);
  creates = joins = 0;
  assert(ax_team_create(AX_TEAM_MAX_WORKERS, &team) && team &&
         ax_team_size(team) == AX_TEAM_MAX_WORKERS);
  check(team, 17, 17);
  check(team, 257, AX_TEAM_MAX_WORKERS);
  ax_team_destroy(team);
  assert(creates == AX_TEAM_MAX_WORKERS - 1 && joins == creates);
  puts("PASS worker bounds, exact partition, repeated dispatch, overflow-sized "
       "ranges, independent teams, rejected reentry/overlap, partial setup rollback, "
       "allocation/condition fallback and teardown");
}
