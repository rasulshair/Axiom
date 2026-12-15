#include "kernels.hpp"
#include <benchmark/benchmark.h>
namespace {
void trial(benchmark::State &state, const char *kind) {
  for (auto ignored : state) {
    state.PauseTiming();
    {
      reference::Input input(kind, state.range(0));
      state.ResumeTiming();
      input.run();
      benchmark::ClobberMemory();
      state.PauseTiming();
      auto check = input.checksum();
      benchmark::DoNotOptimize(check);
    }
    state.ResumeTiming();
  }
}
BENCHMARK_CAPTURE(trial, matmul, "matmul")->Arg(128)->Arg(256)->Arg(512)->Arg(1024);
BENCHMARK_CAPTURE(trial, dot, "dot")->Arg(1000000)->Arg(10000000);
BENCHMARK_CAPTURE(trial, saxpy, "saxpy")->Arg(1000000)->Arg(10000000);
BENCHMARK_CAPTURE(trial, sum, "sum")->Arg(10000000);
BENCHMARK_CAPTURE(trial, max, "max")->Arg(10000000);
BENCHMARK_CAPTURE(trial, stencil, "stencil")->Arg(512)->Arg(1024);
} // namespace
BENCHMARK_MAIN();
