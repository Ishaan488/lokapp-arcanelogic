import { Link, useLocation, useNavigate } from "react-router-dom";
import { LogOut, MapPin, PlusCircle, Settings, ShieldCheck, User as UserIcon } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { isMunicipalRole, ROLE_LABELS } from "../lib/status";
import { NotificationBell } from "./NotificationBell";

export function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const isActive = (path: string) =>
    path === "/"
      ? location.pathname === "/"
      : location.pathname.startsWith(path);

  const linkClass = (path: string) =>
    `rounded-lg px-3 py-1.5 text-sm font-medium transition ${
      isActive(path)
        ? "bg-blue-50 text-blue-700"
        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
    }`;

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <Link to="/" className="flex items-center gap-2 text-slate-900">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white shadow-sm">
            <MapPin className="h-5 w-5" />
          </span>
          <div className="leading-tight">
            <div className="text-base font-bold tracking-tight">LOK App</div>
            <div className="hidden text-[11px] text-slate-500 sm:block">
              Civic Issue Reporting &amp; Resolution
            </div>
          </div>
        </Link>

        <nav className="flex flex-wrap items-center gap-1.5 sm:gap-2">
          <Link to="/" className={linkClass("/")}>
            Public Feed
          </Link>

          {!user && (
            <>
              <Link to="/login" className={linkClass("/login")}>
                Login
              </Link>
              <Link
                to="/register"
                className="rounded-lg bg-blue-600 px-3.5 py-1.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700"
              >
                Register as Citizen
              </Link>
            </>
          )}

          {user?.role === "CITIZEN" && (
            <>
              <Link to="/my/complaints" className={linkClass("/my/complaints")}>
                My Complaints
              </Link>
              <Link
                to="/report"
                className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700"
              >
                <PlusCircle className="h-4 w-4" />
                Report Issue
              </Link>
              <Link to="/profile" className={linkClass("/profile")}>
                <span className="inline-flex items-center gap-1">
                  <UserIcon className="h-4 w-4" />
                  Profile
                </span>
              </Link>
            </>
          )}

          {user && isMunicipalRole(user.role) && (
            <>
              <Link to="/portal" className={linkClass("/portal")}>
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4" />
                  Department Portal
                </span>
              </Link>
              {user.role === "MUNICIPAL_ADMIN" && (
                <Link to="/admin" className={linkClass("/admin")}>
                  <span className="inline-flex items-center gap-1.5">
                    <Settings className="h-4 w-4" />
                    Admin Console
                  </span>
                </Link>
              )}
              <Link to="/profile" className={linkClass("/profile")}>
                Profile
              </Link>
              <span className="hidden items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700 md:inline-flex">
                <span>{ROLE_LABELS[user.role]}</span>
                {user.department && (
                  <span className="rounded bg-white px-1.5 py-0.5 text-[10px] font-semibold text-blue-700">
                    {user.department.code}
                  </span>
                )}
              </span>
            </>
          )}

          {user?.role === "HIGHER_OFFICIAL" && (
            <>
              <Link to="/profile" className={linkClass("/profile")}>
                Profile
              </Link>
              <span className="hidden items-center gap-1.5 rounded-full bg-purple-50 px-3 py-1 text-xs font-medium text-purple-700 md:inline-flex">
                Higher Official · Analytics in v0.4
              </span>
            </>
          )}

          {user && <NotificationBell />}

          {user && (
            <button
              type="button"
              onClick={() => void handleLogout()}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm font-medium text-slate-600 transition hover:bg-slate-100 hover:text-slate-900"
            >
              <LogOut className="h-4 w-4" />
              <span className="hidden sm:inline">Logout</span>
            </button>
          )}
        </nav>
      </div>
    </header>
  );
}
