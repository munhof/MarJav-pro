#!/data/data/com.termux/files/usr/bin/bash
# Exact one-off orchestration used on the discovered MarJav installation.
# Preconditions: independently verified backup, trial-final.json, and preflight.
set -eu
run_dir=$1
trap 'result=$?; printf "%s\n" "$result" > "$run_dir/production-run.exit"' EXIT
test "$(cat "$run_dir/production-preflight.exit")" = 0
python - "$run_dir/trial-final.json" <<'PY'
import json,sys
assert all(json.load(open(sys.argv[1]))['tests'].values())
PY
(cd "$run_dir/backup" && sha256sum -c SHA256SUMS > "$run_dir/backup-recheck.log")
printf 'stopping service\n' > "$run_dir/production-progress"
sv -w 40 down "$PREFIX/var/service/odoo"
bash "$run_dir/install_modules.sh" odoo /var/lib/odoo production "$run_dir"
printf 'configuring\n' > "$run_dir/production-progress"
PROOT_NO_SECCOMP=1 proot-distro login odoo-eval --user odoo \
    --env MARJAV_EXPECT_DATABASE=odoo --env MARJAV_BASELINE_PATH="$run_dir/baseline.json" -- \
    python3 /opt/odoo/odoo-bin shell -c /etc/odoo/odoo.conf -d odoo \
    --pidfile= --no-http --max-cron-threads=0 --shell-interface=python \
    < "$run_dir/configure_setup.py" > "$run_dir/production-configuration.log" 2>&1
printf 'final ORM verification\n' > "$run_dir/production-progress"
PROOT_NO_SECCOMP=1 proot-distro login odoo-eval --user odoo \
    --env MARJAV_BASELINE_PATH="$run_dir/baseline.json" --env MARJAV_REPORT_PATH="$run_dir/production-final.json" -- \
    python3 /opt/odoo/odoo-bin shell -c /etc/odoo/odoo.conf -d odoo \
    --pidfile= --no-http --max-cron-threads=0 --shell-interface=python \
    < "$run_dir/verify_setup.py" > "$run_dir/production-final.log" 2>&1
printf 'starting service\n' > "$run_dir/production-progress"
sv -w 30 up "$PREFIX/var/service/odoo"
curl -fsS --retry 20 --retry-connrefused --retry-delay 2 --max-time 60 \
    -o /dev/null 'http://127.0.0.1:8000/web/login?db=odoo'
printf 'complete\n' > "$run_dir/production-progress"
