interface SearchFieldProps {
  value: string;
  onChange: (value: string) => void;
}

// Ô tìm tài khoản theo design/admin_management_user_set_role.html.
export function SearchField({ value, onChange }: SearchFieldProps) {
  return (
    <label className="relative flex items-center">
      <span className="sr-only">Tìm tài khoản theo tên hoặc email</span>
      <span
        className="material-symbols-outlined text-light-on-surface-variant text-[18px] absolute left-gutter-md pointer-events-none"
        aria-hidden="true"
      >
        search
      </span>
      <input
        type="search"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder="Tìm tên hoặc email..."
        className="rounded-full bg-light-surface-container-lowest border border-light-outline-variant pl-10 pr-gutter-md py-gutter-xs font-body text-body-md text-light-on-surface placeholder:text-light-on-surface-variant focus:border-light-primary focus:ring-1 focus:ring-light-primary"
      />
    </label>
  );
}
