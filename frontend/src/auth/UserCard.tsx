import { initialsOf, roleLabel, type AuthSession } from "./session";

// Thẻ người dùng dưới thanh bên của design/admin_management_user_set_role.html
// và design/client.html.
export function UserCard({ session }: { session: AuthSession }) {
  const subtitle = session.cohort !== null ? roleLabel(session.role) + " · " + session.cohort : roleLabel(session.role);
  return (
    <div className="flex items-center gap-gutter-sm px-gutter-xs">
      <div className="w-8 h-8 rounded-full bg-light-primary-container text-light-on-primary-container flex items-center justify-center font-label text-label-md shrink-0">
        {initialsOf(session.user.full_name)}
      </div>
      <div className="min-w-0 flex-1">
        <p className="font-label text-label-md text-light-on-surface truncate">{session.user.full_name}</p>
        <p className="font-body text-body-sm text-light-on-surface-variant truncate">{subtitle}</p>
      </div>
    </div>
  );
}
