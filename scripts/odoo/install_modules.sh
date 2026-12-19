#!/data/data/com.termux/files/usr/bin/bash
# One-off maintenance operation. Backups and evidence remain private on the phone.
set -eu
database=$1
data_dir=$2
stage=$3
run_dir=$4
case "$stage:$database" in
    trial:marjav_setup_stage_*|production:odoo) ;;
    *) echo 'Unexpected installation target' >&2; exit 2 ;;
esac
test -s "$run_dir/backup-verification.json"
test -s "$run_dir/baseline.json"
trap 'result=$?; printf "%s\n" "$result" > "$run_dir/$stage-install.exit"' EXIT
for module in purchase sale_management mrp product_expiry; do
    state=$(psql -U odoo_admin -d "$database" -Atc "SELECT state FROM ir_module_module WHERE name='$module'")
    if [ "$state" != installed ]; then
        printf 'installing %s\n' "$module" > "$run_dir/$stage-progress"
        PROOT_NO_SECCOMP=1 proot-distro login odoo-eval --user odoo -- \
            python3 /opt/odoo/odoo-bin -c /etc/odoo/odoo.conf \
            -d "$database" --data-dir "$data_dir" --pidfile= \
            --init="$module" --without-demo=True --stop-after-init \
            --no-http --max-cron-threads=0 \
            > "$run_dir/$stage-install-$module.log" 2>&1
    fi
    printf 'verifying %s\n' "$module" > "$run_dir/$stage-progress"
    PROOT_NO_SECCOMP=1 proot-distro login odoo-eval --user odoo \
        --env MARJAV_BASELINE_PATH="$run_dir/baseline.json" \
        --env MARJAV_REPORT_PATH="$run_dir/$stage-checkpoint-$module.json" \
        --env MARJAV_CHECKPOINT_MODULE="$module" -- \
        python3 /opt/odoo/odoo-bin shell -c /etc/odoo/odoo.conf \
        -d "$database" --data-dir "$data_dir" --pidfile= \
        --no-http --max-cron-threads=0 --shell-interface=python \
        < "$run_dir/verify_setup.py" > "$run_dir/$stage-checkpoint-$module.log" 2>&1
done
printf 'modules complete\n' > "$run_dir/$stage-progress"
