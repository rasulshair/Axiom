/* Link only into the race-test binary. Observe actual worker creation and
 * teardown, and optionally fail the second pthread_create before it starts. */
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned attempts, created, joined, injected;

int __real_pthread_create(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);
int __real_pthread_join(pthread_t, void **);

static void report(void) {
  fprintf(stderr, "axiom-test-team attempts=%u created=%u joined=%u injected=%u\n",
          attempts, created, joined, injected);
}

int __wrap_pthread_create(pthread_t *thread, const pthread_attr_t *attr,
                          void *(*start)(void *), void *arg) {
  if (!attempts && atexit(report))
    abort();
  ++attempts;
  const char *mode = getenv("AXIOM_TEST_SETUP");
  if (attempts == 2 && mode && !strcmp(mode, "fail-second")) {
    ++injected;
    return EAGAIN;
  }
  int error = __real_pthread_create(thread, attr, start, arg);
  if (!error)
    ++created;
  return error;
}

int __wrap_pthread_join(pthread_t thread, void **result) {
  int error = __real_pthread_join(thread, result);
  if (!error)
    ++joined;
  return error;
}
