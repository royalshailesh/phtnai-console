import { useAuth } from "@/hooks/use-auth";
import { Settings as SettingsIcon, User, KeyRound, Bell } from "lucide-react";

export default function SettingsPage() {
  const { user } = useAuth();
  return (
    <div className="space-y-8 text-[#FFFFFF]">
      <div>
        <div className="text-[13px] uppercase tracking-[0.22em] text-[#FFFFFF] font-semibold">Settings</div>
        <h1 className="text-4xl font-bold tracking-tight mt-2 text-[#FFFFFF]">Account & Preferences</h1>
        <p className="text-sm text-[#FFFFFF] mt-2 max-w-2xl leading-relaxed">
          Workspace-wide settings live here. Today only your account profile is editable; integrations and
          notification routing are coming soon.
        </p>
      </div>

      <section className="rounded-md border border-[#222222] bg-[#141414] p-5">
        <div className="flex items-center gap-2 mb-4">
          <User className="h-4 w-4 text-[#FFFFFF]" />
          <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF]">Profile</div>
        </div>
        <dl className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
          <div>
            <dt className="text-[12px] uppercase tracking-[0.22em] text-[#FFFFFF]">Email</dt>
            <dd className="font-mono text-[#FFFFFF] mt-1 break-all">{user?.email ?? "—"}</dd>
          </div>
          <div>
            <dt className="text-[12px] uppercase tracking-[0.22em] text-[#FFFFFF]">Role</dt>
            <dd className="font-mono text-[#FFFFFF] mt-1 uppercase">{user?.role ?? "—"}</dd>
          </div>
          <div>
            <dt className="text-[12px] uppercase tracking-[0.22em] text-[#FFFFFF]">User ID</dt>
            <dd className="font-mono text-[#FFFFFF] mt-1">#{user?.id ?? "—"}</dd>
          </div>
        </dl>
      </section>

      <section className="rounded-md border border-dashed border-[#222222] bg-[#141414] p-5">
        <div className="flex items-center gap-2 mb-2">
          <KeyRound className="h-4 w-4 text-[#FFFFFF]" />
          <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF]">API tokens</div>
        </div>
        <p className="text-sm text-[#FFFFFF]">Personal access tokens for the BFF are coming soon.</p>
      </section>

      <section className="rounded-md border border-dashed border-[#222222] bg-[#141414] p-5">
        <div className="flex items-center gap-2 mb-2">
          <Bell className="h-4 w-4 text-[#FFFFFF]" />
          <div className="text-[12px] uppercase tracking-[0.22em] font-semibold text-[#FFFFFF]">Notifications</div>
        </div>
        <p className="text-sm text-[#FFFFFF]">
          Run-completion and failure alerts (email / Slack) are coming soon.
        </p>
      </section>

      <div className="flex items-center gap-2 text-[13px] text-[#FFFFFF] pt-2">
        <SettingsIcon className="h-3 w-3" />
        <span className="font-mono">PHTN.AI Console · settings · v1</span>
      </div>
    </div>
  );
}
