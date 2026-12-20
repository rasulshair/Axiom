#include "axiom_parallel.h"
#include <pthread.h>
#include <stdlib.h>

struct worker {
  pthread_t handle;
  struct ax_team *team;
  unsigned id;
};
struct ax_team {
  pthread_mutex_t mutex;
  pthread_cond_t work, done;
  unsigned workers, created, generation, remaining;
  bool stop, running;
  size_t count;
  ax_range_fn fn;
  void *context;
  struct worker threads[AX_TEAM_MAX_WORKERS - 1];
};

/* After initialization a failed lock/wait/join indicates an invariant or
 * platform failure. Do not repeat callbacks or free storage still in use. */
static void checked(int error) {
  if (error)
    abort();
}

static void run_partition(unsigned id, unsigned workers, size_t count, ax_range_fn fn,
                          void *ctx) {
  unsigned active = count < workers ? (unsigned)count : workers;
  if (id >= active)
    return;
  size_t each = count / active, extra = count % active;
  size_t begin = (size_t)id * each + (id < extra ? id : extra);
  size_t length = each + (id < extra);
  fn(begin, begin + length, ctx);
}

static void *worker_main(void *arg) {
  struct worker *worker = arg;
  ax_team *team = worker->team;
  unsigned seen = 0;
  checked(pthread_mutex_lock(&team->mutex));
  for (;;) {
    while (!team->stop && team->generation == seen)
      checked(pthread_cond_wait(&team->work, &team->mutex));
    if (team->stop)
      break;
    seen = team->generation;
    size_t count = team->count;
    ax_range_fn fn = team->fn;
    void *ctx = team->context;
    checked(pthread_mutex_unlock(&team->mutex));
    run_partition(worker->id, team->workers, count, fn, ctx);
    checked(pthread_mutex_lock(&team->mutex));
    if (--team->remaining == 0)
      checked(pthread_cond_signal(&team->done));
  }
  checked(pthread_mutex_unlock(&team->mutex));
  return NULL;
}

void ax_team_destroy(ax_team *team) {
  if (!team)
    return;
  checked(pthread_mutex_lock(&team->mutex));
  if (team->running)
    abort(); /* Lifetime misuse: never free an active dispatch. */
  team->stop = true;
  checked(pthread_cond_broadcast(&team->work));
  checked(pthread_mutex_unlock(&team->mutex));
  for (unsigned i = 0; i < team->created; ++i)
    checked(pthread_join(team->threads[i].handle, NULL));
  checked(pthread_cond_destroy(&team->done));
  checked(pthread_cond_destroy(&team->work));
  checked(pthread_mutex_destroy(&team->mutex));
  free(team);
}

bool ax_team_create(unsigned requested, ax_team **out) {
  if (!out)
    return false;
  *out = NULL;
  if (!requested || requested > AX_TEAM_MAX_WORKERS)
    return false;
  if (requested == 1)
    return true;
  ax_team *team = calloc(1, sizeof(*team));
  if (!team)
    return true;
  if (pthread_mutex_init(&team->mutex, NULL)) {
    free(team);
    return true;
  }
  if (pthread_cond_init(&team->work, NULL)) {
    checked(pthread_mutex_destroy(&team->mutex));
    free(team);
    return true;
  }
  if (pthread_cond_init(&team->done, NULL)) {
    checked(pthread_cond_destroy(&team->work));
    checked(pthread_mutex_destroy(&team->mutex));
    free(team);
    return true;
  }
  team->workers = requested;
  for (unsigned i = 0; i + 1 < requested; ++i) {
    struct worker *w = &team->threads[i];
    w->team = team;
    w->id = i + 1;
    if (pthread_create(&w->handle, NULL, worker_main, w)) {
      ax_team_destroy(team);
      return true;
    }
    ++team->created;
  }
  *out = team;
  return true;
}

unsigned ax_team_size(const ax_team *team) { return team ? team->workers : 1; }

bool ax_team_run(ax_team *team, size_t count, ax_range_fn fn, void *ctx) {
  if (!count)
    return true;
  if (!fn)
    return false;
  if (!team) {
    fn(0, count, ctx);
    return true;
  }
  checked(pthread_mutex_lock(&team->mutex));
  if (team->running) {
    checked(pthread_mutex_unlock(&team->mutex));
    return false;
  }
  team->running = true;
  if (count == 1) {
    checked(pthread_mutex_unlock(&team->mutex));
    fn(0, count, ctx);
    checked(pthread_mutex_lock(&team->mutex));
    team->running = false;
    checked(pthread_mutex_unlock(&team->mutex));
    return true;
  }
  team->count = count;
  team->fn = fn;
  team->context = ctx;
  team->remaining = team->created;
  ++team->generation;
  checked(pthread_cond_broadcast(&team->work));
  checked(pthread_mutex_unlock(&team->mutex));
  run_partition(0, team->workers, count, fn, ctx);
  checked(pthread_mutex_lock(&team->mutex));
  while (team->remaining)
    checked(pthread_cond_wait(&team->done, &team->mutex));
  /* Do not retain a pointer to the caller-owned callback context. */
  team->count = 0;
  team->fn = NULL;
  team->context = NULL;
  team->running = false;
  checked(pthread_mutex_unlock(&team->mutex));
  return true;
}
