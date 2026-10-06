import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import { api } from "../clients";

import type { ActionItem } from "../../types";

// ============================================================
// MY ACTION ITEMS
// ============================================================

export function useMyActionItems() {
  return useQuery({
    queryKey: ["action-items", "mine"],

    queryFn: async () => {
      const res = await api.get<ActionItem[]>(
        "/action-items/mine"
      );

      return res.data;
    },

    refetchInterval: 10000,
  });
}

// ============================================================
// ALL ACTION ITEMS (admin / manager)
// ============================================================

export function useAllActionItems(projectId?: number) {
  return useQuery({
    queryKey: ["action-items", "all", projectId],

    queryFn: async () => {
      const res = await api.get<ActionItem[]>(
        "/action-items",
        {
          params: projectId ? { project_id: projectId } : {},
        }
      );

      return res.data;
    },

    refetchInterval: 10000,
  });
}

// ============================================================
// NEEDS CONFIRMATION (admin / manager)
// ============================================================

export function useNeedsConfirmation(projectId?: number) {
  return useQuery({
    queryKey: ["action-items", "needs-confirmation", projectId],

    queryFn: async () => {
      const res = await api.get<ActionItem[]>(
        "/action-items/needs-confirmation",
        {
          params: projectId ? { project_id: projectId } : {},
        }
      );

      return res.data;
    },

    refetchInterval: 10000,
  });
}

// ============================================================
// UPDATE STATUS
// ============================================================

export function useUpdateActionItemStatus() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      id,
      status,
    }: {
      id: number;
      status: string;
    }) => {
      const res = await api.patch<ActionItem>(
        `/action-items/${id}`,
        { status }
      );

      return res.data;
    },

    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: ["action-items"],
      });
    },
  });
}

// ============================================================
// CONFIRM ASSIGNMENT
// ============================================================

export function useConfirmAssignment() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      id,
      assignedUserId,
    }: {
      id: number;
      assignedUserId: number;
    }) => {
      const res = await api.patch<ActionItem>(
        `/action-items/${id}/confirm`,
        { assigned_user_id: assignedUserId }
      );

      return res.data;
    },

    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: ["action-items"],
      });
    },
  });
}