#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd -- "$(dirname -- "$0")"
root=$(pwd -P)

usage() {
    cat <<'EOF'
Usage: ./build.sh test [--require TEST]
       ./build.sh prepare PRODUCT [--board BOARD] [--refresh [MODULE] [--check]]
       ./build.sh init-local PRODUCT NAME [options]
       ./build.sh fixture {prepare|show|plan} NAME [RECIPE]
       ./build.sh verify IMAGE.wic [--product NAME] [--board BOARD] [--uboot-deb UBOOT.deb] [--robot USER] [--network] [--mdns HOSTNAME] [--vision|--inference] [--require PACKAGE ...] [--require-config MODULE ...]
       ./build.sh parse [PRODUCT] [--board BOARD]
       ./build.sh finish PRODUCT [--board BOARD]
       ./build.sh {show|plan} [PRODUCT [--board BOARD] [RECIPE]]
       ./build.sh build [PRODUCT [--board BOARD] [RECIPE]] [--offline]
  test     Run offline host tests without Docker
  verify   Check a Wic image offline (extended checks execute trusted ARM64 code)
  parse    Parse the native BitBake metadata without building packages
  show     Print image metadata or a selected recipe (show PRODUCT RECIPE)
  plan     Resolve the native task graph without running tasks
  prepare  Fill missing managed inputs (--refresh queries upstream, --check previews only)
  build    Prepare missing inputs and build (--offline forbids managed module downloads)
  finish   Complete pending native tasks after successful Wic creation
PRODUCT: config/products/NAME.yml (default minimal) or a local-NAME site recipe.
--board temporarily overrides the inherited board without renaming the product.
init-local --help describes private login and host identity provisioning.
fixture is for metadata regression tests only.
EOF
}
fail() { printf 'RoboForge: %s\n' "$*" >&2; exit 2; }

