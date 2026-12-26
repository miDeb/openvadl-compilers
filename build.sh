#!/usr/bin/env bash
# Builds the llc that OpenVADL generates for a processor:
#   build.sh <folder with OpenVADL> riscv64|aarch64        result: llc.xz
set -euo pipefail
OPENVADL="$(cd "$1" && pwd)"
case "$2" in
  riscv64) SPEC=sys/risc-v/rv64im.vadl; NAME=rv64im ;;
  aarch64) SPEC=sys/aarch64/aarch64-abi.vadl; NAME=aarch64temp ;;
  *) echo "riscv64 or aarch64"; exit 1 ;;
esac

# What was different in older versions: the folder of the processors, Java, LLVM
[ -e "$OPENVADL/$SPEC" ] || SPEC="vadl/test/resources/testSource/$SPEC"
if grep -q "gradle-8" "$OPENVADL/gradle/wrapper/gradle-wrapper.properties"; then export JAVA_HOME="$JAVA_HOME_21_X64" PATH="$JAVA_HOME_21_X64/bin:$PATH"; fi
LLVM="$(grep -oE "llvmorg-[0-9.]+" "$OPENVADL/vadl/main/resources/templates/lcb/LcbMakeFile" | head -1)"

echo "::group::OpenVADL"
# Downloads fail now and then ("too many requests"), so try up to three times
for pause in 60 180 0; do
  if (cd "$OPENVADL" && ./gradlew --no-daemon --console=plain :vadl-cli:installDist); then break; fi
  [ $pause != 0 ] || exit 1
  sleep $pause
done
LIB="$OPENVADL/vadl-cli/build/install/openvadl/lib"
rm -rf generated
(cd "$OPENVADL" && java --enable-native-access=ALL-UNNAMED -Xmx8g -cp "$LIB/*" -Djava.library.path="$LIB" \
  vadl.cli.Main lcb "$SPEC" -t "$NAME" -o "$OLDPWD/generated")
echo "::endgroup::"

echo "::group::LLVM"
if [ ! -d llvm-project ]; then
  git clone -q --depth 1 --branch "$LLVM" --filter=blob:none --sparse https://github.com/llvm/llvm-project.git
  git -C llvm-project sparse-checkout set llvm cmake third-party
fi
cp -r generated/lcb/llvm/. llvm-project/llvm/
# Two generated files are so large that optimizing them takes most of the time on AArch64
for f in MCCodeEmitter MCExpr; do
  echo "set_source_files_properties($NAME$f.cpp PROPERTIES COMPILE_OPTIONS -O0)"
done >> "llvm-project/llvm/lib/Target/$NAME/MCTargetDesc/CMakeLists.txt"
cmake -G Ninja -S llvm-project/llvm -B build -DCMAKE_BUILD_TYPE=Release -DLLVM_ENABLE_ASSERTIONS=ON \
  -DLLVM_TARGETS_TO_BUILD= -DLLVM_EXPERIMENTAL_TARGETS_TO_BUILD="$NAME" \
  -DCMAKE_C_COMPILER=clang-18 -DCMAKE_CXX_COMPILER=clang++-18 -DLLVM_USE_LINKER=lld-18 -DLLVM_CCACHE_BUILD=ON \
  -DLLVM_STATIC_LINK_CXX_STDLIB=ON -DLLVM_ENABLE_ZLIB=OFF -DLLVM_ENABLE_ZSTD=OFF -DLLVM_ENABLE_LIBXML2=OFF -DLLVM_ENABLE_LIBEDIT=OFF \
  -DLLVM_INCLUDE_TESTS=OFF -DLLVM_INCLUDE_BENCHMARKS=OFF -DLLVM_INCLUDE_EXAMPLES=OFF
ninja -C build llc
echo "::endgroup::"

ccache --show-stats || true
strip -o llc build/bin/llc
./llc --version
xz -T0 -c llc > llc.xz
ls -l llc llc.xz
