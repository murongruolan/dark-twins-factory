#!/usr/bin/env bash
# Read-only Ubuntu preflight. Run as the same user that will run the factory.
export LC_ALL=C
failed=0

report() {
    printf '%s %s %s\n' "$1" "$2" "${3:--}"
    if [[ $2 != ok ]]; then failed=1; fi
}

check_git() {
    local output
    if ! command -v git >/dev/null; then
        report git missing
    elif output=$(git --version 2>/dev/null) &&
         [[ $output =~ ^git\ version\ ([0-9]+\.[0-9]+\.[0-9]+(\.windows\.[0-9]+)?)$ ]]; then
        report git ok "${BASH_REMATCH[1]}"
    else
        report git unavailable
    fi
}

check_python() {
    local cmd=python3 output
    if ! command -v python3 >/dev/null; then
        cmd=python
        if ! command -v python >/dev/null; then
            report python missing
            return
        fi
    fi

    if ! output=$("$cmd" --version 2>&1) ||
       [[ ! $output =~ ^Python\ ([0-9]{1,3})\.([0-9]{1,3})(\.[0-9]+)?$ ]]; then
        report python unavailable
    elif (( 10#${BASH_REMATCH[1]} < 3 ||
            (10#${BASH_REMATCH[1]} == 3 && 10#${BASH_REMATCH[2]} < 12) )); then
        report python too_old "${output#Python }"
    else
        report python ok "${output#Python }"
    fi
}

# Capture diagnostics privately. Only append validated stdout on success, so a
# warning on stderr can't become the reported version or mask a valid reply.
server_version() {
    local version
    version=$(timeout -k 1s 5s docker --host "$1" version --format '{{.Server.Version}}') || return "$?"
    [[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+([+~-][a-zA-Z0-9.+~-]+)?$ ]] || return 1
    printf '\n%s' "$version"
}

engine_error() {
    # Earlier warnings (e.g. unreadable client config) don't establish why
    # the engine probe failed. Match only its final diagnostic.
    local message=${2##*$'\n'}
    if [[ $1 == 124 || $1 == 137 ]]; then
        report docker timeout
        return
    fi
    case ${message,,} in
        *'permission denied'*|*'access denied'*|*'access is denied'*|*'authorization denied'*)
            report docker denied ;;
        *) report docker unavailable ;;
    esac
}

check_docker() {
    local host result
    if ! command -v docker >/dev/null; then
        report docker missing
        return
    fi

    # A host override alone selects the default context. If both variables
    # are set, leave precedence to the installed Docker CLI.
    if [[ -z ${DOCKER_CONTEXT:-} && -n ${DOCKER_HOST:-} && $DOCKER_HOST != unix:///?* ]]; then
        report docker unavailable
        return
    fi

    # Inspect metadata only. The CLI resolves the active context and host
    # overrides. Allow only absolute Unix sockets, never TCP/SSH endpoints.
    # Both timeouts including kill grace total at most 9 seconds.
    host=$(timeout -k 1s 2s docker context inspect --format '{{.Endpoints.docker.Host}}' 2>/dev/null) || {
        engine_error "$?" ''
        return
    }
    if [[ $host != unix:///?* || $host == *[[:cntrl:]]* ]]; then
        report docker unavailable
        return
    fi

    # Pin the inspected socket even if the context changes between calls.
    unset DOCKER_HOST DOCKER_CONTEXT
    if result=$(server_version "$host" 2>&1); then
        report docker ok "${result##*$'\n'}"
    else
        engine_error "$?" "$result"
    fi
}

check_git
check_python
check_docker
exit "$failed"
