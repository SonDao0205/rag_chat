#!/usr/bin/env zsh
# Phục hồi một bản sao lưu (scripts/backup.sh) vào một môi trường ĐÍCH tách biệt, rồi kiểm tra.
#
# Cách chạy:
#   zsh scripts/restore.sh --backup DIR --target-env FILE --confirm-target TÊN_DB \
#       [--port N] [--serving-env FILE] [--fake-models] [--skip-chat] [--force-empty-target] [--no-verify] [--dry-run]
#
# FILE --target-env là tệp .env của môi trường đích: DATABASE_URL (database MỚI), CHROMA_PATH,
# TEMP_DIR, UPLOADS_DIR (đường dẫn tuyệt đối khuyến nghị). Chỉ tệp này quyết định đích; biến môi
# trường của máy không được dùng. Script TỪ CHỐI khi:
#   - database hoặc thư mục đích trùng/lồng với môi trường đang phục vụ (--serving-env, mặc định
#     backend/.env cộng DATABASE_URL trong môi trường) hoặc với thư mục sao lưu;
#   - --confirm-target khác tên database đích;
#   - đích đã có dữ liệu (database có bảng, thư mục có tệp) mà không có --force-empty-target.
# --force-empty-target xóa database đích và nội dung thư mục đích (chỉ sau các kiểm tra trên).
# --dry-run chỉ in kế hoạch và kiểm tra điều kiện, không đổi gì.
#
# Các bước: kiểm sao lưu (sha256) -> tạo DB -> pg_restore -> chép uploads/temp/chroma -> migrate ->
# verify_restore --phase offline -> khởi động backend ở cổng --port (mặc định 18081) ->
# verify_restore --phase online -> dừng backend (trừ --keep-running).
# --fake-models chạy backend với mô hình/reranker giả để diễn tập khi không có API mô hình thật.
#
# Mã thoát:
#   0  phục hồi và kiểm tra đạt
#   1  lỗi khi phục hồi
#   2  sai cú pháp hoặc thiếu công cụ
#   3  bản sao lưu hỏng (thiếu manifest, sai sha256)
#   4  đích bị từ chối (trùng môi trường đang chạy, không rỗng, sai xác nhận)
#   6  phục hồi xong nhưng kiểm tra verify_restore có mục FAIL

emulate -L zsh
setopt no_unset pipe_fail

REPO_ROOT=${0:A:h:h}
SCRIPT_PATH=${0:A}
OPS=$REPO_ROOT/scripts/lib/rag_ops.py
PYTHON_BIN=${PYTHON_BIN:-}
if [[ -z $PYTHON_BIN ]]; then
  if [[ -x $REPO_ROOT/backend/.venv/bin/python ]]; then PYTHON_BIN=$REPO_ROOT/backend/.venv/bin/python
  else PYTHON_BIN=python3; fi
fi
PG_RESTORE_BIN=${PG_RESTORE_BIN:-pg_restore}
PSQL_BIN=${PSQL_BIN:-psql}

BACKUP_DIR=""
TARGET_ENV=""
CONFIRM=""
SERVING_ENV=$REPO_ROOT/backend/.env
PORT=18081
FORCE=0
DRY_RUN=0
NO_VERIFY=0
FAKE_MODELS=0
KEEP_RUNNING=0
SKIP_CHAT=0
APP_PID=""
LOG_DIR=""

usage() { sed -n '2,/^$/p' "$SCRIPT_PATH" | sed 's/^# \{0,1\}//' }
mask() { sed -E 's#(://[^:/@ ]+):[^@ ]*@#\1:***@#g' }
log() { print -r -- "[restore] $*" | mask }
err() { print -u2 -r -- "[restore] LỖI: $*" | mask }

while (( $# > 0 )); do
  case $1 in
    --backup) BACKUP_DIR=${2:-}; shift 2 ;;
    --target-env) TARGET_ENV=${2:-}; shift 2 ;;
    --confirm-target) CONFIRM=${2:-}; shift 2 ;;
    --serving-env) SERVING_ENV=${2:-}; shift 2 ;;
    --port) PORT=${2:-}; shift 2 ;;
    --force-empty-target) FORCE=1; shift ;;
    --no-verify) NO_VERIFY=1; shift ;;
    --fake-models) FAKE_MODELS=1; shift ;;
    --keep-running) KEEP_RUNNING=1; shift ;;
    --skip-chat) SKIP_CHAT=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) err "Tham số không hợp lệ: $1 (xem --help)"; exit 2 ;;
  esac
done

if [[ -z $BACKUP_DIR || -z $TARGET_ENV ]]; then err "Thiếu --backup hoặc --target-env."; exit 2; fi
if [[ $PORT != <-> ]] || (( PORT < 1024 || PORT > 65535 )); then err "--port phải trong 1024-65535."; exit 2; fi
if (( PORT == 8000 || PORT == 5173 )); then err "Cổng $PORT dành cho môi trường dev, chọn cổng khác."; exit 2; fi
for bin in $PG_RESTORE_BIN $PSQL_BIN $PYTHON_BIN; do
  if ! whence -p -- $bin >/dev/null 2>&1 && [[ ! -x $bin ]]; then err "Thiếu công cụ: $bin"; exit 2; fi
