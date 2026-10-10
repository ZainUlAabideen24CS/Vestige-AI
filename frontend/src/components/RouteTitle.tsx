import { useEffect } from "react";
import { useLocation } from "react-router-dom";

const BASE = "Vestige AI";

// Main pages
const titles: Record<string, string> = {
  "/login": "Login",
  "/forgot-password": "Forgot Password",
  "/reset-password": "Reset Password",
  "/set-new-password": "Set New Password",
  "/dashboard": "Dashboard",
  "/clients": "Clients",
  "/projects": "Projects",
  "/ingest": "Ingest",
  "/search": "Search",
  "/worklogs": "Work Logs",
  "/my-tasks": "My Tasks",
  "/members": "Members",
};

// Detail pages (jab URL me id ho, jese /clients/12)
const detailTitles: Record<string, string> = {
  "/clients": "Client Details",
  "/projects": "Project Details",
};

export default function RouteTitle() {
  const { pathname } = useLocation();

  useEffect(() => {
    const segments = pathname.split("/").filter(Boolean);
    const base = "/" + (segments[0] ?? "");
    const isDetail = segments.length > 1;

    const page =
      isDetail && detailTitles[base] ? detailTitles[base] : titles[base];

    document.title = page ? `${page} | ${BASE}` : BASE;
  }, [pathname]);

  return null;
}