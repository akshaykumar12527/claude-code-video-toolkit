#!/bin/bash
# Disposable Ubuntu Pod only. Never pass registry or API credentials here.
set -eu
exec >/tmp/setup.log 2>&1
mountpoint -q /vault
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y --no-install-recommends python3
useradd --create-home --shell /bin/bash ue4
install -m 700 -d -o ue4 -g ue4 /home/ue4/runtime

until test -f /tmp/bundle.ready; do sleep 1; done
echo "$1  /tmp/toolkit.zip" | sha256sum -c -
mkdir /opt/toolkit
python3 -m zipfile -e /tmp/toolkit.zip /opt/toolkit
# The extraction helper needs Python and GNU tar only. Install graphics in parallel.
apt-get install -y --no-install-recommends ca-certificates ffmpeg python3-pil libegl1 libgl1 libglx0 libvulkan1 vulkan-tools libasound2t64 libatk1.0-0t64 libatk-bridge2.0-0t64 libcairo2 libfontconfig1 libfreetype6 libgbm1 libglu1-mesa libnss3 libnspr4 libpango-1.0-0 libpangocairo-1.0-0 libsm6 libxcomposite1 libxcursor1 libxdamage1 libxi6 libxkbcommon-x11-0 libxrandr2 libxrender1 libxss1 libxtst6 libxv1 x11-xkb-utils xdg-user-dirs xdg-utils libavahi-client3 libxinerama1 libxext6 libxfixes3 libxkbcommon0 libx11-xcb1 libpulse0 libdrm2 fonts-dejavu-core &
packages=$!
cd /home/ue4
as_editor=(runuser -u ue4 -- env -i HOME=/home/ue4 USER=ue4 PATH=/usr/local/bin:/usr/bin:/bin XDG_RUNTIME_DIR=/home/ue4/runtime LANG=C.UTF-8)
"${as_editor[@]}" /bin/bash -se -- "$3" <<'STUDIO'
exec >studio.log 2>&1
trap 'echo engine > startup-failed; sleep 40' ERR
python3 /opt/toolkit/examples/unreal-studio/restore_engine.py --cache "/vault/epic-$1" --out "$HOME/UnrealEngine" --prefetch
STUDIO
wait "$packages"
if [[ "${7:-no}" == reference ]]; then
    apt-get install -y --no-install-recommends python3-venv
    "${as_editor[@]}" python3 -m venv --system-site-packages /home/ue4/reference-env
    "${as_editor[@]}" /home/ue4/reference-env/bin/python -m pip install --only-binary=:all: --disable-pip-version-check numpy==2.4.6 OpenEXR==3.5.5
fi
exec "${as_editor[@]}" /bin/bash -se -- "$2" "$4" "$5" "${6:-no}" "${7:-no}" <<'STUDIO'
exec >>studio.log 2>&1
phase=graphics
trap 'echo "$phase" > startup-failed; sleep 40' ERR
vulkaninfo --summary >graphics.log 2>&1
grep 'deviceName.*NVIDIA' graphics.log
t=/opt/toolkit/tools
if test "$1" = blank; then
    test ! -e film && test ! -L film || exit 1
else
    phase=snapshot
    store=/vault/studio-takes
    if test -d /opt/toolkit/private-take; then
        store=/opt/toolkit/private-take
    fi
    python3 "$t/unreal_snapshot.py" --store "$store" restore "$1" --project film
fi
phase=preflight
python3 "$t/unreal_smoke.py" --check
phase=editor
opts=()
if [[ "$4" = yes ]]; then
    test "$1" = blank
    opts+=(--distance-fields)
fi
python3 "$t/unreal_controller.py" --project film start "${opts[@]}" --idle-timeout "$2" --max-seconds "$3"
trap - ERR
# A supervised reference can restart the editor on clean copies. The outer
# timeout and stopAt still apply. The controller must keep renewing the hold.
if [[ "$1" = blank && "$5" = reference ]]; then
    while test -f reference-active && (( $(date +%s) - $(stat -c %Y reference-active) < $2 )); do
        sleep 5
    done
    exit 0
fi
# Returning a sequence from a restored take never writes to the shared volume.
if test "$1" != blank && test -f return-request; then
    arc=$(cat return-request)
    [[ "$arc" =~ ^Arc_[0-9a-f]{10}$ ]]
    python3 "$t/unreal_snapshot.py" --store store save --project film --expect-sequence "$arc" > returned.tmp
    mv returned.tmp published.json
    sleep 240
fi
if test "$1" = blank && test -f publish-request; then
    arc=$(cat publish-request)
    [[ "$arc" =~ ^Arc_[0-9a-f]{10}$ ]]
    python3 "$t/unreal_snapshot.py" --store store save --project film --expect-sequence "$arc" > saved.json
    take=$(python3 -c 'import json; print(json.load(open("saved.json"))["snapshot"])')
    python3 "$t/unreal_snapshot.py" --store store replicate "$take" --to /vault/studio-takes > published.tmp
    mv published.tmp published.json
    # Foreground lease timeout still applies if the client disconnects.
    sleep 240
fi
STUDIO