fixture=false
case ${1:-help} in
    -h|--help|help) usage; exit 0 ;;
    init-local)
        shift
        [[ ! -L cache ]] || fail 'refusing symlink: cache'
        mkdir -p cache
        exec 9<cache
        flock -n 9 || fail 'another build owns this workspace'
        exec python3 -B -m scripts.init_local "$@" ;;
    fixture)
        shift
        [[ ${1:-} == show || ${1:-} == plan || ${1:-} == prepare ]] || fail 'expected fixture prepare, show or plan'
        fixture=true
        action=$1 ;;
    verify)
        shift
        PYTHONPATH="$root" exec python3 -B tests/verify_sdmmc.py "$@" ;;
    test)
        if [[ $# == 3 && $2 == --require ]]; then
            PYTHONPATH="$root:$root/tests" exec python3 -B -c '
import sys, unittest
suite = unittest.defaultTestLoader.loadTestsFromName(sys.argv[1])
result = unittest.TextTestRunner(verbosity=2).run(suite)
if result.skipped or not result.testsRun:
    sys.exit("Required suite failed: skipped or empty selection")
sys.exit(0 if result.wasSuccessful() else 1)
' "$3"
        fi
        (( $# == 1 )) || fail 'expected test [--require TEST]'
        bash -n tests/native.sh
        bash -n build.sh
        bash -n scripts/inside.sh
        PYTHONPATH="$root" exec python3 -B -m unittest discover -s tests -v ;;
    finish) action=finish ;;
    prepare) (( $# >= 2 )) || fail "product required"; action=$1 ;;
    parse|show|plan|build) action=$1 ;;
    *) usage >&2; exit 2 ;;
esac
board=
args=()
while (( $# )); do
    if [[ $1 == --board ]]; then
        ! $fixture || fail 'fixture boards are fixed'
        [[ -z $board && ${2:-} =~ ^[A-Za-z0-9][A-Za-z0-9-]*$ ]] || fail 'expected one --board BOARD'
        board=$2
        shift 2
    else
        args+=("$1")
        shift
    fi
done
set -- "${args[@]}"
if [[ $action == finish || $action == prepare ]]; then
    (( $# >= 2 )) || fail 'product required'
    [[ $action != finish || $# == 2 ]] || fail 'finish requires one product'
fi
recipe=
if [[ $action == build && ${!#} == --offline ]]; then
    set -- "${@:1:$#-1}"
    offline=true
else
    offline=false
fi
if [[ $action == prepare ]]; then
    :
elif [[ $action != parse && $# == 3 ]]; then
    [[ $3 =~ ^[a-z0-9][a-z0-9.+-]+$ ]] || fail 'invalid recipe name'
    recipe=$3
elif (( $# > 2 )); then
    fail 'expected a single product name'
fi
product=${2-minimal}
[[ $product =~ ^[a-z0-9][a-z0-9-]*$ ]] || fail 'invalid product name'
if $fixture; then
    case $product in
        base) config=kas/noble.yml ;;
        cm5) config=kas/minicore.yml ;;
        *) config="tests/fixtures/kas/$product.yml"
           if [[ -f tests/fixtures/recipes/$product.yml ]]; then
               config="tests/fixtures/recipes/$product.yml"
           fi ;;
    esac
    if [[ $action == prepare && $config != tests/fixtures/recipes/* ]]; then
        fail 'only YAML product fixtures support prepare'
    fi
    product="fixture-$product"
else
    case $product in
        local-?*)
            config="config/recipes/$product.yml"
            if [[ -f config/products/$product.yml ]]; then
                [[ ! -e $config ]] || fail "ambiguous product: $product"
                config="config/products/$product.yml"
            fi ;;
        *) config="config/products/$product.yml" ;;
    esac
fi
[[ -f $config && ! -L $config ]] || fail "unknown product: $product"
(( EUID != 0 )) || fail 'run as the workspace owner'
[[ $root != *:* ]] || fail 'workspace path contains a colon'
for dir in cache build output private cache/isar cache/identity cache/downloads cache/query.yml; do
    [[ ! -L $dir ]] || fail "refusing symlink: $dir"
done
mkdir -p cache
exec 9<cache
flock -n 9 || fail 'another build owns this workspace'
image=ghcr.io/siemens/kas/kas-isar@sha256:48726e0a4f40f98bd7da28410172a9e424f9f7ebea58a59d46f5da95aa5b7842
# Called only by the resolver below, while this process owns the workspace lock.
# stdin holds module requirements. Neither the site overlay nor HOME is mounted.
rf_module_session() {
    set -euo pipefail
    local mode=$1 root=$PWD access=ro
    local -a net=(--network none)
    local -a mounts=(
        --user "$UID:$(id -g)" -w /work --entrypoint /bin/bash
        --tmpfs /run/rf:mode=1777 --tmpfs /work/build:mode=1777
        -v "$identity/passwd:/etc/passwd:ro" -v "$identity/group:/etc/group:ro"
        -v "$root/scripts:/work/scripts:ro"
        -v "$root/kas/base.yml:/work/kas/base.yml:ro"
        -v "$root/layers/meta-roboforge-core:/work/layers/meta-roboforge-core:ro"
        -v "$root/layers/meta-roboforge-products:/work/layers/meta-roboforge-products:ro"
        -e HOME=/tmp -e TMPDIR=/tmp -e PYTHONDONTWRITEBYTECODE=1
        -e GIT_OPTIONAL_LOCKS=0 -e KAS_WORK_DIR=/work -e KAS_BUILD_DIR=/work/build
    )
    if [[ ! -d cache/isar ]]; then
        docker run --rm --init "${mounts[@]}" -v "$root/cache:/work/cache:rw" \
            "$image" /work/scripts/inside.sh framework kas/base.yml >&2
    fi
    mounts+=(-v "$root/cache/isar:/work/cache/isar:ro")
    if [[ $mode != local ]]; then
        net=()
        if [[ $mode == remote ]]; then access=rw; fi
    fi
    if [[ $access == rw ]]; then mkdir -p cache/downloads; fi
    if [[ -d cache/downloads ]]; then
        mounts+=(-v "$root/cache/downloads:/work/cache/downloads:$access")
    fi
    {
        if [[ $mode == local || $2 == public ]]; then printf '\n'; else gh auth token --hostname github.com || exit 1; fi
        cat
    } | docker run --rm -i --init "${net[@]}" "${mounts[@]}" "$image" \
        /work/scripts/inside.sh modules kas/base.yml "$mode"
}
export -f rf_module_session
export image

# Protect a completed image before resolving inputs or replacing the work tree.
if [[ $action == build || $action == finish ]]; then
    images=(build/tmp/deploy/images/*/*.wic)
    receipt=build/.roboforge-exported
    [[ ! -L $receipt ]] || fail 'unsafe delivery receipt'
    pending=false
    for wic in "${images[@]}"; do
        if [[ -s $wic && ! -L $wic && -s $wic.bmap ]] &&
           [[ ! -f $receipt || $(<"$receipt") != "$(stat -c '%d:%i:%s:%z' -- "$wic")" ]]; then
            pending=true
        fi
    done
    if [[ $action == finish ]]; then
        [[ -f build/.roboforge-workspace && ! -L build/.roboforge-workspace &&
           $(cat build/.roboforge-workspace) == "build $product " ]] || fail 'no matching full image job'
        $pending && [[ ${#images[@]} == 1 ]] || fail 'expected one unexported Wic'
        if [[ -s ${images[0]%/*}/roboforge.json ]]; then
            # Retry only the host export. Refuse mismatched board or saved inputs.
            [[ -f build/product.yml && ! -L build/product.yml ]] || fail 'missing or unsafe job configuration'
            python3 -B -m scripts.product "$config" build/product.yml finish "" "$board" >/dev/null
            python3 -B scripts/delivery.py "$product"
            stat -c '%d:%i:%s:%z' -- "${images[0]}" > "$receipt"
            exit 0
        fi
    elif $pending; then
        fail 'unexported Wic found; finish the original product or preserve build/ before rebuilding'
    fi
fi
if [[ $action == build ]]; then
    if [[ -e build ]] && [[ -n $(ls -A build) ]]; then
        [[ -f build/.roboforge-workspace && ! -L build/.roboforge-workspace ]] ||
            fail 'unmanaged build/ found. Preserve it outside build/ before continuing'
        # Keep BitBake stamps and its rootless work directories for retries.
        if [[ $(cat build/.roboforge-workspace) != "$action $product "* ]]; then
            fail 'use a separate checkout or move build/ aside before switching products'
        fi
        [[ -f build/product.yml && ! -L build/product.yml ]] || fail 'missing or unsafe job configuration'
    fi
fi
gid=$(id -g)
# Preserve the image's subordinate ID mappings. Bind only the two generated
# account databases, never host passwd/group, HOME, devices or the Docker socket.
identity="$root/cache/identity/${image##*:}-$UID-$gid"
[[ ! -L $identity ]] || fail 'invalid account cache'
mkdir -p -m 0700 "$identity"
for db in passwd group; do
    [[ ! -L $identity/$db && ! -L $identity/$db.pending ]] || fail 'invalid account file'
    if [[ ! -s $identity/$db ]]; then
        docker run --rm --network none --pull=missing --user "$UID:$gid" \
            --entrypoint /bin/cat "$image" "/etc/$db" |
            awk -F: -v OFS=: -v db="$db" -v uid="$UID" -v gid="$gid" '
                $1 == "builder" {
                    n++
                    $3 = (db == "passwd" ? uid : gid)
                    if (db == "passwd") $4 = gid
                    print
                    next
                }
                $3 == (db == "passwd" ? uid : gid) { conflict = 1 }
                { print }
                END { if (n != 1 || conflict || uid == 65534) exit 1 }
            ' > "$identity/$db.pending"
        mv -T "$identity/$db.pending" "$identity/$db"
    fi
done

export identity
if [[ $action == prepare ]]; then
    shift 2
    if [[ -n $board ]]; then set -- --board "$board" "$@"; fi
    exec python3 -B -m scripts.modules "$config" "$@"
fi
if [[ $config == config/recipes/* || $config == config/products/* || $config == tests/fixtures/recipes/* ]]; then
    overlay=cache/query.yml
    mode=$action
    if $offline; then mode=offline; fi
    if [[ $action == finish ]]; then
        overlay=build/product.yml
        [[ -f $overlay && ! -L $overlay ]] || fail 'missing or unsafe job configuration'
    fi
    builder=
    if [[ $action == build && -z $recipe ]]; then builder=$image; fi
    base=$(python3 -B -m scripts.product "$config" "$overlay" "$mode" "$builder" "$board")
    if [[ $action == build ]]; then overlay=build/product.yml; fi
    config="$base:/work/$overlay"
fi
if [[ $action == build ]]; then
    mkdir -p -m 0711 build
    if [[ $config == *:/work/build/product.yml ]]; then
        [[ ! -L build/product.yml ]] || fail 'unsafe product overlay'
        cp cache/query.yml build/product.yml
    fi
    printf '%s %s %s\n' "$action" "$product" "$recipe" > build/.roboforge-workspace
    mkdir -p -m 0755 build/tmp
    mkdir -p -m 0700 build/{conf,bitbake,cache,tmp/cache,tmp/stamps}
elif [[ $action != finish ]]; then
    # Give the temporary query mount a user-owned mount point.
    mkdir -p -m 0711 build
fi
# Neither deliveries nor private operator notes are build inputs.
mkdir -p -m 0700 output private
profile=(--tmpfs /work/build:mode=1777)
if [[ $action == build || $action == finish ]]; then
    # Native Isar rootless namespace operations. Never use --privileged.
    profile=(--security-opt seccomp=unconfined --security-opt apparmor=unconfined
             --security-opt systempaths=unconfined --cap-add=SYS_ADMIN)
fi
docker run --rm --init --pull=missing --user "$UID:$gid" "${profile[@]}" \
    -v "$root:/work:rw" --tmpfs /work/output:ro --tmpfs /work/private:ro -w /work \
    -v "$identity/passwd:/etc/passwd:ro" -v "$identity/group:/etc/group:ro" \
    -e HOME=/tmp -e TMPDIR=/tmp -e PYTHONDONTWRITEBYTECODE=1 \
    -e KAS_WORK_DIR=/work -e KAS_BUILD_DIR=/work/build \
    --entrypoint /bin/bash "$image" /work/scripts/inside.sh "$action" "$config" "$recipe"
if [[ ( $action == build || $action == finish ) && -z $recipe ]]; then
    python3 -B scripts/delivery.py "$product"
    images=(build/tmp/deploy/images/*/*.wic)
    if (( ${#images[@]} == 1 )) && [[ -s ${images[0]} ]]; then
        stat -c '%d:%i:%s:%z' -- "${images[0]}" > "$receipt"
    fi
fi
