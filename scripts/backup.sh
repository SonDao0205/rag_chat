#!/usr/bin/env zsh
# Sao lưu dữ liệu RAG PTIT: PostgreSQL + uploads/ + temp/ + ChromaDB, kèm MANIFEST.json.
#
# Cách chạy:
#   zsh scripts/backup.sh --target-dir DIR [--env-file FILE] \
#       (--stop-cmd CMD | --pid-file FILE | --assume-stopped) [--start-cmd CMD] [--dry-run]
#
# Ứng dụng KHÔNG có chế độ bảo trì và ChromaDB nhúng trong tiến trình backend, nên "tạm dừng ghi"
# nghĩa là dừng backend bằng SIGTERM: luồng nạp tài liệu hoàn tất hoặc trả lại hàng chờ tác vụ
# đang chạy (tối đa 30 giây), lần khởi động sau tự requeue tác vụ dở. Sau đó mới chép dữ liệu.
# Dịch vụ chỉ được khởi động lại khi đã tắt thật; lỗi giữa chừng vẫn khởi động lại (dữ liệu sống
# không bị chạm) nhưng thư mục sao lưu dở bị đổi tên thành *.failed và mã thoát khác 0.
#
# Mã thoát:
#   0  sao lưu xong, kiểm tra đạt, dịch vụ đã khởi động lại (nếu có --start-cmd)
#   1  sao lưu lỗi (dịch vụ đã được thử khởi động lại)
#   2  sai cú pháp hoặc thiếu công cụ
#   3  sao lưu xong nhưng kiểm tra manifest/dump thất bại (bản này KHÔNG dùng được)
#   5  không khởi động lại được dịch vụ sau sao lưu
#
# Biến môi trường thay công cụ (dùng cho kiểm thử): PG_DUMP_BIN, PG_RESTORE_BIN, PSQL_BIN, PYTHON_BIN.
# DSN luôn được che mật khẩu khi in; mật khẩu chỉ truyền qua biến môi trường PGPASSWORD của lệnh con.

emulate -L zsh
setopt no_unset pipe_fail

REPO_ROOT=${0:A:h:h}
OPS=$REPO_ROOT/scripts/lib/rag_ops.py
PYTHON_BIN=${PYTHON_BIN:-}
if [[ -z $PYTHON_BIN ]]; then
  if [[ -x $REPO_ROOT/backend/.venv/bin/python ]]; then PYTHON_BIN=$REPO_ROOT/backend/.venv/bin/python
  else PYTHON_BIN=python3; fi
fi
PG_DUMP_BIN=${PG_DUMP_BIN:-pg_dump}
PG_RESTORE_BIN=${PG_RESTORE_BIN:-pg_restore}
PSQL_BIN=${PSQL_BIN:-psql}

TARGET_DIR=""
ENV_FILE=$REPO_ROOT/backend/.env
STOP_CMD=""
START_CMD=""
PID_FILE=""
ASSUME_STOPPED=0
DRY_RUN=0
STOP_TIMEOUT=${STOP_TIMEOUT:-60}
STOPPED=0
STOP_STARTED_AT=0
STOPPED_SECONDS=0
WORK_DIR=""
FINAL_DIR=""

SCRIPT_PATH=${0:A}
usage() {
  sed -n '2,/^$/p' "$SCRIPT_PATH" | sed 's/^# \{0,1\}//'
}

mask() { sed -E 's#(://[^:/@ ]+):[^@ ]*@#\1:***@#g'; }
log() { print -r -- "[backup] $*" | mask; }
err() { print -u2 -r -- "[backup] LỖI: $*" | mask; }

# Chạy lệnh PostgreSQL với kết nối lấy từ DSN; mật khẩu chỉ nằm trong môi trường của lệnh con.
pg_run() (
  [[ -n $CFG_DB_HOST ]] && export PGHOST=$CFG_DB_HOST
  [[ -n $CFG_DB_USER ]] && export PGUSER=$CFG_DB_USER
  [[ -n $CFG_DB_PASSWORD ]] && export PGPASSWORD=$CFG_DB_PASSWORD
  [[ -n $CFG_DB_SSLMODE ]] && export PGSSLMODE=$CFG_DB_SSLMODE
  export PGPORT=$CFG_DB_PORT PGDATABASE=$CFG_DB_NAME
  "$@"
)

while (( $# > 0 )); do
  case $1 in
    --target-dir) TARGET_DIR=${2:-}; shift 2 ;;
    --env-file) ENV_FILE=${2:-}; shift 2 ;;
    --stop-cmd) STOP_CMD=${2:-}; shift 2 ;;
    --start-cmd) START_CMD=${2:-}; shift 2 ;;
    --pid-file) PID_FILE=${2:-}; shift 2 ;;
    --assume-stopped) ASSUME_STOPPED=1; shift ;;
    --stop-timeout) STOP_TIMEOUT=${2:-}; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) err "Tham số không hợp lệ: $1 (xem --help)"; exit 2 ;;
  esac
done

