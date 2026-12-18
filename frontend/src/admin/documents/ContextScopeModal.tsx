import { useState, type FormEvent } from "react";
import { FIELD_INPUT, MODAL_PRIMARY_BUTTON, MODAL_SECONDARY_BUTTON, Modal } from "../users/Modal";
import { createGroup, deleteGroup, updateGroup, type DocumentGroup } from "./api";
import { messageForDocumentError } from "./messages";

interface ContextScopeModalProps {
  groups: DocumentGroup[];
  onClose: () => void;
  // Gọi sau mỗi thay đổi đã lưu để trang tải lại danh sách và thống kê.
  onChanged: () => void;
  onGroupsChange: (groups: DocumentGroup[]) => void;
  onSessionError: (error: unknown) => boolean;
}

const ICON_BUTTON =
  "p-gutter-xs rounded-full text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-primary transition-colors duration-state-change disabled:opacity-60";

// Modal "Phạm vi tài liệu AI Context" theo design/admin_management_rag.html:
// bật tắt context theo nhóm, thêm, đổi tên và xóa nhóm rỗng (G8).
export function ContextScopeModal({ groups, onClose, onChanged, onGroupsChange, onSessionError }: ContextScopeModalProps) {
  const [newName, setNewName] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<void>): Promise<boolean> {
    if (busy) {
      return false;
    }
    setError(null);
    setBusy(true);
    try {
      await action();
      onChanged();
      return true;
    } catch (caught) {
      if (!onSessionError(caught)) {
        setError(messageForDocumentError(caught));
      }
      return false;
    } finally {
      setBusy(false);
    }
  }

  function replace(next: DocumentGroup) {
    onGroupsChange(groups.map((group) => (group.group_id === next.group_id ? next : group)));
  }

  async function handleToggle(group: DocumentGroup, enabled: boolean) {
    await run(async () => {
      replace(await updateGroup(group.group_id, { context_enabled: enabled }));
    });
  }

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = newName.trim();
    if (name === "") {
      return;
    }
    const ok = await run(async () => {
      const created = await createGroup(name, true);
      onGroupsChange([...groups, created]);
    });
    if (ok) {
      setNewName("");
    }
  }

  async function handleRename(group: DocumentGroup) {
    const name = editName.trim();
    if (name === "" || name === group.name) {
      setEditingId(null);
      return;
    }
    const ok = await run(async () => {
      replace(await updateGroup(group.group_id, { name }));
    });
    if (ok) {
      setEditingId(null);
    }
  }

  async function handleDelete(group: DocumentGroup) {
    await run(async () => {
      await deleteGroup(group.group_id);
      onGroupsChange(groups.filter((item) => item.group_id !== group.group_id));
    });
  }

  return (
    <Modal
      wide
      title="Phạm vi tài liệu AI Context"
      description="Chỉ tài liệu bật AI Context trong nhóm đang bật mới được dùng làm ngữ cảnh trả lời."
      onClose={onClose}
      footer={
        <button type="button" onClick={onClose} className={MODAL_SECONDARY_BUTTON}>
          Xong
        </button>
      }
    >
      {error !== null && (
        <p role="alert" className="px-gutter-md py-gutter-sm rounded-DEFAULT bg-light-error-container text-light-on-error-container font-body text-body-md">
          {error}
        </p>
      )}

      <ul aria-label="Nhóm tài liệu" className="flex flex-col divide-y divide-light-outline-variant border border-light-outline-variant rounded-md">
        {groups.map((group) => (
          <li key={group.group_id} className="flex items-center gap-gutter-sm p-gutter-md">
            <input
              type="checkbox"
              aria-label={"Bật AI Context cho nhóm " + group.name}
              checked={group.context_enabled}
              disabled={busy}
              onChange={(event) => void handleToggle(group, event.target.checked)}
              className="rounded-DEFAULT border-light-outline-variant text-light-primary focus:ring-light-primary"
            />
            {editingId === group.group_id ? (
              <form
                className="flex flex-1 items-center gap-gutter-xs"
                onSubmit={(event) => {
                  event.preventDefault();
                  void handleRename(group);
                }}
              >
                <input
                  type="text"
                  aria-label="Tên nhóm mới"
                  autoFocus
                  value={editName}
                  onChange={(event) => setEditName(event.target.value)}
                  className={FIELD_INPUT}
                />
                <button type="submit" disabled={busy} className={MODAL_PRIMARY_BUTTON}>
                  Lưu tên
                </button>
              </form>
            ) : (
              <div className="flex flex-1 flex-col">
                <span className="font-label text-label-lg text-light-on-surface">{group.name}</span>
                <span className="font-body text-body-sm text-light-on-surface-variant">
                  {group.document_count + " tài liệu · " + group.context_document_count + " đang dùng làm context"}
                </span>
              </div>
            )}
            <button
              type="button"
              aria-label={"Đổi tên nhóm " + group.name}
              disabled={busy}
              onClick={() => {
                setEditingId(group.group_id);
                setEditName(group.name);
              }}
              className={ICON_BUTTON}
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                edit
              </span>
            </button>
            <button
              type="button"
              aria-label={"Xóa nhóm " + group.name}
              disabled={busy}
              onClick={() => void handleDelete(group)}
              className={ICON_BUTTON}
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                delete
              </span>
            </button>
          </li>
        ))}
        {groups.length === 0 && (
          <li className="p-gutter-md font-body text-body-md text-light-on-surface-variant">Chưa có nhóm tài liệu nào.</li>
        )}
      </ul>

      <form className="flex items-center gap-gutter-sm" onSubmit={(event) => void handleCreate(event)}>
        <input
          type="text"
          aria-label="Tên nhóm mới cần thêm"
          placeholder="Tên nhóm mới"
          value={newName}
          onChange={(event) => setNewName(event.target.value)}
          className={FIELD_INPUT}
        />
        <button type="submit" disabled={busy} className={MODAL_PRIMARY_BUTTON}>
          Thêm nhóm
        </button>
      </form>
    </Modal>
  );
}
