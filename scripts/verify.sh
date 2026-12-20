#!/usr/bin/env zsh
# Đích kiểm tra dùng chung của rag_chat.
#
# Cách chạy: zsh scripts/verify.sh <foundation|auth|documents|chat|delivery|all>
#   0  mọi bước đạt
#   1  có bước thất bại (script vẫn chạy hết các bước để báo đủ lỗi)
#   2  sai cú pháp hoặc đích chưa đăng ký bước nào
#
# Chuẩn bị môi trường theo README.md trước khi chạy. Test backend cần PostgreSQL
# đọc TEST_DATABASE_URL và tự bỏ qua khi biến này trống hoặc DB không kết nối được.
#
# Đăng ký đích cho phase sau: viết hàm step_<tên_bước> trả mã khác 0 khi lỗi,
# rồi thêm tên hàm vào mảng TARGET_<đích> tương ứng ở cuối tệp. Ví dụ P1:
#   step_auth_backend_tests() ( cd "$BACKEND_DIR" && "$BACKEND_PYTHON" -m pytest -q tests/auth )
#   TARGET_auth=(step_auth_backend_tests)
# Đích all chạy foundation rồi lần lượt auth, documents, chat, delivery và bỏ qua bước trùng.

emulate -L zsh
setopt no_unset pipe_fail

REPO_ROOT=${0:A:h:h}
BACKEND_DIR=$REPO_ROOT/backend
FRONTEND_DIR=$REPO_ROOT/frontend
BACKEND_PYTHON=$BACKEND_DIR/.venv/bin/python

require_backend_env() {
  if [[ ! -x $BACKEND_PYTHON ]]; then
    print -u2 -- "Thiếu $BACKEND_PYTHON. Tạo venv và cài requirements-dev.txt theo README.md."
    return 1
  fi
}

require_frontend_env() {
  if [[ ! -d $FRONTEND_DIR/node_modules ]]; then
    print -u2 -- "Thiếu frontend/node_modules. Chạy npm ci trong frontend/ theo README.md."
    return 1
  fi
}

step_contracts() { python3 "$REPO_ROOT/scripts/check_contracts.py" }

step_backend_lint() (
  require_backend_env && cd "$BACKEND_DIR" &&
    "$BACKEND_PYTHON" -m ruff check . && "$BACKEND_PYTHON" -m ruff format --check .
)

step_backend_types() ( require_backend_env && cd "$BACKEND_DIR" && "$BACKEND_PYTHON" -m mypy app )

step_backend_tests() ( require_backend_env && cd "$BACKEND_DIR" && "$BACKEND_PYTHON" -m pytest -q -rs )

step_frontend_lint() ( require_frontend_env && cd "$FRONTEND_DIR" && npm run lint )

step_frontend_typecheck() ( require_frontend_env && cd "$FRONTEND_DIR" && npm run typecheck )

step_frontend_test() ( require_frontend_env && cd "$FRONTEND_DIR" && npm test )

step_frontend_build() ( require_frontend_env && cd "$FRONTEND_DIR" && npm run build )

# Phase 04: dữ liệu đánh giá, bộ chấm (mock), e2e qua API, sao lưu và phục hồi.
step_eval_dataset() ( require_backend_env && cd "$REPO_ROOT" && "$BACKEND_PYTHON" evaluation/dataset_tools/check.py )

step_eval_tests() ( require_backend_env && cd "$REPO_ROOT" && "$BACKEND_PYTHON" -m pytest -q -rs evaluation/tests )

step_eval_smoke() (
  require_backend_env && cd "$REPO_ROOT" &&
    "$BACKEND_PYTHON" -m evaluation.run --split dev --label verify --mock \
      --data-dir evaluation/tests/fixtures --latency-runs 4 >/dev/null
)

step_e2e_tests() ( require_backend_env && cd "$REPO_ROOT" && "$BACKEND_PYTHON" -m pytest -q -rs tests/e2e )

step_ops_tests() ( require_backend_env && cd "$REPO_ROOT" && "$BACKEND_PYTHON" -m pytest -q -rs scripts/tests )

step_whitespace() {
  git -C "$REPO_ROOT" diff --check HEAD || return 1
  if git -C "$REPO_ROOT" rev-parse --verify --quiet origin/main >/dev/null; then
    git -C "$REPO_ROOT" diff --check origin/main...HEAD
  fi
}

TARGET_foundation=(
  step_contracts
  step_backend_lint
  step_backend_types
  step_backend_tests
  step_frontend_lint
  step_frontend_typecheck
  step_frontend_test
  step_frontend_build
  step_whitespace
)
# Các bài kiểm tra Phase 01 nằm trong bộ kiểm tra chung của ứng dụng.
TARGET_auth=("${TARGET_foundation[@]}")
TARGET_documents=("${TARGET_foundation[@]}")
TARGET_chat=("${TARGET_foundation[@]}")
TARGET_delivery=(
  step_eval_dataset
  step_eval_tests
  step_eval_smoke
  step_e2e_tests
  step_ops_tests
  step_whitespace
)

PHASE_TARGETS=(foundation auth documents chat delivery)

steps_of() {
  local array_name="TARGET_$1"
  print -l -- "${(@P)array_name}"
}

main() {
  if (( $# != 1 )); then
    print -u2 -- "Cách dùng: zsh scripts/verify.sh <${(j:|:)PHASE_TARGETS}|all>"
    return 2
  fi
  local target=$1
  local -a targets steps
  if [[ $target == all ]]; then
    targets=($PHASE_TARGETS)
  elif (( ${PHASE_TARGETS[(Ie)$target]} )); then
    targets=($target)
  else
    print -u2 -- "Đích không hợp lệ: $target"
    return 2
  fi

  local name
  for name in $targets; do
    local -a target_steps=(${(f)"$(steps_of $name)"})
    if (( ${#target_steps} == 0 )); then
      if [[ $target != all ]]; then
        print -u2 -- "Đích $name chưa đăng ký bước kiểm tra nào."
        return 2
      fi
      print -- "BỎ QUA đích $name: chưa đăng ký bước kiểm tra."
      continue
    fi
    steps+=($target_steps)
  done

  local -a passed failed
  local step
  for step in ${(u)steps}; do
    print -- "\n==> $step"
    if $step; then
      passed+=($step)
    else
      failed+=($step)
      print -u2 -- "THẤT BẠI: $step"
    fi
  done

  print -- "\nKết quả $target: ${#passed} đạt, ${#failed} thất bại."
  if (( ${#failed} )); then
    print -u2 -- "Bước thất bại: ${(j:, :)failed}"
    return 1
  fi
}

main "$@"
