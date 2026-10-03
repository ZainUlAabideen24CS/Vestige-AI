import {
  useMyActionItems,
  useAllActionItems,
  useUpdateActionItemStatus,
} from "../api/hooks/useActionItems";

import { useCurrentUser } from "../api/hooks/useCurrentUser";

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

export default function MyTasks() {
  const { data: me } = useCurrentUser();

  const { data: myItems } = useMyActionItems();

  const isManager =
    me?.role === "admin" || me?.role === "project_manager" || me?.role === "account_manager";

  const { data: allItems } = useAllActionItems();

  const updateStatus = useUpdateActionItemStatus();

  function handleStatusChange(id: number, status: string) {
    updateStatus.mutate({ id, status });
  }

  function renderTaskCard(item: {
    id: number;
    description: string;
    status: string;
    assigned_name: string | null;
  }, showAssignee: boolean) {
    return (
      <div
        key={item.id}
        className="bg-white border border-slate-200 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center gap-3 justify-between"
      >
        <div className="min-w-0">
          <p className="text-sm text-slate-800 break-words">
            {item.description}
          </p>

          {showAssignee && (
            <p className="text-xs text-slate-500 mt-1">
              Assigned to: {item.assigned_name || "Unassigned"}
            </p>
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
        {!myItems && (
          <p className="text-sm text-slate-500">Loading...</p>
        )}

        {myItems && myItems.length === 0 && (
          <p className="text-sm text-slate-500">
            No tasks assigned to you yet. Tasks are automatically
            created from meetings and documents you have access to.
          </p>
        )}

        {myItems?.map((item) => renderTaskCard(item, false))}
      </div>

      {isManager && (
        <>
          <h3 className="text-base sm:text-lg font-medium mb-3 mt-8">
            All Tasks
          </h3>

          <div className="space-y-3">
            {!allItems && (
              <p className="text-sm text-slate-500">Loading...</p>
            )}

            {allItems && allItems.length === 0 && (
              <p className="text-sm text-slate-500">
                No tasks found.
              </p>
            )}

            {allItems?.map((item) => renderTaskCard(item, true))}
          </div>
        </>
      )}
    </main>
  );
}