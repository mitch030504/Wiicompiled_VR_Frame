#!/usr/bin/env bash
# Build the Linux runtime, OpenXR and the Steam Frame's settings included, around a synthetic four-
# instruction game: the Linux counterpart of Test-Recompilation.ps1. No disc, mod or generated/ is
# used. Links the stock prebuilt Dawn, so the bridge that needs the patched one is left as stubs.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
stage=${1:-$repo/build/recomp-test}
jobs=${2:-$(nproc)}
[[ ! -e "$stage" ]] || { echo "Choose a fresh stage directory: $stage exists" >&2; exit 1; }
mkdir -p "$stage"
stage=$(cd "$stage" && pwd)
git -C "$repo" ls-files -z --cached --others --exclude-standard -- runtime aurora-main |
    tar -C "$repo" --null --files-from=- -cf - | tar -C "$stage" -xf -

python3 - "$stage" <<'PY'
import struct, sys, pathlib
stage = pathlib.Path(sys.argv[1])
dol = bytearray(0x114)
for offset, value in {
    0x00: 0x100, 0x48: 0x80001000, 0x90: 0x10,       # text[0]: file offset, address, length
    0x1C: 0x110, 0x64: 0x80600000, 0xAC: 4,          # data[0]
    0xD8: 0x80601000, 0xDC: 32, 0xE0: 0x80001000,    # BSS address and length, entry point
    0x100: 0x38600028, 0x104: 0x38630002,            # li r3,40; addi r3,r3,2
    0x108: 0x60000000, 0x10C: 0x4E800020,            # nop; blr
    0x110: 0x12345678,
}.items():
    struct.pack_into('>I', dol, offset, value)
(stage / 'synthetic.dol').write_bytes(dol)
(stage / 'synthetic-functions.txt').write_text('80001000 func_80001000')
(stage / 'recomp.yml').write_text('''schema_version: 1
workspace_root: .
project:
  id: ci-synthetic-dol
  display_name: CI Synthetic DOL
memory:
  base: 0x80000000
  size: 0x01800000
  sda_base: 0x80600000
  sda2_base: 0x80600000
inputs:
  dol:
    path: synthetic.dol
translation:
  entry_points: [0x80001000]
  function_map:
    path: synthetic-functions.txt
  allow_unsupported_instructions: false
runtime:
  native_abi_directories: []
  native_registration_root: runtime/src
output:
  root: generated
''')
PY

dotnet build "$repo/translator/src/Translator.Cli/Translator.Cli.csproj" -c Release --disable-build-servers
translator() { dotnet "$repo/translator/src/Translator.Cli/bin/Release/net8.0/Translator.Cli.dll" "$@"; }
translator translate-recursive 0x80001000 --project "$stage/recomp.yml" \
    --output-metadata "$stage/generated/base_translation_output.json" --threads "$jobs"
translator generate-data-init --project "$stage/recomp.yml"
translator emit-build-shards --project "$stage/recomp.yml"

cmake -S "$stage/runtime" -B "$stage/native-build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_C_COMPILER="${CC:-clang}" -DCMAKE_CXX_COMPILER="${CXX:-clang++}" -DCMAKE_EXE_LINKER_FLAGS=-fuse-ld=lld \
    -DMKW_BUILD_PRODUCTS=ON -DMKW_ENABLE_OPENXR=ON -DMKW_HEADSET=steam_frame
cmake --build "$stage/native-build" --target WiiCompiled --parallel "$jobs"
[[ -x "$stage/native-build/WiiCompiled" ]]
# The rest of the tree is the runtime's own tests, the VR and voice chat ones included.
cmake --build "$stage/native-build" --parallel "$jobs"
ctest --test-dir "$stage/native-build" --output-on-failure
echo "Synthetic recompilation passed (translation, data generation, runtime compilation, product link, and tests)."
