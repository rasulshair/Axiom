/* GNU link wrappers: observe the native program's real allocation lifetimes.
 * Used only by the test; the production runtime is unmodified. */
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

void *__real_ax_alloc(int64_t n);
void __real_ax_free(void *ptr);

struct allocation {
  void *pointer;
  int64_t elements;
};
static struct allocation live[32];
static unsigned depth;

static void finish(void) {
  if (depth != 0)
    abort();
}

__attribute__((constructor)) static void start(void) {
  if (atexit(finish) != 0)
    abort();
}

void *__wrap_ax_alloc(int64_t n) {
  if (depth == sizeof(live) / sizeof(live[0]))
    abort();
  void *ptr = __real_ax_alloc(n);
  live[depth++] = (struct allocation){ptr, n};
  fprintf(stderr, "alloc %" PRId64 " depth=%u\n", n, depth);
  return ptr;
}

void __wrap_ax_free(void *ptr) {
  if (depth == 0 || live[depth - 1].pointer != ptr)
    abort();
  fprintf(stderr, "free %" PRId64 " depth=%u\n", live[depth - 1].elements, depth);
  --depth;
  __real_ax_free(ptr);
}
