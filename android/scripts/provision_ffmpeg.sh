#!/usr/bin/env bash
set -euo pipefail

FFMPEG_VERSION="8.1.1"
FFMPEG_SHA256="b6863adde98898f42602017462871b5f6333e65aec803fdd7a6308639c52edf3"
PREBUILT_ARM64_URL="https://raw.githubusercontent.com/hzw1199/Android-FFmpeg-Prebuilt/90231cc0105aef4f76926b911535f5eb73511b86/ffmpeg-${FFMPEG_VERSION}/bin"
PREBUILT_ARM64_FFMPEG_SHA256="480defd776199b5434008565974de5bf99822371c3cd9c1f130fda2c57de6439"
PREBUILT_ARM64_FFPROBE_SHA256="e66d481eb55af07282ea4efcdba5d18b564f809e9e40441dede7cc6ee9f88224"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
API_LEVEL="$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["min_sdk"])' "${SCRIPT_DIR}/../toolchain.json")"
JNI_DIR="${SCRIPT_DIR}/../app/src/main/jniLibs"
WORK_DIR="${WORK_DIR:-$(mktemp -d)}"
mkdir -p "${WORK_DIR}"

if (( $# > 0 )); then
    ABIS=("$@")
else
    mapfile -t ABIS < <(python3 "${SCRIPT_DIR}/../../scripts/ci/android_abis.py")
fi

fetch_arm64() {
    local out_dir="$1"
    mkdir -p "${out_dir}"
    if [[ ! -f "${out_dir}/libffmpeg.so" || ! -f "${out_dir}/libffprobe.so" ]]; then
        curl -fL --retry 5 --retry-delay 5 -o "${out_dir}/libffmpeg.so" "${PREBUILT_ARM64_URL}/ffmpeg"
        curl -fL --retry 5 --retry-delay 5 -o "${out_dir}/libffprobe.so" "${PREBUILT_ARM64_URL}/ffprobe"
    fi
    (cd "${out_dir}" && sha256sum -c - <<SUMS
${PREBUILT_ARM64_FFMPEG_SHA256}  libffmpeg.so
${PREBUILT_ARM64_FFPROBE_SHA256}  libffprobe.so
SUMS
    )
    chmod +x "${out_dir}/libffmpeg.so" "${out_dir}/libffprobe.so"
}

fetch_sources() {
    [[ -d "${WORK_DIR}/ffmpeg-${FFMPEG_VERSION}" ]] && return
    curl -fL --retry 5 --retry-delay 5 -o "${WORK_DIR}/ffmpeg.tar.xz" "https://ffmpeg.org/releases/ffmpeg-${FFMPEG_VERSION}.tar.xz"
    echo "${FFMPEG_SHA256}  ${WORK_DIR}/ffmpeg.tar.xz" | sha256sum -c -
    tar -xf "${WORK_DIR}/ffmpeg.tar.xz" -C "${WORK_DIR}"
}

build_from_sources() {
    local abi="$1" out_dir="$2" arch cpu clang ldflags="-pie"
    case "${abi}" in
        armeabi-v7a) arch=arm; cpu=armv7-a; clang=armv7a-linux-androideabi ;;
        x86_64) arch=x86_64; cpu=x86-64; clang=x86_64-linux-android; ldflags="-pie -Wl,-z,max-page-size=16384" ;;
        *) echo "ABI sans recette de compilation ffmpeg : ${abi}" >&2; exit 2 ;;
    esac
    if [[ -x "${out_dir}/libffmpeg.so" && -x "${out_dir}/libffprobe.so" ]]; then
        echo "ffmpeg/ffprobe ${abi} déjà présents dans ${out_dir}"
        return
    fi
    : "${ANDROID_NDK_HOME:?ANDROID_NDK_HOME doit pointer vers le NDK (r28c)}"
    local toolchain="${ANDROID_NDK_HOME}/toolchains/llvm/prebuilt/linux-x86_64"
    local cc="${toolchain}/bin/${clang}${API_LEVEL}-clang"
    if [[ "${abi}" == x86_64 ]]; then
        command -v nasm >/dev/null || { echo "nasm est requis pour compiler ffmpeg ${abi}" >&2; exit 1; }
    fi
    fetch_sources
    local build_dir="${WORK_DIR}/build-${abi}"
    rm -rf "${build_dir}"
    mkdir -p "${build_dir}"
    (
        cd "${build_dir}"
        "${WORK_DIR}/ffmpeg-${FFMPEG_VERSION}/configure" \
            --enable-cross-compile --target-os=android --arch="${arch}" --cpu="${cpu}" \
            --cc="${cc}" --cxx="${cc}++" \
            --ar="${toolchain}/bin/llvm-ar" --nm="${toolchain}/bin/llvm-nm" \
            --ranlib="${toolchain}/bin/llvm-ranlib" --strip="${toolchain}/bin/llvm-strip" \
            --disable-gpl --disable-nonfree --disable-doc --disable-debug \
            --disable-ffplay --enable-ffmpeg --enable-ffprobe \
            --enable-small --enable-pic --enable-jni --enable-mediacodec \
            --disable-vulkan --disable-autodetect \
            --extra-cflags="-Os -fPIE" --extra-ldflags="${ldflags}"
        make -j"$(nproc)" ffmpeg ffprobe
    )
    mkdir -p "${out_dir}"
    "${toolchain}/bin/llvm-strip" --strip-unneeded -o "${out_dir}/libffmpeg.so" "${build_dir}/ffmpeg"
    "${toolchain}/bin/llvm-strip" --strip-unneeded -o "${out_dir}/libffprobe.so" "${build_dir}/ffprobe"
    chmod +x "${out_dir}/libffmpeg.so" "${out_dir}/libffprobe.so"
}

for abi in "${ABIS[@]}"; do
    if [[ "${abi}" == arm64-v8a ]]; then
        fetch_arm64 "${JNI_DIR}/${abi}"
    else
        build_from_sources "${abi}" "${JNI_DIR}/${abi}"
    fi
    ls -l "${JNI_DIR}/${abi}"
done
