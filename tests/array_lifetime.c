/* GNU link wrappers for the numerical fixture: observe actual allocations,
 * without changing the compiler or allocation runtime. */
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

void *__real_ax_alloc(int64_t n);
void __real_ax_free(void *ptr);

static void *stack[4];
static unsigned depth, allocations, peak;

static void finish(void) {
  if (depth != 0 || allocations != 4 || peak != 2) {
    fprintf(stderr, "unexpected allocation lifetime: depth=%u count=%u peak=%u\n", depth,
            allocations, peak);
    abort();
  }
}

__attribute__((constructor)) static void start(void) {
  if (atexit(finish) != 0)
    abort();
}

void *__wrap_ax_alloc(int64_t n) {
  if (depth == sizeof(stack) / sizeof(stack[0]) || n != 8193)
    abort();
  void *ptr = __real_ax_alloc(n);
  stack[depth++] = ptr;
  ++allocations;
  if (depth > peak)
    peak = depth;
  return ptr;
}

void __wrap_ax_free(void *ptr) {
  if (depth == 0 || stack[depth - 1] != ptr)
    abort();
  --depth;
  __real_ax_free(ptr);
}
