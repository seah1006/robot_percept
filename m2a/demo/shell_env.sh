# Sourced by the demo entrypoints after re-rooting to the worktree.
configure_demo_gl() {
    if [[ -n ${M2A_GL_ENV:-} ]]; then
        if [[ ! -r $M2A_GL_ENV ]]; then
            printf 'M2A_GL_ENV를 읽을 수 없습니다: %s\n' "$M2A_GL_ENV" >&2
            return 1
        fi
        source "$M2A_GL_ENV"
    elif command -v nvidia-smi >/dev/null; then
        export MUJOCO_GL=egl
        unset GALLIUM_DRIVER MESA_D3D12_DEFAULT_ADAPTER_NAME PYOPENGL_PLATFORM
    elif [[ -n ${WSL_DISTRO_NAME:-} ]] || grep -qi microsoft /proc/sys/kernel/osrelease \
            || { [[ -r /sys/class/drm/card0/device/vendor ]] && grep -qx 0x1002 /sys/class/drm/card0/device/vendor; }; then
        local gl_env="$PWD/sim_test/gl_env.sh"
        [[ -r $gl_env ]] || gl_env="$HOME/work/robot_percept/sim_test/gl_env.sh"
        source "$gl_env"
    else
        export MUJOCO_GL=${MUJOCO_GL:-egl}
    fi
}

is_demo_pid() {
    local pid=$1
    [[ $pid =~ ^[1-9][0-9]*$ && -O /proc/$pid && -r /proc/$pid/cmdline ]] || return 1
    local -a args=()
    mapfile -d '' -t args < "/proc/$pid/cmdline" || return 1
    [[ ${args[1]:-} == -m && ${args[2]:-} == m2a.demo.app ]]
}
