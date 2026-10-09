import { useState } from "react";

import {
  useMyActionItems,
  useAllActionItems,
  useNeedsConfirmation,
  useUpdateActionItemStatus,
  useConfirmAssignment,
} from "../api/hooks/useActionItems";

import { api } from "../api/clients";
import type { ActionItem } from "../types";

const statusStyles: Record<string, string> = {
  pending: "bg-slate-100 text-slate-700",
  in_progress: "bg-blue-100 text-blue-800",
  done: "bg-green-100 text-green-800",
};

const statusLabels: Record<string, string> = {
  pending: "Pending",
  in_progress: "In Progress",
  done: "Done",
};

interface ProjectMemberOption {
  user_id: number;
  full_name: string;
}

interface ApiMember {
  user_id: number;
  full_name: string;
}

function ConfirmRow({ item }: { item: ActionItem }) {
  const confirmAssignment = useConfirmAssignment();

  const [selectedUserId, setSelectedUserId] = useState("");
  const [members, setMembers] = useState<ProjectMemberOption[] | null>(null);
  const [loadingMembers, setLoadingMembers] = useState(false);

  const isReleased = item.confidence === "released";

  async function loadMembers() {
    if (members || loadingMembers || !item.project_id) return;

    setLoadingMembers(true);

    try {
      const res = await api.get(`/projects/${item.project_id}/members`);

      const list: ProjectMemberOption[] = (
        (res.data?.members ?? []) as ApiMember[]
      ).map((m) => ({
        user_id: m.user_id,
        full_name: m.full_name,
      }));

      setMembers(list);
    } catch {
      // Leave members as null so it retries on next focus
      setMembers(null);
    } finally {
      setLoadingMembers(false);
    }
  }

  function handleConfirm() {
    if (!selectedUserId) return;

    confirmAssignment.mutate({
      id: item.id,
      assignedUserId: Number(selectedUserId),
    });
  }

  // For released items, don't offer the previous assignee again
  const options = isReleased
    ? members?.filter((m) => m.full_name !== item.assigned_name)
    : members;

  return (
    <div className="bg-white border border-amber-200 bg-amber-50/40 rounded-xl p-4 space-y-3">
      <p className="text-sm text-slate-800 break-words">{item.description}</p>

      <p className="text-xs text-slate-500">
        {item.project_name && `Project: ${item.project_name} · `}
        {isReleased ? "Previously assigned to" : "AI suggestion"}:{" "}
        {item.assigned_name || "No suggestion"}
        {" · "}
        <span className="text-amber-700 font-medium">
          {isReleased ? "Needs reassignment" : "Needs confirmation"}
        </span>
      </p>

      <div className="flex flex-col sm:flex-row gap-2">
        <select
          value={selectedUserId}
          onFocus={loadMembers}
          onChange={(e) => setSelectedUserId(e.target.value)}
          className="text-sm border border-slate-300 rounded-lg px-3 py-2 flex-1"
        >
          <option value="">
            {loadingMembers ? "Loading members..." : "Select employee"}
          </option>
          {options?.map((m) => (
            <option key={m.user_id} value={m.user_id}>
              {m.full_name}
            </option>
          ))}
        </select>

        <button
          onClick={handleConfirm}
          disabled={!selectedUserId || confirmAssignment.isPending}
          className="px-4 py-2 bg-slate-900 text-white rounded-lg text-sm disabled:opacity-40"
        >
          {confirmAssignment.isPending ? "Confirming..." : "Confirm"}
        </button>
      </div>
    </div>
  );
}

export default function MyTasks() {
  const { data: myItems } = useMyActionItems();

  // No role gating here: the backend already restricts which
  // projects' items each user can see. If the current user
  // doesn't manage any project, these will simply come back
  // empty and the sections won't render.
  const { data: allItems } = useAllActionItems();
  const { data: needsConfirmationItems } = useNeedsConfirmation();

  const updateStatus = useUpdateActionItemStatus();

  function handleStatusChange(id: number, status: string) {
    updateStatus.mutate({ id, status });
  }

  function renderTaskCard(item: ActionItem, showAssignee: boolean) {
        const meta: string[] = [];
    if (item.project_name) meta.push(`Project: ${item.project_name}`);
    if (showAssignee) {
      meta.push(
        item.needs_confirmation
          ? "Awaiting assignment"
          : `Assigned to: ${item.assigned_name || "Unassigned"}`
      );
    }
    return (
      <div
        key={item.id}
        className="bg-white border border-slate-200 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center gap-3 justify-between"
      >
        <div className="min-w-0">
          <p className="text-sm text-slate-800 break-words">
            {item.description}
          </p>

          {meta.length > 0 && (
            <p className="text-xs text-slate-500 mt-1">{meta.join(" · ")}</p>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <span
            className={`px-2 py-0.5 rounded-full text-xs font-medium ${
              statusStyles[item.status] ?? "bg-slate-100 text-slate-700"
            }`}
          >
            {statusLabels[item.status] ?? item.status}
          </span>

          <select
            value={item.status}
            onChange={(e) => handleStatusChange(item.id, e.target.value)}
            className="text-xs border border-slate-300 rounded-lg px-2 py-1.5"
          >
            <option value="pending">Pending</option>
            <option value="in_progress">In Progress</option>
            <option value="done">Done</option>
          </select>
        </div>
      </div>
    );
  }

  return (
    <main className="p-3 sm:p-6 lg:p-8 max-w-4xl mx-auto w-full overflow-x-hidden">
      <h2 className="text-lg sm:text-xl font-medium mb-4">My Tasks</h2>

      <div className="space-y-3 mb-8">
        {!myItems && <p className="text-sm text-slate-500">Loading...</p>}

        {myItems && myItems.length === 0 && (
          <p className="text-sm text-slate-500">
            No tasks assigned to you yet. Tasks are automatically
            created from meetings and documents you have access to.
          </p>
        )}

        {myItems?.map((item) => renderTaskCard(item, false))}
      </div>

      {needsConfirmationItems && needsConfirmationItems.length > 0 && (
        <>
          <h3 className="text-base sm:text-lg font-medium mb-3 mt-8">
            Needs Your Review
          </h3>

          <div className="space-y-3 mb-8">
            {needsConfirmationItems.map((item) => (
              <ConfirmRow key={item.id} item={item} />
            ))}
          </div>
        </>
      )}

      {allItems && allItems.length > 0 && (
        <>
          <h3 className="text-base sm:text-lg font-medium mb-3 mt-8">
            All Tasks
          </h3>

          <div className="space-y-3">
            {allItems.map((item) => renderTaskCard(item, true))}
          </div>
        </>
      )}
    </main>
  );
}