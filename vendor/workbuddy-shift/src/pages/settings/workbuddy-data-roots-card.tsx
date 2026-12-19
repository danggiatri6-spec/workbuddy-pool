import { useCallback, useEffect, useMemo, useState } from "react";
import { FolderOpen, RotateCcw, Search, ShieldCheck } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { CardContent } from "@/components/ui/card";
import * as api from "@/lib/api";
import type { DiscoveredWorkBuddyDataRoot, WorkBuddyDataRootsOverview } from "@/lib/api/workbuddy-data-roots";
import { SettingsGroup } from "./rows";

type Variant = "cn" | "ai";
const VARIANTS: { id: Variant; label: string }[] = [
  { id: "cn", label: "国内版" },
  { id: "ai", label: "国际版" },
];

export function WorkBuddyDataRootsCard() {
  const [overview, setOverview] = useState<WorkBuddyDataRootsOverview | null>(null);
  const [busy, setBusy] = useState<Variant | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setOverview(await api.getWorkBuddyDataRoots());
    } catch (error) {
      toast.error("读取 WorkBuddy 数据目录失败", { description: api.asError(error) });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const discovered = useMemo(() => {
    const map = new Map<Variant, string>();
    for (const item of overview?.discovered ?? []) map.set(item.variant, item.path);
    return map;
  }, [overview]);

  const pick = useCallback(async (variant: Variant) => {
    setBusy(variant);
    try {
      const path = await api.openDirectoryDialog({ title: `选择 WorkBuddy ${variant === "cn" ? "国内版" : "国际版"}数据目录` });
      if (!path) return;
      await api.saveWorkBuddyDataRoot(variant, path);
      toast.success(`已保存 ${variant === "cn" ? "国内版" : "国际版"}数据目录`);
      await load();
    } catch (error) {
      toast.error("数据目录校验或保存失败", { description: api.asError(error) });
    } finally {
      setBusy(null);
    }
  }, [load]);

  const useDiscovered = useCallback(async (variant: Variant, candidate: DiscoveredWorkBuddyDataRoot | undefined) => {
    if (!candidate) return;
    setBusy(variant);
    try {
      await api.saveWorkBuddyDataRoot(variant, candidate.path);
      toast.success("已采用检测到的数据目录");
      await load();
    } catch (error) {
      toast.error("保存检测到的数据目录失败", { description: api.asError(error) });
    } finally {
      setBusy(null);
    }
  }, [load]);

  const reset = useCallback(async (variant: Variant) => {
    setBusy(variant);
    try {
      await api.resetWorkBuddyDataRoot(variant);
      toast.success("已恢复默认数据目录");
      await load();
    } catch (error) {
      toast.error("清除自定义数据目录失败", { description: api.asError(error) });
    } finally {
      setBusy(null);
    }
  }, [load]);

  return (
    <SettingsGroup id="settings-workbuddy-data-roots" title="WorkBuddy 数据目录">
      <CardContent className="space-y-0 p-0">
        <p className="px-4 pb-2 text-xs leading-5 text-muted-foreground/75 sm:px-5">
          国内版与国际版分别设置。自动发现只检查受控候选目录和显式环境变量，不会遍历整块硬盘。
          选择后会验证 workbuddy.db 与 projects 结构，并将路径保存在 WorkBuddy Shift 设置中。
        </p>
        {VARIANTS.map(({ id, label }, index) => {
          const saved = overview?.saved?.[id] ?? null;
          const candidate = discovered.get(id);
          const isBusy = busy === id;
          return (
            <div key={id} className={`border-b border-border/50 px-4 py-3 sm:px-5 ${index === VARIANTS.length - 1 ? "border-b-0" : ""}`}>
              <div className="flex min-w-0 flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <div className="text-[13px] font-medium leading-4">{label}数据目录</div>
                  <p className="mt-1 break-all text-xs leading-4 text-muted-foreground/75">
                    {saved ?? (candidate ? `发现候选：${candidate}` : loading ? "正在检测…" : "尚未指定；使用默认目录")}
                  </p>
                </div>
                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  <Button type="button" size="sm" variant="outline" disabled={isBusy} onClick={() => void pick(id)}>
                    <FolderOpen aria-hidden /> 选择文件夹
                  </Button>
                  {!saved && candidate ? (
                    <Button type="button" size="sm" variant="outline" disabled={isBusy} onClick={() => void useDiscovered(id, overview?.discovered.find((item) => item.variant === id))}>
                      <Search aria-hidden /> 使用检测结果
                    </Button>
                  ) : null}
                  <Button type="button" size="sm" variant="ghost" disabled={isBusy || !saved} onClick={() => void reset(id)}>
                    <RotateCcw aria-hidden /> 恢复默认
                  </Button>
                </div>
              </div>
              {saved ? (
                <p className="mt-2 flex items-center gap-1.5 text-[11px] text-muted-foreground">
                  <ShieldCheck className="size-3.5" aria-hidden /> 已保存；每次创建会话快照时会优先使用此目录。
                </p>
              ) : null}
            </div>
          );
        })}
      </CardContent>
    </SettingsGroup>
  );
}
