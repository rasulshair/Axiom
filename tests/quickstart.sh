#!/usr/bin/env bash
# Exercise the documented first run from a clean source tree without test tools.
set -euo pipefail
cd "$(dirname "$0")/.."
unset AXIOM_AXC
if [[ -e build/quickstart ]]; then
    echo "Use a fresh checkout to verify the first build." >&2
    exit 1
fi
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
example=examples/fit.ax
./axiom run "$example" >"$work/output"
diff -u examples/fit.out "$work/output"
echo "First build and line fit passed"
./axiom check "$example" >"$work/check" 2>&1 || { cat "$work/check" >&2; exit 1; }
if [[ -s "$work/check" ]]; then
    echo "Expected a silent successful check, got:" >&2
    cat "$work/check" >&2
    exit 1
fi
./axiom ir "$example" -O0 >"$work/fit.ll"
grep -Fq '@ax.predict(' "$work/fit.ll"
./axiom asm "$example" -O3 >"$work/fit.s"
grep -q '^main:' "$work/fit.s"
echo "Type check, LLVM IR and native assembly passed"
./axiom run "$example" -march=native >"$work/native.out"
diff -u examples/fit.out "$work/native.out"
./axiom ir bench/kernels/saxpy.ax -O3 -mavx2 --remarks >"$work/avx2.ll" 2>"$work/avx2.remarks"
build/quickstart/axc "$PWD/bench/kernels/saxpy.ax" -O3 -mavx2 --remarks --emit-llvm >"$work/raw-avx2.ll" 2>"$work/raw-avx2.remarks"
diff -u "$work/raw-avx2.ll" "$work/avx2.ll"
diff -u "$work/raw-avx2.remarks" "$work/avx2.remarks"
./axiom asm bench/kernels/saxpy.ax -O3 -march=native >"$work/native.s"
grep -q '^main:' "$work/native.s"
status=0
./axiom ir "$example" -mavx2 -march=native >"$work/conflict.out" 2>"$work/conflict.err" || status=$?
test "$status" -eq 2
test ! -s "$work/conflict.out"
grep -Fxq 'axiom: choose only one target option' "$work/conflict.err"
echo "Explicit target forwarding, native execution and conflicting-target diagnostic passed"
./axiom ir bench/kernels/saxpy.ax --via-ir -O3 >"$work/saxpy-plain.ll"
./axiom ir bench/kernels/saxpy.ax --via-ir -O3 --remarks >"$work/saxpy-located.ll" 2>"$work/remarks"
diff -u "$work/saxpy-plain.ll" "$work/saxpy-located.ll"
grep -Fq '[source saxpy.ax:' "$work/remarks"
echo "Source-located optimization inspection through the launcher passed"
control=tests/lit/ir/initialize.ax
./axiom graph "$control" >"$work/original.ir"
./axiom graph "$control" --ir-array-rse >"$work/proven.ir"
test "$(grep -c 'array_store ' "$work/original.ir")" -eq 2
test "$(grep -c 'array_store ' "$work/proven.ir")" -eq 1
./axiom run "$control" --via-ir --ir-array-rse >"$work/control.out"
printf '64\n' | diff -u - "$work/control.out"
sed 's/= 13.0;/= 14.0;/' "$control" >"$work/edited control.ax"
./axiom graph "$work/edited control.ax" --ir-array-rse >"$work/edited.ir"
test "$(grep -c 'array_store ' "$work/edited.ir")" -eq 2
./axiom run "$work/edited control.ax" --via-ir --ir-array-rse >"$work/control.out"
printf '65\n' | diff -u - "$work/control.out"
echo "Opt-in initialization-store proof and edited counterexample passed"
sed 's/predict(samples, 5.0)/predict(samples, 6.0)/' "$example" >"$work/edit.ax"
./axiom run "$work/edit.ax" >"$work/answer"
printf '2\n1\n13\n' | diff -u - "$work/answer"
sed 's/samples: \[f64; 5\]/samples: [f64; 4]/' "$example" >"$work/shape.ax"
status=0
./axiom check "$work/shape.ax" 2>"$work/diagnostic" || status=$?
test "$status" -eq 1
grep -Fq 'expected [f64; 5], got [f64; 4]' "$work/diagnostic"
echo "Edited prediction and incorrect array shape passed"
mean=examples/mean.ax
./axiom graph "$mean" >"$work/mean.ir"
grep -Fq 'print %' "$work/mean.ir"
./axiom run "$mean" --via-ir >"$work/mean.out"
diff -u examples/mean.out "$work/mean.out"
sed 's/let reading = 10.0/let reading = 6.0/' "$mean" >"$work/edited mean.ax"
./axiom run "$work/edited mean.ax" -O3 --via-ir >"$work/edited.out"
printf '4\n4.5\nfalse\n' | diff -u - "$work/edited.out"
./axiom ir "$mean" --via-ir -O0 >"$work/mean.ll"
grep -Fq 'call void @ax_print_f64' "$work/mean.ll"
./axiom asm "$mean" --via-ir >"$work/mean.s"
grep -Fq 'ax_print_f64' "$work/mean.s"
echo "Running mean, typed graph and experimental code generation passed"
scale=tests/lit/ir/constant_slots.ax
./axiom graph "$scale" --ir-cprop >"$work/scale.ir"
grep -Fq '= const 2.0 @12:' "$work/scale.ir"
./axiom run "$scale" --via-ir --ir-cprop --ir-dse -O0 >"$work/scale.out"
printf '0\n2\n4\n' | diff -u - "$work/scale.out"
sed -e 's/let choose = true;/let choose = false;/' \
    -e '/} else {/{n;s/scale = 2.0/scale = 3.0/;}' "$scale" >"$work/edited scale.ax"