if [[ -z $TARGET_DIR ]]; then err "Thiếu --target-dir."; exit 2; fi
if [[ -z $STOP_CMD && -z $PID_FILE && $ASSUME_STOPPED -eq 0 ]]; then
  err "Cần --stop-cmd, --pid-file hoặc --assume-stopped để biết cách tạm dừng ghi."
  exit 2
fi
if [[ -n $STOP_CMD && -n $PID_FILE ]]; then err "Chỉ dùng một trong --stop-cmd và --pid-file."; exit 2; fi
if [[ $STOP_TIMEOUT != <-> ]]; then err "--stop-timeout phải là số giây."; exit 2; fi
for bin in $PG_DUMP_BIN $PG_RESTORE_BIN $PSQL_BIN $PYTHON_BIN; do
  if ! whence -p -- $bin >/dev/null 2>&1 && [[ ! -x $bin ]]; then err "Thiếu công cụ: $bin"; exit 2; fi
done

if [[ -f $ENV_FILE ]]; then
  CONFIG=$("$PYTHON_BIN" "$OPS" shell-env --env-file "$ENV_FILE" 2>&1) || { err "$CONFIG"; exit 2; }
elif [[ -n ${DATABASE_URL:-} ]]; then
  CONFIG=$("$PYTHON_BIN" "$OPS" shell-env 2>&1) || { err "$CONFIG"; exit 2; }
else
  err "Không thấy $ENV_FILE và không có DATABASE_URL trong môi trường."; exit 2
fi
eval "$CONFIG"

TS=$(date -u +%Y%m%dT%H%M%SZ)
NAME=rag-backup-$TS
FINAL_DIR=${TARGET_DIR:A}/$NAME
WORK_DIR=$FINAL_DIR.partial

if (( DRY_RUN )); then
  log "DRY-RUN: không dừng dịch vụ, không ghi gì."
  log "Database  : $CFG_DB_MASKED"
  log "Uploads   : $CFG_UPLOADS_DIR"
  log "Temp      : $CFG_TEMP_DIR"
  log "ChromaDB  : $CFG_CHROMA_DIR"
  if [[ -n $PID_FILE ]]; then log "Bước 1: SIGTERM tiến trình trong $PID_FILE, chờ tối đa ${STOP_TIMEOUT}s"
  elif [[ -n $STOP_CMD ]]; then log "Bước 1: chạy lệnh dừng (--stop-cmd)"
  else log "Bước 1: bỏ qua dừng, coi như dịch vụ đã dừng (--assume-stopped)"; fi
  log "Bước 2: pg_dump -Fc -> $FINAL_DIR/db.dump"
  log "Bước 3: chép uploads, temp, chroma vào $FINAL_DIR"
  log "Bước 4: ghi MANIFEST.json (sha256 từng tệp, schema, số bản ghi, embedder Chroma)"
  log "Bước 5: pg_restore -l và kiểm sha256 theo manifest"
  if [[ -n $START_CMD ]]; then log "Bước 6: chạy lệnh khởi động (--start-cmd)"
  else log "Bước 6: không có --start-cmd, người vận hành tự khởi động lại backend"; fi
  exit 0
fi

