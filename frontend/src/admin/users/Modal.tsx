import type { ReactNode } from "react";
import { useEffect, useRef } from "react";

interface ModalProps {
  title: string;
  description?: string;
  labelledBy?: string;
  onClose: () => void;
  children: ReactNode;
  footer: ReactNode;
  wide?: boolean;
}

// Khung modal theo design/admin_management_user_set_role.html. Đóng bằng nút,
// phím Escape hoặc bấm nền tối; nội dung đặt trong dialog có nhãn tiêu đề.
export function Modal({ title, description, labelledBy, onClose, children, footer, wide }: ModalProps) {
  const titleId = labelledBy ?? "modal-title-" + slugify(title);
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
      }
    }
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 bg-light-on-surface/40 flex items-center justify-center p-gutter-md"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className={
          "w-full bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-gutter-xl flex flex-col gap-gutter-md max-h-[90vh] overflow-y-auto " +
          (wide ? "max-w-xl" : "max-w-md")
        }
      >
        <header className="flex items-start justify-between gap-gutter-sm border-b border-light-outline-variant pb-gutter-md">
          <div>
            <h2 id={titleId} className="font-headline text-headline-md text-light-on-surface">
              {title}
            </h2>
            {description !== undefined && (
              <p className="font-body text-body-sm text-light-on-surface-variant mt-gutter-xs">{description}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng"
            className="p-gutter-xs rounded-full text-light-on-surface-variant hover:bg-light-surface-container transition-colors duration-state-change"
          >
            <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
              close
            </span>
          </button>
        </header>

        {children}

        <footer className="flex flex-wrap items-center justify-end gap-gutter-sm pt-gutter-md border-t border-light-outline-variant">
          {footer}
        </footer>
      </div>
    </div>
  );
}

export const MODAL_SECONDARY_BUTTON =
  "px-gutter-lg py-gutter-sm rounded-full bg-light-surface-container-lowest border border-light-outline-variant text-light-on-surface font-label text-label-lg hover:bg-light-surface-container transition-colors duration-state-change";

export const MODAL_PRIMARY_BUTTON =
  "px-gutter-lg py-gutter-sm rounded-full bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container transition-colors duration-state-change disabled:opacity-60";

export const MODAL_DANGER_BUTTON =
  "px-gutter-lg py-gutter-sm rounded-full bg-light-error text-light-on-error font-label text-label-lg hover:opacity-90 transition-colors duration-state-change disabled:opacity-60";

export const FIELD_LABEL = "font-label text-label-md text-light-on-surface";

export const FIELD_INPUT =
  "w-full rounded-DEFAULT bg-light-surface-container-lowest border border-light-outline-variant px-gutter-md py-gutter-xs font-body text-body-md text-light-on-surface placeholder:text-light-on-surface-variant focus:border-light-primary focus:ring-1 focus:ring-light-primary";

function slugify(value: string): string {
  return value
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}