done
[[ -d $BACKUP_DIR ]] || { err "Không thấy thư mục sao lưu: $BACKUP_DIR"; exit 3 }
BACKUP_DIR=${BACKUP_DIR:A}
[[ -f $TARGET_ENV ]] || { err "Không thấy $TARGET_ENV"; exit 2 }

# --- 1. Kiểm bản sao lưu ---------------------------------------------------------------------
log "Kiểm bản sao lưu $BACKUP_DIR ..."
"$PYTHON_BIN" "$OPS" manifest-verify --backup-dir "$BACKUP_DIR" 2>&1 | mask
(( ${pipestatus[1]} == 0 )) || { err "Bản sao lưu hỏng hoặc thiếu manifest."; exit 3 }

# --- 2. Đọc cấu hình đích, chặn trùng môi trường đang chạy -----------------------------------
CONFIG=$("$PYTHON_BIN" "$OPS" shell-env --env-file "$TARGET_ENV" --target 2>&1) || { err "$CONFIG"; exit 2 }
eval "$CONFIG"
SERVING_ARG=()
[[ -f $SERVING_ENV ]] && SERVING_ARG=(--serving-env "$SERVING_ENV")
"$PYTHON_BIN" "$OPS" guard $SERVING_ARG --target-env "$TARGET_ENV" --backup-dir "$BACKUP_DIR" --repo-root "$REPO_ROOT"
if (( $? != 0 )); then err "Đích bị từ chối, không đổi gì."; exit 4; fi

pg_run() (
  [[ -n $CFG_DB_HOST ]] && export PGHOST=$CFG_DB_HOST
  [[ -n $CFG_DB_USER ]] && export PGUSER=$CFG_DB_USER
  [[ -n $CFG_DB_PASSWORD ]] && export PGPASSWORD=$CFG_DB_PASSWORD
  [[ -n $CFG_DB_SSLMODE ]] && export PGSSLMODE=$CFG_DB_SSLMODE
  export PGPORT=$CFG_DB_PORT
  local db=$1; shift
  export PGDATABASE=$db
  "$@"
)

DB_EXISTS=0
DB_HAS_TABLES=0
exists=$(pg_run postgres "$PSQL_BIN" -X -At -c "SELECT 1 FROM pg_database WHERE datname = '$CFG_DB_NAME'" 2>&1) \
  || { err "Không kết nối được PostgreSQL: $exists"; exit 1 }
if [[ $exists == 1 ]]; then
  DB_EXISTS=1
  tables=$(pg_run "$CFG_DB_NAME" "$PSQL_BIN" -X -At -c \
    "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog','information_schema')" 2>&1) \
    || { err "Không đọc được database đích: $tables"; exit 1 }
  [[ $tables != 0 ]] && DB_HAS_TABLES=1
fi
DIRS_NONEMPTY=()
for dir in $CFG_UPLOADS_DIR $CFG_TEMP_DIR $CFG_CHROMA_DIR; do
  "$PYTHON_BIN" "$OPS" is-empty-dir "$dir" || DIRS_NONEMPTY+=($dir)