./axiom graph "$work/edited scale.ax" --ir-cprop >"$work/edited scale.ir"
grep -Fq 'f64 = load ' "$work/edited scale.ir"
./axiom run "$work/edited scale.ax" --via-ir --ir-cprop --ir-dse -O0 >"$work/edited scale.out"
printf '0\n3\n6\n' | diff -u - "$work/edited scale.out"
echo "Constant scale and conflicting branch passed"
calls=tests/lit/ir/calls.ax
./axiom graph "$calls" --ir-cprop --ir-dse >"$work/calls.ir"
grep -Fq '= call weighted' "$work/calls.ir"
./axiom live "$calls" >"$work/calls.live"
grep -Fq 'calls={' "$work/calls.live"
./axiom run "$calls" --via-ir --ir-cprop --ir-dse >"$work/calls.out"
printf '2\n3\n4\n7\n120\nfalse\ntrue\n8\n' | diff -u - "$work/calls.out"
sed 's/trace(3)/trace(5)/' "$calls" >"$work/edited calls.ax"
./axiom run "$work/edited calls.ax" --via-ir --ir-cprop --ir-dse -O3 >"$work/edited calls.out"
printf '2\n5\n4\n8\n120\nfalse\ntrue\n8\n' | diff -u - "$work/edited calls.out"
echo "Verified scalar calls, recursion and edited arguments passed"
numerics=tests/lit/ir/numerics.ax
./axiom graph "$numerics" --ir-cprop --ir-dse >"$work/numerics.ir"
grep -Fq '= sqrt ' "$work/numerics.ir"
./axiom run "$numerics" --via-ir --ir-cprop --ir-dse >"$work/numerics.out"
printf '5\n2\n-2\n7\n-9\n2\ntrue\n' | diff -u - "$work/numerics.out"
sed 's/magnitude(3.0, 4.0)/magnitude(0.0, 4.0)/' "$numerics" >"$work/edited numerics.ax"
./axiom run "$work/edited numerics.ax" --via-ir --ir-cprop --ir-dse -O3 >"$work/edited numerics.out"
printf '4\n2\n-2\n7\n-9\n2\ntrue\n' | diff -u - "$work/edited numerics.out"
echo "Scalar magnitude, clipping, monotonic clock and edited input passed"
procedures=tests/lit/ir/procedures.ax
./axiom graph "$procedures" --ir-cprop --ir-dse >"$work/procedures.ir"
grep -Fq 'call_void countdown' "$work/procedures.ir"
./axiom run "$procedures" --via-ir --ir-cprop --ir-dse >"$work/procedures.out"
printf '1\n2\n3\n2\n1\n9\n' | diff -u - "$work/procedures.out"
sed 's/countdown(3)/countdown(2)/' "$procedures" >"$work/edited procedures.ax"
./axiom run "$work/edited procedures.ax" --via-ir --ir-cprop --ir-dse -O3 >"$work/edited procedures.out"
printf '1\n2\n2\n1\n9\n' | diff -u - "$work/edited procedures.out"
echo "Void procedures, recursion and edited countdown passed"
./axiom run examples/fit.ax --via-ir --ir-cprop --ir-dse -O3 >"$work/fit graph.out"
diff -u examples/fit.out "$work/fit graph.out"
./axiom graph examples/fit.ax --ir-cprop --ir-dse >"$work/fit graph.ir"
grep -Fq 'array_load ' "$work/fit graph.ir"
sed 's/predict(samples, 5.0)/predict(samples, 6.0)/' examples/fit.ax >"$work/edited graph fit.ax"
./axiom run "$work/edited graph fit.ax" --via-ir --ir-cprop --ir-dse >"$work/edited graph fit.out"
printf '2\n1\n13\n' | diff -u - "$work/edited graph fit.out"
echo "Array graph line fit and edited prediction passed"
./axiom run tests/lit/ir/array.ax --via-ir --ir-cprop --ir-dse >"$work/discarded array.out"
printf '8\n' | diff -u - "$work/discarded array.out"
echo "Discarded local and borrowed array references passed"
./axiom run tests/lit/ir/array_alias.ax --via-ir --ir-cprop --ir-dse >"$work/alias.out"
printf '6\n5\n6\n5\n12\n19\n' | diff -u - "$work/alias.out"
echo "Disjoint and forwarded array reference examples passed"
./axiom --help >"$work/help"
grep -Fq 'experimental graph compilation' "$work/help"
./axiom run tests/lit/ir/simd_tails.ax --via-ir --ir-cprop --ir-dse -O3 >"$work/simd.out"
test "$(wc -l < "$work/simd.out")" -eq 137
head -n 3 "$work/simd.out" | diff -u <(printf '%s\n' 14 9 4) -
./axiom ir tests/lit/ir/simd_tails.ax --via-ir --ir-cprop --ir-dse -O3 >"$work/simd.ll"
grep -Fq '@ax.scale' "$work/simd.ll"
build/quickstart/axc tests/lit/ir/simd_tails.ax --via-ir --ir-cprop --ir-dse -O3 --unchecked -mavx2 --no-inline --emit-llvm >"$work/simd-avx2.ll"
grep -Fq 'load <4 x double>' "$work/simd-avx2.ll"
echo "Checked row-tail example and explicit AVX2 inspection passed"
./axiom run examples/variance.ax -O3 >"$work/variance.out"
diff -u examples/variance.out "$work/variance.out"
sed 's/1000000000007.0;/1000000000011.0;/' examples/variance.ax >"$work/edited variance.ax"
./axiom run "$work/edited variance.ax" -O3 --via-ir >"$work/edited variance.out"
printf '1000000000005\n14\n' | diff -u - "$work/edited variance.out"
./axiom graph examples/variance.ax --ir-cprop >"$work/variance.ir"
grep -Fq 'array_load ' "$work/variance.ir"
echo "Large-offset population variance, edited reading and graph inspection passed"
./axiom run "$mean" --via-ir --ir-cprop --ir-dse --ir-slp --ir-unroll=late-clean -O2 >"$work/mean-clean.out"
diff -u examples/mean.out "$work/mean-clean.out"
./axiom run "$work/edited mean.ax" --via-ir --ir-cprop --ir-dse --ir-slp --ir-unroll=late-clean -O3 >"$work/mean-clean-edit.out"
printf '4\n4.5\nfalse\n' | diff -u - "$work/mean-clean-edit.out"
./axiom ir "$mean" --via-ir --ir-unroll=late-clean -O2 >"$work/mean-clean.ll"
./axiom asm "$mean" --via-ir --ir-unroll=late-clean -O2 >"$work/mean-clean.s"
grep -Fq 'ax_print_f64' "$work/mean-clean.ll"
grep -Fq 'ax_print_f64' "$work/mean-clean.s"
status=0
./axiom run "$mean" --via-ir --ir-unroll=late-clean -O1 >"$work/invalid-clean.out" 2>"$work/invalid-clean.err" || status=$?
test "$status" -eq 2
test ! -s "$work/invalid-clean.out"
grep -Fq 'serial --via-ir compilation at -O2 or -O3' "$work/invalid-clean.err"
echo "Opt-in late-clean mean, edited values, IR/assembly and mode rejection passed"
launcher="$PWD/axiom"
cmake --install build/quickstart --prefix "$work/stage"
mv "$work/stage" "$work/local install"
(
    cd "$work"
    prefix="$work/local install"
    "$prefix/bin/axc" --version
    "$prefix/bin/axc" "$prefix/share/axiom/examples/fit.ax" -O2 -o fit
    ./fit >installed.out
    diff -u "$prefix/share/axiom/examples/fit.out" installed.out
    "$prefix/bin/axc" "$prefix/share/axiom/examples/variance.ax" -O3 --via-ir -o variance
    ./variance >installed-variance.out
    diff -u "$prefix/share/axiom/examples/variance.out" installed-variance.out
    "$prefix/bin/axc" "$prefix/share/axiom/examples/fit.ax" -O3 --via-ir --ir-unroll=late-clean -o clean-fit
    ./clean-fit >installed-clean-fit.out
    diff -u "$prefix/share/axiom/examples/fit.out" installed-clean-fit.out
    cd "$prefix/bin"
    AXIOM_AXC=axc "$launcher" check "$prefix/share/axiom/examples/variance.ax"
    AXIOM_AXC=axc "$launcher" run "$prefix/share/axiom/examples/variance.ax" -O3 >"$work/relative-compiler.out"
    diff -u "$prefix/share/axiom/examples/variance.out" "$work/relative-compiler.out"
)
echo "Relocated installation and native execution passed"
echo "Bare relative AXIOM_AXC uses relocated installed compiler passed"
