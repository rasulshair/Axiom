#define _POSIX_C_SOURCE 200809L
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

void ax_print_i64(int64_t x) { printf("%" PRId64 "\n", x); }
void ax_print_f64(double x) { printf("%.17g\n", x); }
void ax_print_bool(int32_t x) { puts(x ? "true" : "false"); }
double ax_clock(void) {
  struct timespec now;
  if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
    perror("clock_gettime");
    exit(2);
  }
  return (double)now.tv_sec + (double)now.tv_nsec * 1e-9;
}
void *ax_alloc(int64_t n) {
  void *ptr = calloc((size_t)n, sizeof(double));
  if (!ptr) {
    fputs("axiom: allocation failed\n", stderr);
    exit(2);
  }
  return ptr;
}
void ax_free(void *ptr) { free(ptr); }
_Noreturn void ax_bounds(int64_t line, int64_t col, int64_t idx, int64_t size) {
  fprintf(stderr,
          "axiom:%" PRId64 ":%" PRId64 ": index %" PRId64 " outside [0, %" PRId64 ")\n",
          line, col, idx, size);
  exit(2);
}
_Noreturn void ax_bad_div(int64_t line, int64_t col) {
  fprintf(stderr, "axiom:%" PRId64 ":%" PRId64 ": invalid i64 division\n", line, col);
  exit(2);
}
