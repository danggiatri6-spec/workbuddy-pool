import { call } from "./core";

export interface WorkBuddyDataRoots {
  cn: string | null;
  ai: string | null;
}

export interface DiscoveredWorkBuddyDataRoot {
  variant: "cn" | "ai";
  path: string;
}

export interface WorkBuddyDataRootsOverview {
  saved: WorkBuddyDataRoots;
  discovered: DiscoveredWorkBuddyDataRoot[];
}

export function getWorkBuddyDataRoots(): Promise<WorkBuddyDataRootsOverview> {
  return call("get_workbuddy_data_roots");
}

export function validateWorkBuddyDataRoot(variant: "cn" | "ai", path: string): Promise<{ valid: boolean; variant: "cn" | "ai" }> {
  return call("validate_workbuddy_data_root", { variant, path });
}

export function saveWorkBuddyDataRoot(variant: "cn" | "ai", path: string): Promise<WorkBuddyDataRoots> {
  return call("save_workbuddy_data_root", { variant, path });
}

export function resetWorkBuddyDataRoot(variant: "cn" | "ai"): Promise<WorkBuddyDataRoots> {
  return call("reset_workbuddy_data_root", { variant });
}