done
if (( ! FORCE )); then
  if (( DB_HAS_TABLES )); then err "Database đích $CFG_DB_NAME đã có bảng. Dùng database mới hoặc --force-empty-target."; exit 4; fi
  if (( ${#DIRS_NONEMPTY} > 0 )); then err "Thư mục đích không rỗng: ${DIRS_NONEMPTY[*]}. Dùng thư mục mới hoặc --force-empty-target."; exit 4; fi
fi

# --- 3. Kế hoạch ---------------------------------------------------------------------------------
log "Sao lưu : $BACKUP_DIR"
log "Đích DB : $CFG_DB_MASKED (đã có: $DB_EXISTS, có bảng: $DB_HAS_TABLES)"
log "Đích dir: uploads=$CFG_UPLOADS_DIR temp=$CFG_TEMP_DIR chroma=$CFG_CHROMA_DIR"
log "Cổng thử: $PORT; mô hình giả: $FAKE_MODELS"
if (( DRY_RUN )); then
  (( FORCE && (DB_HAS_TABLES || ${#DIRS_NONEMPTY} > 0) )) && log "Sẽ XÓA dữ liệu đích hiện có (--force-empty-target)."
  [[ $CONFIRM == $CFG_DB_NAME ]] || log "Lưu ý: chạy thật cần --confirm-target $CFG_DB_NAME (đang là '${CONFIRM}')."
  log "DRY-RUN: tạo DB -> pg_restore -> chép dữ liệu -> migrate -> verify offline -> chạy backend -> verify online. Không đổi gì."
  exit 0
fi
if [[ $CONFIRM != $CFG_DB_NAME ]]; then
  err "Cần --confirm-target $CFG_DB_NAME để xác nhận đích."; exit 4
fi

cleanup_app() {
  if [[ -n $APP_PID ]] && (( ! KEEP_RUNNING )) && kill -0 "$APP_PID" 2>/dev/null; then
    kill -TERM "$APP_PID" 2>/dev/null
    local n=0
    while kill -0 "$APP_PID" 2>/dev/null && (( n < 40 )); do sleep 1; (( n++ )); done
    kill -0 "$APP_PID" 2>/dev/null && kill -KILL "$APP_PID" 2>/dev/null
  fi
}
trap cleanup_app EXIT

# --- 4. Phục hồi ------------------------------------------------------------------------------
T0=$SECONDS
if (( FORCE )); then
  if (( DB_EXISTS )); then
    log "Xóa database đích $CFG_DB_NAME (--force-empty-target)."
    pg_run postgres "$PSQL_BIN" -q -X -c "DROP DATABASE \"$CFG_DB_NAME\" WITH (FORCE)" >/dev/null 2>&1 \
      || { err "Không xóa được database đích."; exit 1 }
    DB_EXISTS=0
  fi
  for dir in $CFG_UPLOADS_DIR $CFG_TEMP_DIR $CFG_CHROMA_DIR; do
    "$PYTHON_BIN" "$OPS" wipe-dir "$dir" || { err "Không xóa được nội dung $dir"; exit 4 }
  done
fi
if (( ! DB_EXISTS )); then
  log "Tạo database $CFG_DB_NAME."
  pg_run postgres "$PSQL_BIN" -q -X -v ON_ERROR_STOP=1 -c "CREATE DATABASE \"$CFG_DB_NAME\"" 2>&1 | mask
  (( ${pipestatus[1]} == 0 )) || { err "Không tạo được database đích."; exit 1 }
fi
log "pg_restore db.dump ..."
pg_run "$CFG_DB_NAME" "$PG_RESTORE_BIN" --no-owner --no-acl --exit-on-error -d "$CFG_DB_NAME" "$BACKUP_DIR/db.dump" 2>&1 | mask
(( ${pipestatus[1]} == 0 )) || { err "pg_restore thất bại."; exit 1 }
T_DB=$(( SECONDS - T0 ))

for pair in uploads:$CFG_UPLOADS_DIR temp:$CFG_TEMP_DIR chroma:$CFG_CHROMA_DIR; do
  part=${pair%%:*}; dest=${pair#*:}
  mkdir -p "$dest" || { err "Không tạo được $dest"; exit 1 }
  cp -Rp "$BACKUP_DIR/$part/." "$dest/" || { err "Chép $part thất bại."; exit 1 }
  log "Đã chép $part -> $dest"
done
T_FILES=$(( SECONDS - T0 ))

log "Áp dụng migration còn thiếu (nếu bản sao lưu cũ hơn mã nguồn) ..."
"$PYTHON_BIN" "$OPS" exec --env-file "$TARGET_ENV" -- "$PYTHON_BIN" -m app.core.migrate 2>&1 | mask
(( ${pipestatus[1]} == 0 )) || { err "Migration thất bại."; exit 1 }
log "Dữ liệu đã nằm đúng chỗ sau $(( SECONDS - T0 ))s (DB ${T_DB}s, tệp +$(( T_FILES - T_DB ))s)."

if (( NO_VERIFY )); then
  log "Bỏ qua kiểm tra (--no-verify). Phục hồi xong, CHƯA được kiểm."
  exit 0
fi

# --- 5. Kiểm tra -------------------------------------------------------------------------------
LOG_DIR=$(mktemp -d "${TMPDIR:-/tmp}/rag-restore-log.XXXXXX")
VERIFY=("$PYTHON_BIN" "$OPS" exec --env-file "$TARGET_ENV" -- "$PYTHON_BIN" "$REPO_ROOT/scripts/verify_restore.py"
        --backup "$BACKUP_DIR" --base-url "http://127.0.0.1:$PORT")
FAILED=0
"${VERIFY[@]}" --phase offline 2>&1 | mask
(( ${pipestatus[1]} == 0 )) || FAILED=1

SERVE=("$PYTHON_BIN" "$OPS" exec --env-file "$TARGET_ENV" -- "$PYTHON_BIN" "$REPO_ROOT/scripts/lib/serve_app.py" --port "$PORT")
(( FAKE_MODELS )) && SERVE+=(--fake-models)
log "Khởi động backend thử ở cổng $PORT (log: $LOG_DIR/app.log) ..."
"${SERVE[@]}" >"$LOG_DIR/app.log" 2>&1 &
APP_PID=$!
ONLINE=("${VERIFY[@]}" --phase online --app-log "$LOG_DIR/app.log")
(( SKIP_CHAT )) && ONLINE+=(--skip-chat)
"${ONLINE[@]}" 2>&1 | mask
(( ${pipestatus[1]} == 0 )) || FAILED=1

if (( KEEP_RUNNING )); then log "Backend thử vẫn chạy: PID $APP_PID, cổng $PORT (--keep-running)."; fi
if (( FAILED )); then
  err "verify_restore có mục FAIL. Xem log $LOG_DIR/app.log (giữ lại để điều tra)."
  exit 6
fi
cleanup_app
APP_PID=""
rm -rf "$LOG_DIR"
log "XONG: phục hồi và kiểm tra đạt sau $(( SECONDS - T0 ))s."
exit 0