stop_service() {
  if (( ASSUME_STOPPED )); then log "Coi như dịch vụ đã dừng (--assume-stopped)."; return 0; fi
  STOP_STARTED_AT=$SECONDS
  if [[ -n $STOP_CMD ]]; then
    log "Dừng dịch vụ bằng --stop-cmd."
    STOPPED=1  # lệnh dừng lỗi giữa chừng vẫn phải thử khởi động lại
    if ! eval "$STOP_CMD" 2>&1 | mask; then err "Lệnh dừng thất bại."; return 1; fi
    STOPPED=1
    return 0
  fi
  local pid
  [[ -r $PID_FILE ]] || { err "Không đọc được $PID_FILE."; return 1 }
  pid=$(<"$PID_FILE")
  pid=${pid//[[:space:]]/}
  if [[ $pid != <-> ]]; then err "$PID_FILE không chứa PID hợp lệ."; return 1; fi
  if ! kill -0 "$pid" 2>/dev/null; then
    log "Tiến trình $pid không còn chạy, coi như đã dừng."
    STOPPED=1
    return 0
  fi
  log "Gửi SIGTERM tới $pid, chờ nạp tài liệu dở kết thúc (tối đa ${STOP_TIMEOUT}s)."
  kill -TERM "$pid" 2>/dev/null
  local waited=0
  while kill -0 "$pid" 2>/dev/null; do
    if (( waited >= STOP_TIMEOUT )); then
      err "Tiến trình $pid chưa thoát sau ${STOP_TIMEOUT}s. Không chép dữ liệu và không khởi động lại."
      return 1
    fi
    sleep 1
    (( waited++ ))
  done
  STOPPED=1
  log "Tiến trình $pid đã thoát sau ${waited}s."
}

start_service() {
  (( STOPPED )) || return 0
  if [[ -z $START_CMD ]]; then
    log "Dịch vụ đã dừng ${STOPPED_SECONDS}s. Không có --start-cmd: hãy tự khởi động lại backend."
    return 0
  fi
  log "Khởi động lại dịch vụ bằng --start-cmd (đã dừng ${STOPPED_SECONDS}s)."
  if ! eval "$START_CMD" 2>&1 | mask; then err "Khởi động lại dịch vụ thất bại."; return 1; fi
  STOPPED=0
}

copy_dir() {
  local src=$1 name=$2
  mkdir -p "$WORK_DIR/$name"
  if [[ -d $src ]]; then
    cp -Rp "$src/." "$WORK_DIR/$name/" || return 1
    log "Đã chép $name <- $src"
  else
    log "CẢNH BÁO: $src chưa tồn tại, ghi thư mục $name rỗng."
  fi
}

do_backup() {
  mkdir -p "$WORK_DIR" || { err "Không tạo được $WORK_DIR"; return 1 }
  stop_service || return 1

  log "pg_dump -Fc database $CFG_DB_NAME ..."
  pg_run "$PG_DUMP_BIN" -Fc --no-owner --no-acl -f "$WORK_DIR/db.dump" 2>&1 | mask
  if (( ${pipestatus[1]} != 0 )) || [[ ! -s $WORK_DIR/db.dump ]]; then err "pg_dump thất bại."; return 1; fi

  local stats_sql="SELECT
    (SELECT COALESCE(MAX(version), 0) FROM schema_migrations) || '|' ||
    (SELECT COUNT(*) FROM documents) || '|' ||
    (SELECT COUNT(*) FROM document_versions) || '|' ||
    (SELECT COUNT(*) FROM document_versions WHERE publish_status = 'published') || '|' ||
    (SELECT COUNT(*) FROM document_chunks) || '|' ||
    (SELECT COUNT(*) FROM document_chunks c JOIN document_versions v USING (version_id)
       WHERE v.publish_status = 'published') || '|' ||
    (SELECT COUNT(*) FROM accounts)"
  DB_STATS=$(pg_run "$PSQL_BIN" -X -At -v ON_ERROR_STOP=1 -c "$stats_sql" 2>&1) || {
    err "Không đọc được thống kê DB: $DB_STATS"; return 1
  }

  copy_dir "$CFG_UPLOADS_DIR" uploads || { err "Chép uploads thất bại."; return 1 }
  copy_dir "$CFG_TEMP_DIR" temp || { err "Chép temp thất bại."; return 1 }
  copy_dir "$CFG_CHROMA_DIR" chroma || { err "Chép chroma thất bại."; return 1 }
  return 0
}

finish_manifest() {
  "$PYTHON_BIN" "$OPS" manifest-build --backup-dir "$WORK_DIR" --db-name "$CFG_DB_NAME" \
    --db-stats "$DB_STATS" --stopped-seconds "$STOPPED_SECONDS" 2>&1 | mask
  (( ${pipestatus[1]} == 0 )) || return 1
}

verify_backup() {
  "$PG_RESTORE_BIN" -l "$WORK_DIR/db.dump" >/dev/null 2>&1 || { err "pg_restore -l không đọc được db.dump."; return 1 }
  "$PYTHON_BIN" "$OPS" manifest-verify --backup-dir "$WORK_DIR" 2>&1 | mask
  (( ${pipestatus[1]} == 0 )) || return 1
}

DB_STATS=""
log "Database: $CFG_DB_MASKED"
log "Đích sao lưu: $FINAL_DIR"
do_backup
RC=$?
if (( RC != 0 )); then
  if (( STOPPED )); then start_service || err "Khởi động lại dịch vụ thất bại, cần xử lý tay."; fi
  [[ -d $WORK_DIR ]] && mv "$WORK_DIR" "$FINAL_DIR.failed"
  err "Sao lưu thất bại. Dữ liệu dở giữ tại $FINAL_DIR.failed (không dùng để phục hồi)."
  exit 1
fi

# Dữ liệu đã chép xong, dịch vụ vẫn dừng: băm và kiểm bản sao trước, rồi mới khởi động lại.
# Khởi động lại cả khi kiểm tra hỏng (dữ liệu sống không bị chạm); bản hỏng bị đánh dấu .failed.
STOPPED_SECONDS=$(( SECONDS - STOP_STARTED_AT ))
VERIFIED=1
finish_manifest || VERIFIED=0
(( VERIFIED )) && { verify_backup || VERIFIED=0 }
if ! start_service; then
  [[ -d $WORK_DIR ]] && mv "$WORK_DIR" "$FINAL_DIR.failed"
  err "Không khởi động lại được dịch vụ. Bản sao giữ tại $FINAL_DIR.failed."
  exit 5
fi
if (( ! VERIFIED )); then
  mv "$WORK_DIR" "$FINAL_DIR.failed"
  err "Kiểm tra bản sao lưu thất bại: $FINAL_DIR.failed KHÔNG dùng được. Dịch vụ đã khởi động lại."
  exit 3
fi
mv "$WORK_DIR" "$FINAL_DIR" || { err "Không đổi tên $WORK_DIR."; exit 1 }
log "XONG: $FINAL_DIR (dịch vụ dừng ${STOPPED_SECONDS}s)."
print -r -- "$FINAL_DIR"
exit 0
