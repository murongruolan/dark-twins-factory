#!/usr/bin/env bash
# Test the public entry point, never the machine's Docker CLI or engine.
set -eu
unset CDPATH DOCKER_HOST DOCKER_CONTEXT git_version py_version engine
unset -f git python3 python docker timeout
script=$(cd -- "$(dirname -- "$0")/.." && pwd)/scripts/preflight.sh
tmp=$(mktemp -d)
tmp=$(cd -- "$tmp" && pwd)
trap 'rm -rf -- "$tmp"' EXIT
bin=$tmp/bin
mkdir "$bin"
cd "$tmp"

export real_timeout real_sleep
real_timeout=$(type -P timeout)
real_sleep=$(type -P sleep)
export secret='TOKEN_FAKE_7d4f' socket='unix:///tmp/private path/docker.sock'
export calls="$tmp/engine-calls"

cat >"$bin/timeout" <<'SH'
#!/bin/bash
exec "$real_timeout" "$@"
SH
cat >"$bin/git" <<'SH'
#!/bin/bash
[[ $1 == --version ]] || exit 2
echo "$secret" >&2
echo "git version ${git_version:-2.43.0}"
SH
cat >"$bin/python3" <<'SH'
#!/bin/bash
[[ $1 == --version ]] || exit 2
echo "Python ${py_version:-3.12.3}"
SH
cat >"$bin/python" <<'SH'
#!/bin/bash
[[ $1 == --version ]] || exit 2
echo 'Python 3.13.1'
SH
cat >"$bin/docker" <<'SH'
#!/bin/bash
if [[ $1 == context && $2 == inspect ]]; then
    case ${DOCKER_CONTEXT:-} in
        local) echo "$socket" ;;
        remote) echo "ssh://$secret@remote.invalid" ;;
        hung) exec "$real_sleep" 15 ;;
        broken) echo "$secret" >&2; exit 1 ;;
        *) echo "${DOCKER_HOST:-$socket}" ;;
    esac
    exit 0
fi
echo engine >>"$calls"
[[ $1 == --host && $2 == "$socket" && $3 == version &&
   $4 == --format && $5 == '{{.Server.Version}}' ]] || exit 2
echo "$secret $socket" >&2
case ${engine:-ok} in
    ok) echo '29.10.2' ;;
    denied) echo 'connect: Permission denied' >&2; exit 1 ;;
    plugin) echo 'Error response from daemon: authorization denied by plugin' >&2; exit 1 ;;
    warning) echo 'WARNING: opening config: permission denied' >&2
             echo 'Cannot connect to the Docker daemon' >&2; exit 1 ;;
    down) echo 'connect: connection refused' >&2; exit 1 ;;
    bad) echo "29.10.2 $secret" ;;
    hung) exec "$real_sleep" 15 ;;
    *) exit 2 ;;
esac
SH
chmod +x "$bin"/*

# Compare actual bytes, including the last newline. Never echo bad output.
check() {
    local name=$1 expected=$2 rc=0
    : >"$calls"
    PATH="$bin" "$BASH" "$script" >out 2>err || rc=$?
    printf 'git %s\npython %s\ndocker %s\n' "$3" "$4" "$5" >want
    if [[ $rc != "$expected" || -s err ]] || ! cmp -s want out ||
       grep -Fq -e "$secret" -e "$socket" out err; then
        echo "FAIL: $name (exit $rc, expected $expected; check output and redaction)" >&2
        exit 1
    fi
    if [[ ${6:-probe} == skip && -s $calls || ${6:-probe} == probe && ! -s $calls ]]; then
        echo "FAIL: $name unexpected engine probe count" >&2
        exit 1
    fi
    echo "PASS: $name"
}

g='ok 2.43.0'
p='ok 3.12.3'
d='ok 29.10.2'
check green 0 "$g" "$p" "$d"
py_version=3.9.19 check old-python3-no-fallback 1 "$g" 'too_old 3.9.19' "$d"
py_version=3.12 check threshold 0 "$g" 'ok 3.12' "$d"
py_version=4.0.0 check next-major 0 "$g" 'ok 4.0.0' "$d"
py_version=$secret check malformed-python 1 "$g" 'unavailable -' "$d"
git_version=$secret check malformed-git 1 'unavailable -' "$p" "$d"
engine=denied check permission 1 "$g" "$p" 'denied -'
engine=plugin check authorization 1 "$g" "$p" 'denied -'
engine=warning check unrelated-warning 1 "$g" "$p" 'unavailable -'
engine=down check unreachable 1 "$g" "$p" 'unavailable -'
engine=bad check malformed-version 1 "$g" "$p" 'unavailable -'
engine=hung check timeout 1 "$g" "$p" 'timeout -'
DOCKER_HOST="$socket" check local-host 0 "$g" "$p" "$d"
DOCKER_HOST="tcp://$secret@remote.invalid" check remote-host 1 "$g" "$p" 'unavailable -' skip
DOCKER_CONTEXT=remote check remote-context 1 "$g" "$p" 'unavailable -' skip
DOCKER_CONTEXT=broken check no-context 1 "$g" "$p" 'unavailable -' skip
DOCKER_CONTEXT=hung check metadata-timeout 1 "$g" "$p" 'timeout -' skip
DOCKER_CONTEXT=remote DOCKER_HOST="$socket" check remote-wins 1 "$g" "$p" 'unavailable -' skip
DOCKER_CONTEXT=local DOCKER_HOST="ssh://remote.invalid" check local-wins 0 "$g" "$p" "$d"

mv "$bin/docker" docker
check missing-docker 1 "$g" "$p" 'missing -' skip
mv docker "$bin/docker"
mv "$bin/python3" python3
check python-fallback 0 "$g" 'ok 3.13.1' "$d"
mv python3 "$bin/python3"
rm "$bin/git"
check missing-git 1 'missing -' "$p" "$d"
py_version=3.9.1 engine=denied check mixed 1 'missing -' 'too_old 3.9.1' 'denied -'
rm "$bin/python" "$bin/python3" "$bin/docker"
check all-missing 1 'missing -' 'missing -' 'missing -' skip
