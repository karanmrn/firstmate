fm_profile_hold_churn() {
  hold_watch_surface() {
    local dir=$1 out=$2 capture=$3 text=$4 started rc=0 elapsed
    printf '%s\n' "$text" > "$capture"
    started=$(date +%s)
    hold_watch_launch "$dir" "$out" "$capture"
    wait_for_exit "$HOLD_WATCH_PID" 300 || rc=$?
    elapsed=$(( $(date +%s) - started ))
    printf 'HOLD_SURFACE seconds=%s rc=%s case=%s text=%s\n' "$elapsed" "$rc" "${dir##*/}" "$text"
    cat "$out"
    if [ "$rc" -ne 0 ]; then
      cp -R "$TMP_ROOT" ~/.no-mistakes/evidence/01M8RWG94KXQKGJKTW0X5T9QYN/held-churn-failure-state
      reap "$HOLD_WATCH_PID"
      return 1
    fi
  }
  test_open_captain_call_bounds_stale_churn
}
